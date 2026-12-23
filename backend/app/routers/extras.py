from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from app import models, schemas, crud
from app.database import get_db
from app.deps import get_current_user, require_role
from app.security import password_hash
from app.routers.tasks import can_manage
from openpyxl import load_workbook
from io import BytesIO
from urllib.parse import quote
from datetime import datetime
import re
router = APIRouter(prefix='/api')
WORK_ROLES = {models.UserRole.METHODOLOGIST.value,models.UserRole.RP.value,models.UserRole.DEPT_HEAD.value,models.UserRole.EMPLOYEE.value}

def validate_employee(data, db, exclude=None):
    email=data.email.strip().lower()
    if not data.full_name.strip() or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or data.role not in WORK_ROLES or not db.get(models.Enterprise,data.enterprise_id):
        raise HTTPException(422,'Проверьте ФИО, Email, роль и завод')
    if data.role in (models.UserRole.DEPT_HEAD.value, models.UserRole.EMPLOYEE.value) and not (data.department or '').strip():
        raise HTTPException(422,'Укажите отдел')
    if db.query(models.User).filter(models.User.email==email,models.User.id!=exclude).first():
        raise HTTPException(409,f'Email уже существует: {email}')
    data.department=(data.department or '').strip() or None
    if data.department:
        for name in crud.get_departments(db,data.enterprise_id):
            if name.casefold()==data.department.casefold():
                data.department=name
                break
    if data.role == models.UserRole.DEPT_HEAD.value:
        heads=db.query(models.User).filter(models.User.active.is_(True),models.User.enterprise_id==data.enterprise_id,models.User.role==models.UserRole.DEPT_HEAD,models.User.id!=exclude).all()
        if any((x.department or '').strip().casefold()==(data.department or '').casefold() for x in heads):
            raise HTTPException(409,'В отделе уже есть начальник')
    data.email=email
    return data

