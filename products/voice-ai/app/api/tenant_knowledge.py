"""
Tenant-scoped Knowledge Base API.

Lets each tenant upload its own documents, which get chunked and
stored in `knowledge_chunks` and merged into that tenant's own
in-memory BM25 index — the retrieval mechanism the live call path
(`app/api/openai_realtime.py`) actually uses. Separate from
`app/api/rag.py`'s ChromaDB-backed endpoints, which back the dashboard
chat/Playground assistant instead and are not tenant-scoped.
"""

import re
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel, Field

from app.api.auth import require_permission
from app.database.db import get_db
from app.services import tenant_branch_service, tenant_knowledge_service
from app.api.request_limits import MAX_UPLOAD_BYTES, rate_limit

router = APIRouter(prefix="/tenant-knowledge-base", tags=["Tenant Knowledge Base"])

_COLLECTION_LABEL = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def normalize_collection_label(value: str) -> str:
    """A tenant's collection is a free-form topic label ('pricing', 'refund policy'),
    but not arbitrary text: trimmed, lower-cased, spaces become underscores, then it
    must be a short slug (BUG-018 -- 'collections' with empty, control-character or
    multi-kilobyte names could be created and never found again)."""
    label = re.sub(r"\s+", "_", str(value or "").strip().lower())
    if not _COLLECTION_LABEL.fullmatch(label):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "Collection must be a short topic label: letters, digits, '-' or '_' (max 40 characters), e.g. 'pricing' or 'refund_policy'.",
        )
    return label

SUPPORTED_LANGS = {"en", "ta"}


def resolve_campaign_scope(db, tenant_id: int, value: Optional[str]) -> Optional[int]:
    """Blank means shared by every call; otherwise it must be one of this
    tenant's own campaigns (never another tenant's id)."""
    raw = str(value or "").strip()
    if not raw:
        return None
    if not raw.isdigit():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "campaign_id must be a campaign id or empty")
    cursor = db.cursor()
    cursor.execute("SELECT id FROM campaigns WHERE id=%s AND tenant_id=%s", (int(raw), tenant_id))
    if not cursor.fetchone():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Campaign is not available in this workspace")
    return int(raw)


class TenantDocumentOut(BaseModel):
    doc_id: str
    lang: str
    collection: str
    campaign_id: Optional[int] = None
    chunk_count: int
    updated_at: Optional[str] = None


class AddResult(BaseModel):
    doc_id: str
    collection: str
    lang: str
    campaign_id: Optional[int] = None
    chunks_inserted: int


class DeleteResult(BaseModel):
    doc_id: str
    deleted: bool


@router.get("/documents", response_model=List[TenantDocumentOut], summary="List this tenant's own documents")
def list_documents(admin: dict = Depends(require_permission(("knowledge_base", "view"))), db=Depends(get_db)):
    rows = tenant_knowledge_service.list_documents(db, admin["tenant_id"])
    return [
        TenantDocumentOut(
            doc_id=row["doc_id"], lang=row["lang"], collection=row["collection"],
            campaign_id=row.get("campaign_id"), chunk_count=row["chunk_count"],
            updated_at=str(row["updated_at"]) if row.get("updated_at") else None,
        )
        for row in rows
    ]


@router.post(
    "/documents",
    response_model=AddResult,
    status_code=status.HTTP_201_CREATED,
    summary="Add or update a document in this tenant's own knowledge base",
    dependencies=[Depends(rate_limit("kb-write", 20))],
)
async def add_document(
    collection: str = Form(..., description="Topic label, e.g. 'pricing', 'faq', 'policies'"),
    doc_id: str = Form(..., description="Unique document identifier (slug-style)"),
    lang: str = Form("en", description="Language this document is written in: 'en' or 'ta'"),
    text: str = Form("", description="Document text to chunk and index"),
    file: Optional[UploadFile] = File(None, description="A .pdf, .docx, or .txt file to extract text from"),
    campaign_id: Optional[str] = Form(
        None, description="Limit this document to one campaign's calls; empty = every call",
    ),
    admin: dict = Depends(require_permission(("knowledge_base", "manage"))),
    db=Depends(get_db),
):
    """
    Chunks and indexes a document into this tenant's own knowledge
    base, used by their live calls. If a document with the same `doc_id`
    already exists for this tenant, it is replaced (upsert semantics).

    Accepts pasted `text`, an uploaded `file` (PDF/DOCX/TXT), or both —
    when both are given, the extracted file text is appended after the
    pasted text.
    """
    collection = normalize_collection_label(collection)  # BUG-018: raises 422 on junk
    scope = resolve_campaign_scope(db, admin["tenant_id"], campaign_id)
    lang_normalized = lang.strip().lower()
    if lang_normalized not in SUPPORTED_LANGS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"lang must be one of {sorted(SUPPORTED_LANGS)}",
        )

    combined_text = text.strip()
    if file is not None and file.filename:
        try:
            file_bytes = await file.read(MAX_UPLOAD_BYTES + 1)  # BUG-008: bounded read
            if len(file_bytes) > MAX_UPLOAD_BYTES:
                raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File is too large (limit {MAX_UPLOAD_BYTES // (1024 * 1024)} MB)")
            extracted = tenant_knowledge_service.extract_text_from_file(file.filename, file_bytes)
        except HTTPException:
            raise  # e.g. the 413 above must not be re-labelled as a 422
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY, f"Could not read {file.filename!r}: {exc}",
            ) from exc
        combined_text = f"{combined_text}\n\n{extracted}".strip() if combined_text else extracted.strip()

    if not combined_text:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "Provide document text, upload a file, or both.",
        )

    chunks = tenant_knowledge_service.add_document(
        db, admin["tenant_id"], lang=lang_normalized, collection=collection,
        doc_id=doc_id, text=combined_text, campaign_id=scope,
    )
    return AddResult(
        doc_id=doc_id, collection=collection, lang=lang_normalized,
        campaign_id=scope, chunks_inserted=chunks,
    )


