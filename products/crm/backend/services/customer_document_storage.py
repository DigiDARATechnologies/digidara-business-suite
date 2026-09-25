"""Private filesystem storage for customer documents."""

import os
import re
import uuid
from pathlib import Path

from flask import current_app


KEY_PATTERN = re.compile(r"[0-9a-f]{32}\Z")


def storage_root():
    configured = Path(current_app.config["CUSTOMER_DOCUMENT_DIR"])
    if not configured.is_absolute():
        configured = Path(current_app.root_path) / configured
    return configured.resolve()


def document_path(key):
    if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
        raise ValueError("Invalid customer document storage key")
    return storage_root() / key


def store_document(content):
    root = storage_root()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if os.name == "posix":
        root.chmod(0o700)
    key = uuid.uuid4().hex
    path = document_path(key)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(descriptor, "wb") as output:
            output.write(content)
    except Exception:
        path.unlink(missing_ok=True)
        raise
    return key


def read_document(key):
    return document_path(key).read_bytes()


def remove_document(key):
    document_path(key).unlink(missing_ok=True)