@router.post('/enterprises/{enterprise_id}/import')
async def import_employees(enterprise_id:int,file:UploadFile=File(...),password:str=Form(...),db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    require_role(u,models.UserRole.ADMIN)
    if len(password)<10 or len(password)>128: raise HTTPException(422,'Пароль: 10–128 символов')
    if not db.get(models.Enterprise,enterprise_id): raise HTTPException(404,'Завод не найден')
    content=await file.read(5*1024*1024+1)
    if len(content)>5*1024*1024: raise HTTPException(413,'Максимум 5 МБ')
    try:
        book=load_workbook(BytesIO(content),read_only=True,data_only=True)
        rows=book.active.iter_rows(values_only=True)
        headers=[str(x or '').strip().lower() for x in next(rows)]
        indices=[headers.index(h) for h in ('фио','email','роль','отдел')]
        entries=[]; emails=set()
        for number,row in enumerate(rows,2):
            if not any(row): continue
            if len(entries)>=1000: raise ValueError('Максимум 1000 сотрудников')
            name,email,role,department=[str(row[i] or '').strip() for i in indices]
            try: data=validate_employee(schemas.UserCreate(full_name=name,email=email,role=role,department=department,enterprise_id=enterprise_id),db)
            except HTTPException as e: raise ValueError(f'Строка {number}: {e.detail}')
            if data.email in emails: raise ValueError(f'Строка {number}: повтор Email')
            if data.role==models.UserRole.DEPT_HEAD.value and any(x.role==data.role and (x.department or '').casefold()==(data.department or '').casefold() for x in entries): raise ValueError(f'Строка {number}: повтор начальника отдела')
            emails.add(data.email); entries.append(data)
        book.close()
        if not entries: raise ValueError('Нет сотрудников')
    except Exception as e:
        raise HTTPException(422,f'Ошибка Excel: {e}')
    for data in entries:
        db.add(models.User(full_name=data.full_name,email=data.email,role=models.UserRole(data.role),department=data.department,enterprise_id=enterprise_id,password_hash=password_hash(password)))
    db.commit()
    return {'created':len(entries)}

@router.put('/users/{user_id}',response_model=schemas.UserOut)
def edit_user(user_id:int,data:schemas.UserCreate,db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    require_role(u,models.UserRole.ADMIN)
    target=db.get(models.User,user_id)
    if not target or not target.active or target.role.value not in WORK_ROLES: raise HTTPException(404,'Сотрудник не найден')
    validate_employee(data,db,user_id)
    if target.enterprise_id!=data.enterprise_id or target.role.value!=data.role or target.department!=data.department:
        managed_tasks=db.query(models.ProjectTask).join(models.Project).filter(models.Project.status!=models.ProjectStatus.COMPLETED,models.ProjectTask.status!=models.TaskStatus.DONE).all()
        if db.query(models.ProjectTask).filter_by(assigned_user_id=user_id).first() or db.query(models.Project).filter_by(rp_id=user_id).first() or (target.role==models.UserRole.DEPT_HEAD and any(can_manage(t,target) for t in managed_tasks)):
            raise HTTPException(409,'Нельзя сменить завод, роль или отдел участника проекта')
    target.full_name=data.full_name;target.email=data.email;target.role=models.UserRole(data.role);target.department=data.department;target.enterprise_id=data.enterprise_id
    if data.password: target.password_hash=password_hash(data.password)
    db.commit();return crud.build_user_out(target)

@router.delete('/users/{user_id}',status_code=204)
def deactivate_user(user_id:int,db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    require_role(u,models.UserRole.ADMIN)
    target=db.get(models.User,user_id)
    if not target or not target.active or target.role.value not in WORK_ROLES: raise HTTPException(404,'Сотрудник не найден')
    if db.query(models.Project).filter(models.Project.rp_id==user_id,models.Project.status!=models.ProjectStatus.COMPLETED).first(): raise HTTPException(409,'У сотрудника есть незавершенный проект')
    tasks=db.query(models.ProjectTask).join(models.Project).filter(models.Project.status!=models.ProjectStatus.COMPLETED,models.ProjectTask.status!=models.TaskStatus.DONE).all()
    if any(t.assigned_user_id==user_id or (target.role==models.UserRole.DEPT_HEAD and can_manage(t,target)) for t in tasks): raise HTTPException(409,'Сначала передайте незавершенные задачи')
    target.active=False;db.commit()
    return Response(status_code=204)

def accessible(db,task_id,u):
    t=db.get(models.ProjectTask,task_id)
    if not t: raise HTTPException(404,'Задача не найдена')
    if t.assigned_user_id!=u.id and not can_manage(t,u): raise HTTPException(403,'Нет доступа')
    return t

@router.post('/tasks/{task_id}/files')
async def upload(task_id:int,file:UploadFile=File(...),db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    t=accessible(db,task_id,u)
    if t.assigned_user_id!=u.id or t.status not in (models.TaskStatus.IN_PROGRESS,models.TaskStatus.REWORK) or t.project.status!=models.ProjectStatus.IN_PROGRESS: raise HTTPException(403,'Файлы загружает исполнитель задачи в работе')
    name=(file.filename or 'file').replace('\\','/').split('/')[-1][:200]
    content=await file.read(10*1024*1024+1)
    if len(content)>10*1024*1024 or not content: raise HTTPException(413,'Файл должен быть от 1 байта до 10 МБ')
    if len(t.files)>=10: raise HTTPException(422,'Максимум 10 файлов на задачу')
    item=models.Artifact(task_id=t.id,name=name,content=content)
    db.add(item);db.commit();return {'id':item.id,'name':item.name,'size':len(content)}

@router.get('/tasks/{task_id}/files/{file_id}')
def download(task_id:int,file_id:int,db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    accessible(db,task_id,u)
    item=db.query(models.Artifact).filter_by(id=file_id,task_id=task_id).first()
    if not item: raise HTTPException(404,'Файл не найден')
    return Response(item.content,media_type='application/octet-stream',headers={'Content-Disposition':"attachment; filename*=UTF-8''"+quote(item.name),'X-Content-Type-Options':'nosniff'})

@router.get('/notifications')
def notifications(db:Session=Depends(get_db),u:models.User=Depends(get_current_user)):
    rows=db.query(models.ProjectTask).join(models.Project).filter(models.Project.status==models.ProjectStatus.IN_PROGRESS).all()
    out=[]
    for t in rows:
        if t.assigned_user_id==u.id and t.status==models.TaskStatus.NOT_STARTED:
            out.append({'id':f'assigned-{t.id}','text':f'Назначена задача: {t.name}','path':'/tasks/my'})
        if t.assigned_user_id==u.id and t.status==models.TaskStatus.REWORK:
            out.append({'id':f'rework-{t.id}','text':f'Возвращена на доработку: {t.name}','path':'/tasks/my'})
        if can_manage(t,u) and ((u.role==models.UserRole.DEPT_HEAD and t.status==models.TaskStatus.UNDER_REVIEW) or (u.role==models.UserRole.RP and t.status==models.TaskStatus.RP_REVIEW)):
            out.append({'id':f'review-{t.id}','text':f'На проверке: {t.name}','path':f'/projects/{t.project_id}' if u.role==models.UserRole.RP else '/tasks/department'})
    if u.role == models.UserRole.EXPERT_RCK:
        for tpl in db.query(models.Template).filter_by(status="На проверке").all():
            out.append({"id":f"template-{tpl.id}","text":f"Методология на проверке: {tpl.name}","path":f"/templates/{tpl.id}"})
    return out
