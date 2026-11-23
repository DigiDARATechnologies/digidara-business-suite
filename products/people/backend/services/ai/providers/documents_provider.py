import re
import os
import logging
from typing import Optional, Dict, Any, List

from db import get_db_connection
from . import BaseProvider

logger = logging.getLogger(__name__)


class DocumentsProvider(BaseProvider):
    """Provider for uploaded documents (PDF, DOCX, TXT, MD) and policy attachments."""
    
    @property
    def source_name(self) -> str:
        return "Documents"
    
    @property
    def source_type(self) -> str:
        return "document"
    
    def _extract_text(self, file_path: str) -> str:
        """Extract text from uploaded document files."""
        if not file_path or not os.path.exists(file_path):
            return ""
        ext = os.path.splitext(file_path)[1].lower()
        try:
            if ext == ".txt" or ext == ".md":
                with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                    return f.read()[:10000]  # Cap at 10K chars per file
            elif ext == ".pdf":
                return self._extract_pdf(file_path)
            elif ext == ".docx":
                return self._extract_docx(file_path)
        except Exception as e:
            logger.warning("document_extract_failed path=%s error=%s", file_path, str(e))
        return ""
    
    def _extract_pdf(self, file_path: str) -> str:
        """Extract text from PDF using modern pypdf or available fallback libraries."""
        try:
            import pypdf
            text = []
            with open(file_path, "rb") as f:
                reader = pypdf.PdfReader(f)
                for page in reader.pages[:20]:
                    page_text = page.extract_text()
                    if page_text:
                        text.append(page_text)
            return "\n".join(text)[:10000]
        except ImportError:
            pass
        except Exception as e:
            logger.debug("pypdf extraction skipped: %s", e)
        try:
            import PyPDF2
            text = []
            with open(file_path, "rb") as f:
                reader = PyPDF2.PdfReader(f)
                for page in reader.pages[:20]:
                    page_text = page.extract_text()
                    if page_text:
                        text.append(page_text)
            return "\n".join(text)[:10000]
        except ImportError:
            pass
        except Exception:
            pass
        try:
            import fitz  # PyMuPDF
            doc = fitz.open(file_path)
            text = []
            for page in doc[:20]:
                text.append(page.get_text())
            return "\n".join(text)[:10000]
        except ImportError:
            pass
        return ""
    
    def _extract_docx(self, file_path: str) -> str:
        """Extract text from DOCX using available libraries."""
        try:
            import docx
            doc = docx.Document(file_path)
            return "\n".join(p.text for p in doc.paragraphs)[:10000]
        except ImportError:
            pass
        try:
            import zipfile
            from xml.etree import ElementTree
            with zipfile.ZipFile(file_path) as z:
                with z.open("word/document.xml") as f:
                    tree = ElementTree.parse(f)
                    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                    texts = [elem.text for elem in tree.iter() if elem.tag.endswith("}t") and elem.text]
                    return " ".join(texts)[:10000]
        except Exception:
            pass
        return ""
    
    def retrieve(self, query: str, tenant_id: int) -> Optional[Dict[str, Any]]:
        """Retrieve documents matching the query."""
        query_text = self._normalize_query(query)
        query_tokens = self._tokenize(query_text)
        
        if not query_tokens:
            return None
        
        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            # Search policy attachments
            cursor.execute(
                "SELECT id, title, attachment_name, attachment_path "
                "FROM company_policies "
                "WHERE tenant_id=%s AND is_published=TRUE "
                "AND attachment_name IS NOT NULL "
                "ORDER BY updated_at DESC LIMIT 20",
                (tenant_id,)
            )
            policy_docs = cursor.fetchall()
            
            # Search employee documents (strictly scoped by permission and employee ownership)
            emp_docs = []
            try:
                from flask import g, has_request_context
                can_view_all = False
                caller_emp_id = None
                if has_request_context():
                    user_role = str(getattr(g, "user_role", "")).upper()
                    from authorization import has_permission
                    can_view_all = user_role in ("PLATFORM_SUPER_ADMIN", "COMPANY_ADMIN", "HR_ADMIN") or has_permission("documents.read")
                    caller_emp_id = getattr(g, "employee_id", None)
                else:
                    can_view_all = True  # Background/offline tasks

                if can_view_all:
                    cursor.execute(
                        "SELECT id, employee_id, document_name, document_path, document_type "
                        "FROM employee_documents "
                        "WHERE tenant_id=%s "
                        "ORDER BY uploaded_at DESC LIMIT 20",
                        (tenant_id,)
                    )
                    emp_docs = cursor.fetchall() or []
                elif caller_emp_id:
                    cursor.execute(
                        "SELECT id, employee_id, document_name, document_path, document_type "
                        "FROM employee_documents "
                        "WHERE tenant_id=%s AND employee_id=%s "
                        "ORDER BY uploaded_at DESC LIMIT 20",
                        (tenant_id, caller_emp_id)
                    )
                    emp_docs = cursor.fetchall() or []
            except Exception as e:
                logger.debug("employee_documents query scoped: %s", e)
                emp_docs = []
            
            all_docs = policy_docs + emp_docs
            if not all_docs:
                return None
            
            chunks = []
            for doc in all_docs:
                name = doc.get("attachment_name") or doc.get("document_name") or ""
                path = doc.get("attachment_path") or doc.get("document_path") or ""
                doc_type = doc.get("document_type") or ""
                
                # Try to extract text content
                extracted = self._extract_text(path) if path else ""
                full_text = f"{name} {extracted} {doc_type}"
                
                score = self._compute_relevance_score(query_tokens, full_text)
                if score > 0.1:
                    snippet = extracted[:500] if extracted else "(Document available for download)"
                    chunks.append({
                        "text": f"{name}\n\n{snippet}",
                        "metadata": {
                            "id": doc.get("id"),
                            "name": name,
                            "path": path,
                            "type": doc_type,
                            "employee_id": doc.get("employee_id"),
                        },
                        "score": round(score, 4),
                    })
            
            if not chunks:
                return None
            
            chunks.sort(key=lambda c: c["score"], reverse=True)
            
            return {
                "chunks": chunks[:10],
                "source": self.source_name,
                "source_type": self.source_type,
            }
        finally:
            cursor.close()
            conn.close()
