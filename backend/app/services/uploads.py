import hashlib
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.core import AuditLog, ImportBatch


class DuplicateFileError(ValueError):
    def __init__(self, existing_batch_id: uuid.UUID):
        super().__init__("This exact file has already been uploaded")
        self.existing_batch_id = existing_batch_id


class UploadTooLargeError(ValueError):
    pass


async def store_upload(db: Session, upload: UploadFile, actor: str) -> ImportBatch:
    original_filename = Path(upload.filename or "").name
    suffix = Path(original_filename).suffix.lower()
    if not original_filename or suffix not in {".xlsx", ".xlsm"}:
        raise ValueError("Only .xlsx and .xlsm workbooks are supported")

    settings.upload_dir.mkdir(parents=True, exist_ok=True)
    destination = settings.upload_dir / f"{uuid.uuid4()}{suffix}"
    digest = hashlib.sha256()
    size = 0
    maximum = settings.max_upload_mb * 1024 * 1024
    try:
        with destination.open("xb") as handle:
            while chunk := await upload.read(1024 * 1024):
                size += len(chunk)
                if size > maximum:
                    raise UploadTooLargeError(
                        f"File exceeds the {settings.max_upload_mb} MB upload limit"
                    )
                digest.update(chunk)
                handle.write(chunk)
        if size == 0:
            raise ValueError("Uploaded file is empty")

        file_hash = digest.hexdigest()
        existing = db.scalar(select(ImportBatch).where(ImportBatch.sha256 == file_hash))
        if existing:
            destination.unlink(missing_ok=True)
            raise DuplicateFileError(existing.id)

        batch = ImportBatch(
            id=uuid.uuid4(),
            original_filename=original_filename,
            storage_path=str(destination.resolve()),
            sha256=file_hash,
            file_size_bytes=size,
            uploaded_by=actor,
            status="RECEIVED",
        )
        db.add(batch)
        db.add(
            AuditLog(
                id=uuid.uuid4(),
                actor=actor,
                action="FILE_UPLOADED",
                entity_type="import_batch",
                entity_id=str(batch.id),
                details={
                    "filename": original_filename,
                    "sha256": file_hash,
                    "file_size_bytes": size,
                },
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            destination.unlink(missing_ok=True)
            existing = db.scalar(select(ImportBatch).where(ImportBatch.sha256 == file_hash))
            if existing:
                raise DuplicateFileError(existing.id)
            raise
        db.refresh(batch)
        return batch
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()
