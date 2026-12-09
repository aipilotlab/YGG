import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models.core import AuditLog
from app.schemas.imports import AuthResponse

router = APIRouter(prefix="/api/auth", tags=["authentication"])
security = HTTPBasic(auto_error=False)


def require_admin(
    credentials: HTTPBasicCredentials | None = Depends(security),
) -> str:
    valid = credentials is not None and secrets.compare_digest(
        credentials.username.encode("utf-8"), settings.admin_username.encode("utf-8")
    ) and secrets.compare_digest(
        credentials.password.encode("utf-8"), settings.admin_password.encode("utf-8")
    )
    if not valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid administrator credentials are required",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials.username


@router.post("/login", response_model=AuthResponse)
def login(
    username: str = Depends(require_admin),
    db: Session = Depends(get_db),
) -> AuthResponse:
    db.add(
        AuditLog(
            id=uuid.uuid4(),
            actor=username,
            action="AUTH_LOGIN",
            entity_type="admin_session",
        )
    )
    db.commit()
    return AuthResponse(authenticated=True, username=username)
