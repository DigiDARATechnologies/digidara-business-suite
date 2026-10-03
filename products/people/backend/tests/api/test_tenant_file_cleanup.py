from pathlib import Path

from services import tenant_file_cleanup


class Cursor:
    def __init__(self, state, dictionary=False):
        self.state = state
        self.current = ""

    def execute(self, query, params=()):
        self.current = " ".join(query.lower().split())
        if self.current.startswith("delete from tenant_file_cleanup"):
            self.state["pending"] = []
        elif self.current.startswith("update tenant_file_cleanup"):
            self.state["attempts"] += 1

    def fetchall(self):
        if "from tenant_file_cleanup" in self.current:
            return list(self.state["pending"])
        return []

    def fetchone(self):
        if self.current.startswith("select 1 from tenant_file_cleanup"):
            return (1,) if self.state["pending"] else None
        return (1,) if self.state.get("referenced") else None

    def close(self):
        pass


class Connection:
    def __init__(self, state):
        self.state = state

    def cursor(self, dictionary=False):
        return Cursor(self.state, dictionary)

    def commit(self):
        self.state["commits"] += 1

    def rollback(self):
        self.state["rollbacks"] += 1

    def close(self):
        pass


def test_profile_cleanup_removes_unreferenced_file(monkeypatch, tmp_path):
    picture = tmp_path / "employee.jpg"
    picture.write_bytes(b"picture")
    state = {
        "pending": [{"id": 1, "storage_type": tenant_file_cleanup.PROFILE, "file_path": picture.name}],
        "referenced": False,
        "attempts": 0,
        "commits": 0,
        "rollbacks": 0,
    }
    monkeypatch.setenv("PROFILE_PICTURE_ROOT", str(tmp_path))
    monkeypatch.setattr(tenant_file_cleanup, "get_db_connection", lambda: Connection(state))

    assert tenant_file_cleanup.retry_cleanup() is True
    assert not picture.exists()
    assert state["pending"] == []


def test_cleanup_never_removes_a_file_still_referenced(monkeypatch, tmp_path):
    picture = tmp_path / "shared.jpg"
    picture.write_bytes(b"picture")
    state = {
        "pending": [{"id": 2, "storage_type": tenant_file_cleanup.PROFILE, "file_path": picture.name}],
        "referenced": True,
        "attempts": 0,
        "commits": 0,
        "rollbacks": 0,
    }
    monkeypatch.setenv("PROFILE_PICTURE_ROOT", str(tmp_path))
    monkeypatch.setattr(tenant_file_cleanup, "get_db_connection", lambda: Connection(state))

    assert tenant_file_cleanup.retry_cleanup() is False
    assert picture.exists()
    assert state["attempts"] == 1


def test_cleanup_rejects_paths_instead_of_reinterpreting_them(monkeypatch, tmp_path):
    outside = Path(tmp_path).parent / "outside.jpg"
    outside.write_bytes(b"keep")
    state = {
        "pending": [{"id": 3, "storage_type": tenant_file_cleanup.PROFILE, "file_path": "../outside.jpg"}],
        "referenced": False,
        "attempts": 0,
        "commits": 0,
        "rollbacks": 0,
    }
    monkeypatch.setenv("PROFILE_PICTURE_ROOT", str(tmp_path))
    monkeypatch.setattr(tenant_file_cleanup, "get_db_connection", lambda: Connection(state))

    assert tenant_file_cleanup.retry_cleanup() is False
    assert outside.exists()
    outside.unlink()
