import hashlib
import io
import logging
import mimetypes
import os
import uuid
from typing import Optional, Tuple

from config import Config

logger = logging.getLogger(__name__)

# Magic byte signatures for strong MIME validation
MAGIC_SIGNATURES = [
    (b"%PDF", "application/pdf", "pdf"),
    (b"\x89PNG\r\n\x1a\n", "image/png", "png"),
    (b"\xff\xd8\xff", "image/jpeg", "jpg"),
    (b"\xff\xd8\xff", "image/jpeg", "jpeg"),
    (b"PK\x03\x04", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "application/msword", "doc"),
]

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx", "csv"}


def inspect_magic_bytes(header: bytes, declared_ext: str) -> Optional[str]:
    """Inspect the first bytes of a file to reliably determine its MIME type,

    preventing executable or malicious files disguised as images/documents.
    """
    for magic, mime, ext in MAGIC_SIGNATURES:
        if header.startswith(magic):
            return mime
    if declared_ext.lower() == "csv":
        # CSVs are plain text; verify no binary null bytes
        if b"\x00" not in header[:1024]:
            return "text/csv"
    return None


class BaseStorageProvider:
    def put_object(self, key: str, data: bytes, content_type: str) -> str:
        raise NotImplementedError

    def get_object(self, key: str) -> Tuple[io.BytesIO, str]:
        raise NotImplementedError

    def generate_signed_url(self, key: str, expires_in: int = 900, filename: Optional[str] = None) -> Optional[str]:
        raise NotImplementedError

    def delete_object(self, key: str) -> bool:
        raise NotImplementedError

    def object_exists(self, key: str) -> bool:
        raise NotImplementedError


class LocalStorageProvider(BaseStorageProvider):
    """Local fallback storage provider with tenant directory isolation."""

    def __init__(self, root_dir: Optional[str] = None):
        self.root_dir = os.path.abspath(
            root_dir or os.environ.get("PRIVATE_DOCUMENT_ROOT") or os.path.join(os.path.dirname(__file__), "..", "private_uploads")
        )
        os.makedirs(self.root_dir, exist_ok=True)

    def _resolve_path(self, key: str) -> str:
        # Prevent path traversal
        clean_key = os.path.normpath(key).lstrip(r"\/")
        full_path = os.path.abspath(os.path.join(self.root_dir, clean_key))
        if os.path.commonpath([self.root_dir, full_path]) != self.root_dir:
            raise ValueError("Path traversal detected in storage key")
        return full_path

    def put_object(self, key: str, data: bytes, content_type: str) -> str:
        path = self._resolve_path(key)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        return key

    def get_object(self, key: str) -> Tuple[io.BytesIO, str]:
        path = self._resolve_path(key)
        if not os.path.isfile(path):
            raise FileNotFoundError(f"Storage object not found: {key}")
        with open(path, "rb") as f:
            content = f.read()
        mime, _ = mimetypes.guess_type(path)
        return io.BytesIO(content), mime or "application/octet-stream"

    def generate_signed_url(self, key: str, expires_in: int = 900, filename: Optional[str] = None) -> Optional[str]:
        # For local storage, returns None to indicate streaming through the secure application endpoint
        return None

    def delete_object(self, key: str) -> bool:
        try:
            path = self._resolve_path(key)
            if os.path.isfile(path):
                os.remove(path)
            return True
        except Exception as e:
            logger.warning("Local storage deletion failed for key %s: %s", key, e)
            return False

    def object_exists(self, key: str) -> bool:
        try:
            path = self._resolve_path(key)
            return os.path.isfile(path)
        except Exception:
            return False


