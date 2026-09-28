import base64
import os
import unittest

os.environ["DATABASE_URL"] = "sqlite:///:memory:"
os.environ["DIGIDARA_SKIP_AUTO_APP"] = "1"
os.environ["SECRET_KEY"] = "test-profile-photo-secret-that-is-long"
os.environ["JWT_SECRET_KEY"] = "test-profile-photo-jwt-secret-that-is-long"

from flask_jwt_extended import create_access_token

from app import create_app
from extensions import db
from models import Tenant, User


PNG_DATA_URL = "data:image/png;base64," + base64.b64encode(
    b"\x89PNG\r\n\x1a\n" + b"profile-photo-test"
).decode("ascii")


class ProfilePhotoTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.app.config.update(TESTING=True)
        self.context = self.app.app_context()
        self.context.push()
        db.drop_all()
        db.create_all()
        db.session.add_all([
            Tenant(id=1, name="Tenant One", slug="tenant-one", status="active"),
            Tenant(id=2, name="Tenant Two", slug="tenant-two", status="active"),
        ])
        self.admin = User(name="Admin", email="admin@example.com", role="admin", is_active=1, tenant_id=1)
        self.staff = User(name="Staff", email="staff@example.com", role="staff", is_active=1, tenant_id=1)
        self.other = User(name="Other", email="other@example.com", role="staff", is_active=1, tenant_id=2)
        for user in (self.admin, self.staff, self.other):
            user.set_password("Password@123")
        db.session.add_all([self.admin, self.staff, self.other])
        db.session.commit()
        self.client = self.app.test_client()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        self.context.pop()

    def headers_for(self, user):
        return {"Authorization": f"Bearer {create_access_token(identity=str(user.id))}"}

    def test_staff_can_upload_and_remove_own_photo(self):
        response = self.client.put(
            "/api/auth/profile-photo",
            json={"avatar_url": PNG_DATA_URL},
            headers=self.headers_for(self.staff),
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["avatar_url"], PNG_DATA_URL)

        removed = self.client.put(
            "/api/auth/profile-photo",
            json={"avatar_url": None},
            headers=self.headers_for(self.staff),
        )
        self.assertEqual(removed.status_code, 200)
        self.assertIsNone(removed.get_json()["avatar_url"])

    def test_invalid_photo_is_rejected(self):
        response = self.client.put(
            "/api/auth/profile-photo",
            json={"avatar_url": "data:text/html;base64,PGgxPk5vPC9oMT4="},
            headers=self.headers_for(self.staff),
        )
        self.assertEqual(response.status_code, 400)

    def test_admin_cannot_change_other_tenant_photo(self):
        response = self.client.put(
            f"/api/employees/{self.other.id}",
            json={"avatar_url": PNG_DATA_URL},
            headers=self.headers_for(self.admin),
        )
        self.assertEqual(response.status_code, 404)
        self.assertIsNone(db.session.get(User, self.other.id).avatar_url)


if __name__ == "__main__":
    unittest.main()
