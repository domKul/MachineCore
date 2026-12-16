import hashlib
import os
import shutil
import tempfile
import uuid
from pathlib import Path

from django.conf import settings


def _organization_directory(organization_id) -> Path:
    root = Path(settings.FILE_STORAGE_ROOT).resolve()
    directory = (root / str(organization_id)).resolve()
    if directory.parent != root:
        raise ValueError("Nieprawidłowy zakres magazynu plików.")
    return directory


def store_upload(*, organization_id, upload) -> tuple[str, int, str, str]:
    directory = _organization_directory(organization_id)
    directory.mkdir(parents=True, exist_ok=True)
    storage_key = uuid.uuid4().hex
    final_path = directory / storage_key
    fd, temporary_name = tempfile.mkstemp(prefix=".upload-", dir=directory)
    size = 0
    digest = hashlib.sha256()
    sample = bytearray()
    try:
        with os.fdopen(fd, "wb") as destination:
            for chunk in upload.chunks():
                size += len(chunk)
                if size > settings.FILE_MAX_UPLOAD_BYTES:
                    raise ValueError("Plik przekracza skonfigurowany limit przesyłania.")
                digest.update(chunk)
                if len(sample) < 8192:
                    sample.extend(chunk[: 8192 - len(sample)])
                destination.write(chunk)
            destination.flush()
            os.fsync(destination.fileno())
        os.replace(temporary_name, final_path)
        directory_fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        detected_type = detect_content_type(bytes(sample), upload.name)
        return storage_key, size, digest.hexdigest(), detected_type
    except Exception:
        Path(temporary_name).unlink(missing_ok=True)
        final_path.unlink(missing_ok=True)
        raise


def file_path(*, organization_id, storage_key) -> Path:
    if not storage_key.isalnum() or len(storage_key) != 32:
        raise ValueError("Nieprawidłowy identyfikator pliku.")
    directory = _organization_directory(organization_id)
    path = (directory / storage_key).resolve()
    if path.parent != directory:
        raise ValueError("Nieprawidłowa ścieżka pliku.")
    return path


def delete_stored_file(*, organization_id, storage_key) -> None:
    file_path(organization_id=organization_id, storage_key=storage_key).unlink(missing_ok=True)


def delete_organization_storage(*, organization_id) -> None:
    organization_id = uuid.UUID(str(organization_id))
    raw_directory = Path(settings.FILE_STORAGE_ROOT).resolve() / str(organization_id)
    if raw_directory.is_symlink():
        raise OSError("Nieprawidłowy katalog firmy.")
    directory = _organization_directory(organization_id)
    if directory.exists():
        shutil.rmtree(directory)


def detect_content_type(sample: bytes, filename: str) -> str:
    if sample.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if sample.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if sample.startswith(b"RIFF") and sample[8:12] == b"WEBP":
        return "image/webp"
    if sample.startswith(b"%PDF-"):
        return "application/pdf"
    suffix = Path(filename).suffix.lower()
    if sample.startswith(b"PK\x03\x04"):
        office_types = {
            ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
        if suffix in office_types:
            return office_types[suffix]
    if suffix in {".txt", ".csv"} and b"\x00" not in sample:
        try:
            sample.decode("utf-8")
        except UnicodeDecodeError:
            pass
        else:
            return "text/plain"
    return "application/octet-stream"
