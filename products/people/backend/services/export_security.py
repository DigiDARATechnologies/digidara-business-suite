"""CSV/Excel formula-injection escaping and optional ClamAV malware scanning (F-14)."""
import logging
import os
import socket
import struct
from typing import Tuple

logger = logging.getLogger(__name__)

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value) -> str:
    """Neutralize CSV/Excel formula injection by prefixing dangerous leading characters."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _FORMULA_PREFIXES:
        return "'" + text
    return text


def sanitize_csv_row(row) -> list:
    return [sanitize_csv_cell(cell) for cell in row]


def scan_bytes_clamav(content: bytes) -> Tuple[bool, str]:
    """Scan uploaded bytes with ClamAV clamd INSTREAM if CLAMAV_HOST is configured.

    Returns (is_clean, reason). Fails closed only if CLAMAV_REQUIRED=true.
    """
    host = os.environ.get("CLAMAV_HOST", "").strip()
    if not host:
        return True, "clamav_not_configured"
    port = int(os.environ.get("CLAMAV_PORT", "3310"))
    required = os.environ.get("CLAMAV_REQUIRED", "false").strip().lower() in ("1", "true", "yes")
    try:
        with socket.create_connection((host, port), timeout=5) as sock:
            sock.sendall(b"zINSTREAM\0")
            chunk_size = 8192
            for idx in range(0, len(content), chunk_size):
                chunk = content[idx:idx + chunk_size]
                sock.sendall(struct.pack(">I", len(chunk)) + chunk)
            sock.sendall(struct.pack(">I", 0))
            reply = sock.recv(4096).decode("utf-8", errors="replace").strip("\x00\r\n ")
        if "FOUND" in reply:
            logger.warning("clamav_malware_detected reply=%s", reply)
            return False, "Malware detected in uploaded file."
        return True, "clean"
    except Exception:
        logger.warning("clamav_scan_unavailable")
        if required:
            return False, "Malware scanner unavailable."
        return True, "clamav_unavailable_soft_skip"
