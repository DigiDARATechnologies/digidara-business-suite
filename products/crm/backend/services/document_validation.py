"""Validation and malware scanning for customer document uploads.

* Extension whitelist (no executables, scripts, HTML or SVG).
* Magic-byte verification so a renamed file cannot pass as another type.
* The stored MIME type is derived from the verified type, never trusted from
  the browser.
* Optional ClamAV scan through clamd's INSTREAM protocol (``CLAMD_HOST``).
"""

import io
import socket
import struct
import zipfile
from pathlib import PurePath

from flask import current_app


class DocumentRejected(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


ALLOWED_DOCUMENT_TYPES = {
    "pdf": "application/pdf",
    "doc": "application/msword",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "xls": "application/vnd.ms-excel",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "csv": "text/csv",
    "txt": "text/plain",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp",
}
ALLOWED_EXTENSIONS_LABEL = ", ".join(sorted({f".{ext}" for ext in ALLOWED_DOCUMENT_TYPES}))
OLE_SIGNATURE = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
TEXT_MARKUP_MARKERS = (b"<script", b"<html", b"<svg", b"<!doctype html", b"<iframe", b"<?php")


def document_extension(file_name):
    suffixes = [suffix.lower().lstrip(".") for suffix in PurePath(str(file_name or "")).suffixes]
    return suffixes[-1] if suffixes else ""


def _ooxml_matches(content, required_prefix):
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = archive.namelist()
    except (zipfile.BadZipFile, ValueError, OSError):
        return False
    if "[Content_Types].xml" not in names or not any(name.startswith(required_prefix) for name in names):
        return False
    # Macro-enabled payloads renamed to .docx/.xlsx are rejected outright.
    return not any(name.lower().endswith("vbaproject.bin") for name in names)


def _plain_text_ok(content):
    sample = content[:65536]
    if b"\x00" in sample:
        return False
    try:
        sample.decode("utf-8")
    except UnicodeDecodeError as error:
        # A multibyte character cut at the sample boundary is still text.
        if error.start < len(sample) - 4:
            return False
    lowered = sample[:4096].lower()
    return not any(marker in lowered for marker in TEXT_MARKUP_MARKERS)


def _signature_matches(extension, content):
    if extension == "pdf":
        return content[:1024].lstrip().startswith(b"%PDF-")
    if extension in {"jpg", "jpeg"}:
        return content.startswith(b"\xff\xd8\xff")
    if extension == "png":
        return content.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == "webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    if extension in {"doc", "xls"}:
        return content.startswith(OLE_SIGNATURE)
    if extension == "docx":
        return content.startswith(b"PK\x03\x04") and _ooxml_matches(content, "word/")
    if extension == "xlsx":
        return content.startswith(b"PK\x03\x04") and _ooxml_matches(content, "xl/")
    if extension in {"txt", "csv"}:
        return _plain_text_ok(content)
    return False


def scan_for_malware(content):
    """Scan with clamd when configured. Fails closed if the scanner is down."""
    host = str(current_app.config.get("CLAMD_HOST") or "").strip()
    if not host:
        return
    port = int(current_app.config.get("CLAMD_PORT") or 3310)
    timeout = float(current_app.config.get("CLAMD_TIMEOUT_SECONDS") or 15)
    try:
        with socket.create_connection((host, port), timeout=timeout) as connection:
            connection.sendall(b"zINSTREAM\0")
            for offset in range(0, len(content), 65536):
                chunk = content[offset:offset + 65536]
                connection.sendall(struct.pack(">I", len(chunk)) + chunk)
            connection.sendall(struct.pack(">I", 0))
            reply = b""
            while not reply.endswith(b"\0"):
                part = connection.recv(4096)
                if not part:
                    break
                reply += part
    except OSError:
        current_app.logger.error("Document malware scanner is unreachable")
        if current_app.config.get("CLAMD_FAIL_OPEN"):
            return
        raise DocumentRejected("File scanning is temporarily unavailable. Please try again later.", 503)
    verdict = reply.rstrip(b"\0").decode("utf-8", "replace")
    if verdict.endswith("FOUND"):
        current_app.logger.warning("Rejected customer document flagged by malware scanner")
        raise DocumentRejected("This file was flagged as unsafe and was not uploaded.", 422)
    if not verdict.endswith("OK"):
        current_app.logger.error("Unexpected malware scanner reply")
        if not current_app.config.get("CLAMD_FAIL_OPEN"):
            raise DocumentRejected("File scanning is temporarily unavailable. Please try again later.", 503)


def validate_document(file_name, content):
    """Return the server-trusted MIME type, or raise ``DocumentRejected``."""
    extension = document_extension(file_name)
    if extension not in ALLOWED_DOCUMENT_TYPES:
        raise DocumentRejected(f"This file type is not allowed. Upload one of: {ALLOWED_EXTENSIONS_LABEL}.", 415)
    if not _signature_matches(extension, content):
        raise DocumentRejected("The file content does not match its extension.", 415)
    scan_for_malware(content)
    return ALLOWED_DOCUMENT_TYPES[extension]


def safe_download_mime(file_name):
    """Legacy rows may carry any browser-declared type; only serve known ones."""
    return ALLOWED_DOCUMENT_TYPES.get(document_extension(file_name), "application/octet-stream")
