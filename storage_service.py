import os
import re
import uuid
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from werkzeug.utils import secure_filename

import db

PHOTO_MAX_BYTES = 2 * 1024 * 1024       # 2 MB
CERTIFICATE_MAX_BYTES = 5 * 1024 * 1024  # 5 MB

PHOTO_ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
CERTIFICATE_ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

MAX_IMAGE_PIXELS = 40_000_000  # Guard against decompression bombs
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


class FileValidationError(ValueError):
    """Raised when an uploaded file fails size, extension, or content checks."""


class StorageServiceError(RuntimeError):
    """Raised when durable file storage fails."""


def get_local_upload_root():
    configured = os.environ.get("CAREERAI_UPLOAD_DIR", "").strip()
    if configured:
        root = os.path.abspath(configured)
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
        root = os.path.join(base_dir, "uploads", "private_resume_files")
    os.makedirs(root, exist_ok=True)
    return os.path.realpath(root)


def get_bucket_name(file_kind):
    if file_kind == "photo":
        return os.environ.get("SUPABASE_STORAGE_BUCKET_PHOTOS", "resume-photos").strip() or "resume-photos"
    return os.environ.get("SUPABASE_STORAGE_BUCKET_CERTIFICATES", "resume-certificates").strip() or "resume-certificates"


def is_supabase_storage_configured():
    url = os.environ.get("SUPABASE_URL", "").strip() or db.SUPABASE_URL
    key = (
        os.environ.get("SUPABASE_SECRET_KEY", "").strip()
        or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        or os.environ.get("SUPABASE_KEY", "").strip()
        or db.SUPABASE_KEY
    )
    return bool(url and key and db.get_supabase_client())


def sanitize_display_filename(filename, fallback="document"):
    raw = (filename or "").strip()
    cleaned = secure_filename(raw)
    if not cleaned:
        cleaned = fallback
    if len(cleaned) > 120:
        stem, ext = os.path.splitext(cleaned)
        cleaned = stem[: 120 - len(ext)] + ext
    return cleaned


def _validate_and_normalize_image(raw_bytes, max_bytes, label="Image"):
    if not raw_bytes:
        raise FileValidationError(f"{label} file is empty.")
    if len(raw_bytes) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise FileValidationError(f"{label} exceeds the {limit_mb} MB maximum file size limit.")

    # Basic magic byte guard before handing to Pillow
    is_jpeg = raw_bytes.startswith(b"\xff\xd8\xff")
    is_png = raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    if not (is_jpeg or is_png):
        raise FileValidationError(f"{label} content is not a valid JPG or PNG image.")

    try:
        img_verify = Image.open(BytesIO(raw_bytes))
        img_verify.verify()

        img = Image.open(BytesIO(raw_bytes))
        fmt = (img.format or "").upper()
        if fmt not in ("JPEG", "PNG"):
            raise FileValidationError(f"{label} must be a JPG, JPEG, or PNG image.")

        # Apply EXIF orientation so mobile camera photos never appear rotated/distorted
        img = ImageOps.exif_transpose(img)
        width, height = img.size
        if width < 10 or height < 10 or width > 8000 or height > 8000:
            raise FileValidationError(f"{label} dimensions are invalid.")

        out = BytesIO()
        if fmt == "PNG":
            if img.mode not in ("RGB", "RGBA", "L", "LA"):
                img = img.convert("RGBA")
            img.save(out, format="PNG", optimize=True)
            mime_type = "image/png"
            ext = ".png"
        else:
            if img.mode != "RGB":
                img = img.convert("RGB")
            img.save(out, format="JPEG", quality=92, optimize=True)
            mime_type = "image/jpeg"
            ext = ".jpg"

        normalized = out.getvalue()
        if len(normalized) > max_bytes:
            # Re-save JPEG at slightly lower quality if re-encoding expanded size slightly
            if ext == ".jpg":
                out2 = BytesIO()
                img.save(out2, format="JPEG", quality=82, optimize=True)
                normalized = out2.getvalue()
            if len(normalized) > max_bytes:
                limit_mb = max_bytes // (1024 * 1024)
                raise FileValidationError(f"{label} exceeds the {limit_mb} MB maximum file size limit.")

        return normalized, mime_type, ext
    except FileValidationError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        raise FileValidationError(f"{label} is corrupted or not a supported JPG/PNG image.")


