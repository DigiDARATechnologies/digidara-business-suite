from pathlib import Path


def test_profile_pictures_use_configurable_persistent_root():
    source = (Path(__file__).resolve().parents[2] / "routes" / "employees.py").read_text(encoding="utf-8")
    assert "PROFILE_PICTURE_ROOT" in source
    assert "private_uploads', 'profile_pictures" in source
    assert "os.path.join('backend', 'uploads', 'profiles')" not in source
