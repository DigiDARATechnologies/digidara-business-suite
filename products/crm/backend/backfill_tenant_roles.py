"""Backfill tenant-owned roles after the SQL schema migration.

Run with web and workers stopped. Does not overwrite existing tenant definitions
or permissions. Can be safely repeated. Requires tenant_id columns/indexes.
"""
from flask import Flask
from sqlalchemy import inspect
from config import Config
from extensions import db
from models import Role, RolePermission, Tenant, User
from services.tenant_role_service import ensure_system_roles


def backfill_tenant_roles():
    inspector = inspect(db.engine)
    for table in ("roles", "role_permissions"):
        if "tenant_id" not in {column["name"] for column in inspector.get_columns(table)}:
            raise RuntimeError("Run migrations/20260925_tenant_roles_permissions.sql first.")
    copied = 0
    for tenant in Tenant.query.all():
        ensure_system_roles(tenant.id)
        keys = {key for (key,) in db.session.query(User.role).filter_by(tenant_id=tenant.id).distinct()}
        keys.update(key for (key,) in db.session.query(RolePermission.role).filter_by(tenant_id=tenant.id).distinct())
        for key in keys - {"admin", "staff", "employee"}:
            if Role.query.filter_by(tenant_id=tenant.id, key=key).first():
                continue
            source = Role.query.filter_by(tenant_id=1, key=key).first()
            if source is None:
                raise RuntimeError("A custom role has no recoverable definition; review before deployment.")
            db.session.add(Role(tenant_id=tenant.id, key=key, label=source.label,
                description=source.description, is_system=0, is_active=source.is_active))
            db.session.flush()
            for permission in RolePermission.query.filter_by(tenant_id=1, role=key).all():
                if not RolePermission.query.filter_by(tenant_id=tenant.id, role=key,
                        page_key=permission.page_key, action=permission.action).first():
                    db.session.add(RolePermission(tenant_id=tenant.id, role=key,
                        page_key=permission.page_key, action=permission.action,
                        allowed=permission.allowed, updated_at=permission.updated_at))
            copied += 1
    db.session.commit()
    return copied


if __name__ == "__main__":
    app = Flask("tenant-role-backfill")
    app.config.from_object(Config)
    db.init_app(app)
    with app.app_context():
        print("Custom roles copied:", backfill_tenant_roles())
