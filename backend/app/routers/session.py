from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app import models
from app.database import get_db
from app.deps import get_current_user
from app.security import issue_token, verify_password
router = APIRouter(prefix='/api')
class Login(BaseModel):
    login: str
    password: str = Field(max_length=128)
@router.post('/auth/login')
def login(data:Login, db:Session=Depends(get_db)):
    u=db.query(models.User).filter_by(email=data.login.strip().lower()).first()
    if not u or not u.active or not verify_password(data.password,u.password_hash):
        raise HTTPException(401,'Неверный email или пароль')
    return {'token':issue_token(u.id),'user':{'id':u.id,'name':u.full_name,'email':u.email,'role':u.role.value,'enterpriseId':u.enterprise_id}}
@router.get('/profile')
def profile(u:models.User=Depends(get_current_user)):
    return {'fullName':u.full_name,'email':u.email,'position':u.role.value,'department':u.department or '—','factory':u.enterprise.name if u.enterprise else '—','role':{models.UserRole.DEPT_HEAD:'head',models.UserRole.EMPLOYEE:'employee',models.UserRole.RP:'rp',models.UserRole.ADMIN:'admin',models.UserRole.EXPERT_RCK:'expert',models.UserRole.METHODOLOGIST:'methodologist'}[u.role],'notifications':{'tasks':True,'projects':True,'weekly':False}}