def _validate_pdf(raw_bytes, max_bytes):
    if not raw_bytes:
        raise FileValidationError("Certificate PDF file is empty.")
    if len(raw_bytes) > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise FileValidationError(f"Certificate exceeds the {limit_mb} MB maximum file size limit.")

    head = raw_bytes[:1024]
    if b"%PDF-" not in head:
        raise FileValidationError("File content is not a valid PDF document.")

    try:
        reader = PdfReader(BytesIO(raw_bytes))
        if not reader.is_encrypted and len(reader.pages) < 1:
            raise FileValidationError("PDF document contains no pages.")
    except FileValidationError:
        raise
    except Exception:
        raise FileValidationError("Uploaded PDF appears corrupted or invalid.")

    return raw_bytes, "application/pdf", ".pdf"


def validate_uploaded_file(file_storage, file_kind):
    """
    Validate filename, size, and real binary content for profile photos and certificates.
    Returns (validated_bytes, safe_original_name, mime_type, normalized_ext).
    """
    if not file_storage or not getattr(file_storage, "filename", ""):
        raise FileValidationError("No file selected for upload.")

    original_name = sanitize_display_filename(
        file_storage.filename,
        fallback="photo.jpg" if file_kind == "photo" else "certificate.pdf",
    )
    _, ext = os.path.splitext(original_name.lower())

    if file_kind == "photo":
        if ext not in PHOTO_ALLOWED_EXTENSIONS:
            raise FileValidationError("Profile photo must be a JPG, JPEG, or PNG file.")
        raw_bytes = file_storage.read(PHOTO_MAX_BYTES + 1)
        if len(raw_bytes) > PHOTO_MAX_BYTES:
            raise FileValidationError("Profile photo must be 2 MB or smaller.")
        validated_bytes, mime_type, norm_ext = _validate_and_normalize_image(
            raw_bytes, PHOTO_MAX_BYTES, label="Profile photo"
        )
        return validated_bytes, original_name, mime_type, norm_ext

    if file_kind == "certificate":
        if ext not in CERTIFICATE_ALLOWED_EXTENSIONS:
            raise FileValidationError("Certificate file must be PDF, JPG, JPEG, or PNG.")
        raw_bytes = file_storage.read(CERTIFICATE_MAX_BYTES + 1)
        if len(raw_bytes) > CERTIFICATE_MAX_BYTES:
            raise FileValidationError("Certificate file must be 5 MB or smaller.")
        if ext == ".pdf":
            validated_bytes, mime_type, norm_ext = _validate_pdf(raw_bytes, CERTIFICATE_MAX_BYTES)
        else:
            validated_bytes, mime_type, norm_ext = _validate_and_normalize_image(
                raw_bytes, CERTIFICATE_MAX_BYTES, label="Certificate image"
            )
        return validated_bytes, original_name, mime_type, norm_ext

    raise FileValidationError("Unsupported upload category.")


def _safe_local_path(object_path):
    root = get_local_upload_root()
    cleaned = re.sub(r"[^a-zA-Z0-9_./-]", "_", object_path).lstrip("/")
    candidate = os.path.realpath(os.path.join(root, cleaned))
    if not (candidate == root or candidate.startswith(root + os.sep)):
        raise StorageServiceError("Invalid storage path.")
    return candidate