class S3CompatibleStorageProvider(BaseStorageProvider):
    """Storage provider compatible with AWS S3, Cloudflare R2, and MinIO."""

    def __init__(self, bucket_name: str, endpoint_url: Optional[str] = None,
                 access_key: Optional[str] = None, secret_key: Optional[str] = None,
                 region_name: Optional[str] = None):
        import boto3
        from botocore.config import Config as BotoConfig

        self.bucket_name = bucket_name
        boto_config = BotoConfig(
            signature_version="s3v4",
            s3={"addressing_style": "path" if endpoint_url else "auto"}
        )
        self.client = boto3.client(
            "s3",
            endpoint_url=endpoint_url or None,
            aws_access_key_id=access_key or None,
            aws_secret_access_key=secret_key or None,
            region_name=region_name or "us-east-1",
            config=boto_config
        )

    def put_object(self, key: str, data: bytes, content_type: str) -> str:
        self.client.put_object(
            Bucket=self.bucket_name,
            Key=key,
            Body=data,
            ContentType=content_type,
            ServerSideEncryption="AES256"
        )
        return key

    def get_object(self, key: str) -> Tuple[io.BytesIO, str]:
        response = self.client.get_object(Bucket=self.bucket_name, Key=key)
        content_type = response.get("ContentType", "application/octet-stream")
        stream = io.BytesIO(response["Body"].read())
        return stream, content_type

    def generate_signed_url(self, key: str, expires_in: int = 900, filename: Optional[str] = None) -> Optional[str]:
        params = {"Bucket": self.bucket_name, "Key": key}
        if filename:
            params["ResponseContentDisposition"] = f'attachment; filename="{filename}"'
        return self.client.generate_presigned_url(
            "get_object",
            Params=params,
            ExpiresIn=expires_in
        )

    def delete_object(self, key: str) -> bool:
        try:
            self.client.delete_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception as e:
            logger.warning("Cloud storage deletion failed for key %s: %s", key, e)
            return False

    def object_exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False


class StorageService:
    """Enterprise Storage Service managing tenant-isolated object keys,

    cryptographic checksums, and secure pre-signed URLs.
    """

    def __init__(self):
        backend_type = os.environ.get("STORAGE_BACKEND", "local").lower()
        bucket = os.environ.get("STORAGE_BUCKET") or os.environ.get("S3_BUCKET_NAME")

        if backend_type in ("s3", "r2", "minio") and bucket:
            try:
                self.provider: BaseStorageProvider = S3CompatibleStorageProvider(
                    bucket_name=bucket,
                    endpoint_url=os.environ.get("STORAGE_ENDPOINT_URL") or os.environ.get("S3_ENDPOINT_URL"),
                    access_key=os.environ.get("STORAGE_ACCESS_KEY") or os.environ.get("AWS_ACCESS_KEY_ID"),
                    secret_key=os.environ.get("STORAGE_SECRET_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY"),
                    region_name=os.environ.get("STORAGE_REGION") or os.environ.get("AWS_REGION", "us-east-1")
                )
                self.backend_name = backend_type
                logger.info("StorageService initialized with %s provider (bucket: %s)", backend_type, bucket)
            except Exception as e:
                logger.error("Failed to initialize cloud storage provider, falling back to local: %s", e)
                self.provider = LocalStorageProvider()
                self.backend_name = "local"
        else:
            self.provider = LocalStorageProvider()
            self.backend_name = "local"

    def build_object_key(self, tenant_id: int, employee_id: int, file_uuid: str, ext: str) -> str:
        """Tenant-isolated object key scheme:

        tenants/{tenant_id}/employees/{employee_id}/{file_uuid}.{ext}
        """
        clean_ext = ext.lstrip(".").lower()
        return f"tenants/{tenant_id}/employees/{employee_id}/{file_uuid}.{clean_ext}"

    def upload(self, tenant_id: int, employee_id: int, file_data: bytes, original_filename: str, content_type: str) -> Tuple[str, str, int]:
        """Uploads file with tenant isolation, calculates SHA-256 checksum, and stores object.

        Returns (storage_key, sha256_checksum, size_bytes).
        """
        ext = original_filename.rsplit(".", 1)[-1].lower() if "." in original_filename else "bin"
        file_uuid = uuid.uuid4().hex
        key = self.build_object_key(tenant_id, employee_id, file_uuid, ext)

        checksum = hashlib.sha256(file_data).hexdigest()
        size_bytes = len(file_data)

        self.provider.put_object(key, file_data, content_type)
        return key, checksum, size_bytes

    def get_download_url_or_stream(self, key: str, expires_in: int = 900, filename: Optional[str] = None):
        """Returns signed URL if cloud provider supports it, otherwise (None, stream, content_type)."""
        signed_url = self.provider.generate_signed_url(key, expires_in=expires_in, filename=filename)
        if signed_url:
            return {"signed_url": signed_url}
        stream, content_type = self.provider.get_object(key)
        return {"stream": stream, "content_type": content_type}

    def delete(self, key: str) -> bool:
        if not key:
            return True
        return self.provider.delete_object(key)

    def exists(self, key: str) -> bool:
        if not key:
            return False
        return self.provider.object_exists(key)


# Global singleton instance
storage_service = StorageService()
