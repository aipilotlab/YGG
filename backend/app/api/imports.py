import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import require_admin
from app.core.database import get_db
from app.ingestion.parser import WorkbookStructureError
from app.ingestion.pipeline import process_import
from app.models.core import ImportBatch
from app.schemas.imports import ImportBatchOut, UploadResponse
from app.services.uploads import (
    DuplicateFileError,
    UploadTooLargeError,
    store_upload,
)

router = APIRouter(prefix="/api/imports", tags=["imports"])


@router.post("", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_import(
    file: UploadFile = File(...),
    username: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> UploadResponse:
    try:
        batch = await store_upload(db, file, username)
    except DuplicateFileError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": str(exc),
                "existing_batch_id": str(exc.existing_batch_id),
            },
        ) from exc
    except UploadTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    try:
        completed = process_import(db, batch)
    except WorkbookStructureError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"message": str(exc), "batch_id": str(batch.id)},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "message": "Import failed; the original file and failure record were retained",
                "batch_id": str(batch.id),
            },
        ) from exc
    return UploadResponse(
        batch_id=completed.id,
        status=completed.status,
        quality_report=completed.quality_report,
    )


@router.get("", response_model=list[ImportBatchOut])
def list_imports(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> list[ImportBatch]:
    return list(
        db.scalars(
            select(ImportBatch)
            .order_by(ImportBatch.uploaded_at.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )


@router.get("/{batch_id}", response_model=ImportBatchOut)
def get_import(
    batch_id: uuid.UUID,
    _: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> ImportBatch:
    batch = db.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Import batch not found")
    return batch
