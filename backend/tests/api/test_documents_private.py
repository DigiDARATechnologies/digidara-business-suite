from pathlib import Path


def test_document_public_prefix_is_not_whitelisted():
    middleware = Path(__file__).resolve().parents[2] / "middleware" / "auth.py"
    assert '"/api/documents/view/"' not in middleware.read_text(encoding="utf-8")


def test_documents_use_random_private_storage_and_tenant_filter():
    route = Path(__file__).resolve().parents[2] / "routes" / "documents.py"
    source = route.read_text(encoding="utf-8")
    assert "uuid.uuid4" in source
    assert "PRIVATE_ROOT" in source
    assert "tenant_id=%s" in source
    assert 'response.headers["Cache-Control"] = "no-store"' in source
