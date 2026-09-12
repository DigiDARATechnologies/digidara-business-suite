from pathlib import Path


def test_backend_does_not_contain_shared_default_password():
    backend = Path(__file__).resolve().parents[2]
    forbidden = "password" + "123"
    matches = []
    for path in backend.rglob("*.py"):
        if forbidden in path.read_text(encoding="utf-8", errors="ignore"):
            matches.append(str(path))
    assert matches == []