SYNONYM_LANGS = {"any", "en", "ta"}


class SynonymIn(BaseModel):
    term: str = Field(..., min_length=1, max_length=120, description="What callers say, e.g. 'ஆஃபர்'")
    expansion: str = Field(
        ..., min_length=1, max_length=500,
        description="The words your documents use for it, e.g. 'discount package plan'",
    )
    lang: str = Field("any", description="'any', 'en' or 'ta'")


class SynonymOut(BaseModel):
    id: int
    lang: str
    term: str
    expansion: str


@router.get("/synonyms", response_model=List[SynonymOut], summary="List this tenant's search synonyms")
def list_synonyms(admin: dict = Depends(require_permission(("knowledge_base", "view"))), db=Depends(get_db)):
    rows = tenant_knowledge_service.list_synonyms(db, admin["tenant_id"])
    return [
        SynonymOut(id=row["id"], lang=row["lang"], term=row["term"], expansion=row["expansion"])
        for row in rows
    ]


@router.put(
    "/synonyms",
    response_model=SynonymOut,
    summary="Add or replace one of this tenant's search synonyms",
)
def upsert_synonym(body: SynonymIn, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    """Teaches the live call lookup that a word callers use means something
    your documents say differently -- for this tenant only."""
    lang = body.lang.strip().lower()
    if lang not in SYNONYM_LANGS:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, f"lang must be one of {sorted(SYNONYM_LANGS)}",
        )
    term, expansion = body.term.strip(), body.expansion.strip()
    if not term or not expansion:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "term and expansion are required")
    tenant_knowledge_service.upsert_synonym(
        db, admin["tenant_id"], term=term, expansion=expansion, lang=lang,
    )
    row = next(
        (r for r in tenant_knowledge_service.list_synonyms(db, admin["tenant_id"])
         if r["term"] == term.lower() and r["lang"] == lang),
        None,
    )
    if row is None:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "Synonym was not saved")
    return SynonymOut(id=row["id"], lang=row["lang"], term=row["term"], expansion=row["expansion"])


@router.delete("/synonyms/{synonym_id}", response_model=DeleteResult, summary="Delete one of this tenant's search synonyms")
def delete_synonym(synonym_id: int, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    deleted = tenant_knowledge_service.delete_synonym(db, admin["tenant_id"], synonym_id)
    return DeleteResult(doc_id=str(synonym_id), deleted=deleted)


@router.delete("/documents/{doc_id}", response_model=DeleteResult, summary="Delete one of this tenant's own documents")
def delete_document(doc_id: str, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    deleted = tenant_knowledge_service.delete_document(db, admin["tenant_id"], doc_id)
    return DeleteResult(doc_id=doc_id, deleted=deleted)


class BranchIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=120, description="e.g. 'Head office'")
    city: str = Field(..., min_length=1, max_length=80, description="e.g. 'Trichy'")
    address: str = Field(..., min_length=5, max_length=500)
    phone: Optional[str] = Field(None, max_length=40)
    hours: Optional[str] = Field(None, max_length=200, description="e.g. 'Mon-Fri 9:30-7:30, Sat 10-6'")
    map_url: Optional[str] = Field(None, max_length=500)
    sort_order: int = Field(0, ge=0, le=1000)


class BranchOut(BranchIn):
    id: int


def _clean_branch(body: BranchIn) -> dict:
    data = {key: (value.strip() if isinstance(value, str) else value) for key, value in body.model_dump().items()}
    for key in ("phone", "hours", "map_url"):
        data[key] = data.get(key) or None
    if not data["name"] or not data["city"] or len(data["address"]) < 5:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "name, city and address are required")
    return data


@router.get("/branches", response_model=List[BranchOut], summary="List this tenant's branches")
def list_branches(admin: dict = Depends(require_permission(("knowledge_base", "view"))), db=Depends(get_db)):
    """Every branch is given to the AI on every call -- never searched -- so
    callers always get the right address, phone and hours."""
    return [BranchOut(**row) for row in tenant_branch_service.list_branches(db, admin["tenant_id"])]


@router.post("/branches", response_model=BranchOut, status_code=status.HTTP_201_CREATED,
             summary="Add a branch", dependencies=[Depends(rate_limit("kb-write", 20))])
def create_branch(body: BranchIn, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    return BranchOut(**tenant_branch_service.create_branch(db, admin["tenant_id"], _clean_branch(body)))


@router.put("/branches/{branch_id}", response_model=BranchOut, summary="Update a branch")
def update_branch(branch_id: int, body: BranchIn, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    row = tenant_branch_service.update_branch(db, admin["tenant_id"], branch_id, _clean_branch(body))
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Branch not found")
    return BranchOut(**row)


@router.delete("/branches/{branch_id}", response_model=DeleteResult, summary="Delete a branch")
def delete_branch(branch_id: int, admin: dict = Depends(require_permission(("knowledge_base", "manage"))), db=Depends(get_db)):
    deleted = tenant_branch_service.delete_branch(db, admin["tenant_id"], branch_id)
    return DeleteResult(doc_id=str(branch_id), deleted=deleted)
