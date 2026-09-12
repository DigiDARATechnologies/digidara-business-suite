"""Offline checks that exercise the API and core utilities in the built image."""
from fastapi.testclient import TestClient

from main import app
from security import hash_password, verify_password
from text_chunking import chunk_text


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get('/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok'}


def test_password_round_trip_and_rejection():
    hashed = hash_password('test-password-only')
    assert verify_password('test-password-only', hashed)
    assert not verify_password('wrong-password', hashed)
    assert hash_password('test-password-only') != hashed


def test_chunking_preserves_overlap_and_last_words():
    assert chunk_text('one two three four five six', chunk_words=4, overlap_words=1) == [
        'one two three four', 'four five six',
    ]
    assert chunk_text('') == []