def store_file(student_id, resume_id, file_kind, file_storage):
    """
    Validate and store an uploaded photo or certificate privately, returning the DB file record.
    """
    validated_bytes, original_name, mime_type, norm_ext = validate_uploaded_file(file_storage, file_kind)

    stored_name = f"{uuid.uuid4().hex}{norm_ext}"
    object_path = f"student_{int(student_id)}/{file_kind}/{stored_name}"

    if is_supabase_storage_configured():
        client = db.get_supabase_client()
        bucket = get_bucket_name(file_kind)
        try:
            client.storage.from_(bucket).upload(
                path=object_path,
                file=validated_bytes,
                file_options={"content-type": mime_type, "upsert": "false"},
            )
            backend = "supabase"
            bucket_name = bucket
        except Exception as exc:
            raise StorageServiceError(
                f"Failed to upload to private Supabase Storage bucket '{bucket}': {exc}"
            ) from exc
    else:
        if db.get_database_backend() == "supabase":
            raise StorageServiceError(
                "Supabase Storage is required in production (CAREERAI_DATABASE_BACKEND=supabase) "
                "and cannot fall back to Render temporary local storage."
            )
        local_path = _safe_local_path(object_path)
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        with open(local_path, "wb") as fh:
            fh.write(validated_bytes)
        backend = "local"
        bucket_name = None

    try:
        record = db.create_resume_file(
            student_id=student_id,
            resume_id=resume_id,
            file_kind=file_kind,
            original_name=original_name,
            stored_name=stored_name,
            storage_backend=backend,
            bucket_name=bucket_name,
            object_path=object_path,
            mime_type=mime_type,
            file_size=len(validated_bytes),
        )
        if not record:
            raise StorageServiceError("Could not persist uploaded file metadata.")
        return record
    except Exception:
        # Roll back stored object if metadata insert fails
        delete_stored_object(backend, bucket_name, object_path)
        raise


def read_file_bytes(file_record):
    """Read raw file bytes from private storage after caller verifies student ownership."""
    if not file_record:
        return None
    backend = file_record.get("storage_backend")
    object_path = file_record.get("object_path")
    if backend == "supabase":
        client = db.get_supabase_client()
        bucket = file_record.get("bucket_name") or get_bucket_name(file_record.get("file_kind"))
        if not client:
            raise StorageServiceError("Supabase client is not configured.")
        try:
            return client.storage.from_(bucket).download(object_path)
        except Exception as exc:
            raise StorageServiceError(f"Could not read file from Supabase Storage: {exc}") from exc

    local_path = _safe_local_path(object_path)
    if not os.path.isfile(local_path):
        return None
    with open(local_path, "rb") as fh:
        return fh.read()


def get_short_lived_signed_url(file_record, expires_in=60):
    """Return a short-lived signed URL when using Supabase Storage (optional helper)."""
    if not file_record or file_record.get("storage_backend") != "supabase":
        return None
    client = db.get_supabase_client()
    bucket = file_record.get("bucket_name") or get_bucket_name(file_record.get("file_kind"))
    res = client.storage.from_(bucket).create_signed_url(file_record["object_path"], expires_in)
    if isinstance(res, dict):
        return res.get("signedURL") or res.get("signedUrl")
    return None


def delete_stored_object(storage_backend, bucket_name, object_path):
    """Best-effort deletion of the underlying stored object."""
    if not object_path:
        return
    try:
        if storage_backend == "supabase":
            client = db.get_supabase_client()
            if client and bucket_name:
                client.storage.from_(bucket_name).remove([object_path])
        else:
            local_path = _safe_local_path(object_path)
            if os.path.isfile(local_path):
                os.remove(local_path)
    except Exception:
        pass


def delete_file_completely(file_id, student_id):
    """Delete both database record (enforcing student_id) and underlying stored object."""
    record = db.get_resume_file_by_id(file_id, student_id)
    if not record:
        return False
    deleted = db.delete_resume_file(file_id, student_id)
    if deleted:
        delete_stored_object(
            record.get("storage_backend"),
            record.get("bucket_name"),
            record.get("object_path"),
        )
    return deleted
