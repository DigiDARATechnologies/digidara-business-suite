"""Document slots that must not accept an arbitrary file.

Bug: on the My Profile page any image could be uploaded into the AADHAAR slot.
Identity documents are now PDF-only and the passport photograph is image-only,
and the rule is enforced before the upload touches the database.
"""
import io
import re
from pathlib import Path

import pytest
from flask import Flask, g

from routes import documents


@pytest.fixture
def client():
    app = Flask(__name__)
    app.register_blueprint(documents.documents_bp, url_prefix="/api/documents")

    @app.before_request
    def _identity():
        g.tenant_id = 1
        g.user_id = 7
        g.employee_id = 101
        g.user_role = "COMPANY_ADMIN"
        g.permissions = frozenset({"*"})

    return app.test_client()


@pytest.fixture
def no_database(monkeypatch):
    def explode():
        raise AssertionError("rejected uploads must not touch the database")
    monkeypatch.setattr(documents, "get_db_connection", explode)


def upload(client, document_name, filename, payload):
    return client.post(
        "/api/documents/upload",
        data={"employee_id": "101", "document_name": document_name, "file": (io.BytesIO(payload), filename)},
        content_type="multipart/form-data",
    )


PDF = b"%PDF-1.7 synthetic aadhaar"
PNG = b"\x89PNG\r\n\x1a\nsynthetic image"
JPEG = b"\xff\xd8\xff\xe0synthetic image"


@pytest.mark.parametrize("document_name", ["Aadhar Card", "PAN Card"])
def test_identity_document_rejects_an_image(client, no_database, document_name):
    response = upload(client, document_name, "photo.png", PNG)
    assert response.status_code == 400
    assert response.json["success"] is False
    assert "must be uploaded as a PDF file" in response.json["message"]


@pytest.mark.parametrize("document_name", ["Aadhaar Card", "aadhar card", "AADHAAR CARD", "Aadhar", "aadhaar"])
def test_aadhaar_name_variants_reject_images(client, no_database, document_name):
    """Test that various case and spelling variants of Aadhaar all enforce PDF-only rule."""
    response = upload(client, document_name, "photo.png", PNG)
    assert response.status_code == 400
    assert response.json["success"] is False
    assert "must be uploaded as a PDF file" in response.json["message"]


def test_identity_document_rejects_a_renamed_image(client, no_database):
    """A .pdf name must not smuggle image bytes into an identity slot."""
    response = upload(client, "Aadhar Card", "aadhaar.pdf", PNG)
    assert response.status_code == 400
    assert "must be uploaded as a PDF file" in response.json["message"]


def test_passport_photo_rejects_a_document(client, no_database):
    response = upload(client, "Passport Photo", "photo.pdf", PDF)
    assert response.status_code == 400
    assert response.json["message"] == "Passport Photo must be uploaded as a PNG or JPG image."


@pytest.fixture
def database_probe(monkeypatch):
    """Record the uploads that got past validation and reached the data layer."""
    reached = []

    def probe():
        reached.append(True)
        raise RuntimeError("database reached")

    monkeypatch.setattr(documents, "get_db_connection", probe)
    return reached


@pytest.mark.parametrize(
    "document_name,filename,payload",
    [("Aadhar Card", "aadhaar.pdf", PDF), ("Aadhaar Card", "aadhaar.pdf", PDF), ("aadhar card", "aadhaar.pdf", PDF),
     ("Passport Photo", "photo.jpg", JPEG), ("Passport Photo", "photo.png", PNG)],
)
def test_allowed_format_passes_the_policy(document_name, filename, payload):
    """The policy itself accepts the matching format (the request then needs a database)."""
    extension = filename.rsplit(".", 1)[-1]
    header = payload[:8]
    assert documents.document_type_error(document_name, extension, documents._detected_mime(header, extension)) is None


def test_slots_without_a_rule_keep_the_generic_behaviour(client, database_probe):
    """Slots that have no dedicated rule still accept every generic document type."""
    for filename, payload in (("scan.png", PNG), ("letter.pdf", PDF)):
        upload(client, "Bank Passbook", filename, payload)
    assert len(database_probe) == 2


def test_rules_are_identical_on_the_client_and_the_server():
    root = Path(__file__).resolve().parents[2]
    server_source = (root / "routes" / "documents.py").read_text(encoding="utf-8")
    client_source = (root / ".." / "client" / "src" / "pages" / "employee" / "profile.tsx").resolve().read_text(encoding="utf-8")
    server_slots = re.findall(r'^\s{4}"([^"]+)": \{"formats"', server_source, flags=re.MULTILINE)
    client_slots = re.findall(r'^\s{4}"([^"]+)": \{ accept:', client_source, flags=re.MULTILINE)
    assert server_slots == client_slots != []
