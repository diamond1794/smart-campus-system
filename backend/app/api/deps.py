from collections.abc import Callable

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.models import User
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    try:
        user_id, token_version = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise unauthorized from None
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.account_status != "active" or user.token_version != token_version:
        raise unauthorized
    return user


def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    if credentials is None:
        return None
    try:
        user_id, token_version = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid authentication token") from None
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None or user.account_status != "active" or user.token_version != token_version:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def require_roles(*role_codes: str) -> Callable:
    def check_role(user: User = Depends(get_current_user)) -> User:
        current = {role.role_code for role in user.roles}
        if not current.intersection(role_codes):
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user

    return check_role


def record_audit(db: Session, actor_id: int | None, action: str, entity: str,
                 entity_id: int | None = None, details: dict | None = None) -> None:
    from app.db.models import AuditLog

    db.add(AuditLog(actor_user_id=actor_id, action_code=action, entity_type=entity,
                    entity_id=entity_id, details=details))
