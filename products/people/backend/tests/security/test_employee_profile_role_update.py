from pathlib import Path


def test_profile_update_qualifies_user_fields_and_never_maps_designation_to_role():
    source = (Path(__file__).resolve().parents[2] / "routes" / "employees.py").read_text(encoding="utf-8")
    assert "data.get('role') if has_permission" in source
    assert "data.get('role') or data.get('designation')" not in source
    assert 'user_updates.append("u.role=%s")' in source
    assert 'user_updates.append("u.email=%s")' in source
    assert 'user_updates.append("u.username=%s")' in source
