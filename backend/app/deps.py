from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app import models
from app.database import get_db
from app.security import token_user
import jwt
bearer = HTTPBearer(auto_error=False)

def get_current_user(db: Session = Depends(get_db), auth: HTTPAuthorizationCredentials = Depends(bearer)) -> models.User:
    try:
        if not auth: raise ValueError()
        user = db.get(models.User, token_user(auth.credentials))
        if not user or not user.active: raise ValueError()
    except (ValueError, jwt.PyJWTError):
        raise HTTPException(401, "Войдите в систему", headers={"WWW-Authenticate":"Bearer"})
    return user

def require_role(user: models.User, *allowed: models.UserRole):
    if user.role not in allowed:
        raise HTTPException(403, "Нет доступа к этому действию")
