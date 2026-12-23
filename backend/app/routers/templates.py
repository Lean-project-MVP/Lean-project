from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from app import models, schemas, crud
from app.database import get_db
from app.deps import get_current_user, require_role

router = APIRouter(prefix="/api/templates", tags=["Templates"])
R = models.UserRole
DRAFT, REVIEW, PUBLISHED = "Черновик", "На проверке", "Опубликован"

def visible(tpl, user):
    if user.role == R.METHODOLOGIST:
        return tpl.creator_id == user.id
    if user.role == R.RP:
        return tpl.status == PUBLISHED
    if user.role == R.EXPERT_RCK:
        # Legacy expert drafts remain editable; methodologist drafts are private until submission.
        return tpl.status != DRAFT or not tpl.creator_id or tpl.creator_id == user.id
    return False

def get_template(db, template_id, user):
    tpl = db.get(models.Template, template_id)
    if not tpl:
        raise HTTPException(404, "Шаблон не найден")
    if not visible(tpl, user):
        # Experts can collaborate on legacy expert-created drafts.
        creator = db.get(models.User, tpl.creator_id) if tpl.creator_id else None
        if not (user.role == R.EXPERT_RCK and creator and creator.role != R.METHODOLOGIST):
            raise HTTPException(403, "Нет доступа к шаблону")
    return tpl

def editable(tpl, user):
    if user.role == R.METHODOLOGIST and tpl.creator_id == user.id and tpl.status == DRAFT:
        return
    if user.role == R.EXPERT_RCK and tpl.status in (DRAFT, REVIEW):
        return
    raise HTTPException(400 if tpl.status == PUBLISHED else 403, "Шаблон недоступен для редактирования")

@router.get("", response_model=list[schemas.TemplateOut])
def read_templates(status: str | None = Query(None), search: str | None = Query(None), db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    require_role(current_user, R.EXPERT_RCK, R.RP, R.METHODOLOGIST)
    rows = crud.get_templates(db, status=status, search=search, only_published=current_user.role == R.RP)
    result = []
    for tpl in rows:
        try:
            get_template(db, tpl.id, current_user)
        except HTTPException as e:
            if e.status_code == 403:
                continue
            raise
        result.append(crud.build_template_out(tpl))
    return result

@router.post("", response_model=schemas.TemplateOut, status_code=201)
def create_template(data: schemas.TemplateCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    require_role(current_user, R.EXPERT_RCK, R.METHODOLOGIST)
    if not data.name.strip():
        raise HTTPException(422, "Укажите название методологии")
    return crud.build_template_out(crud.create_template(db, data, current_user.id))

@router.get("/departments", response_model=list[str])
def departments(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    require_role(user, R.EXPERT_RCK, R.RP, R.METHODOLOGIST)
    users = crud.get_users(db, enterprise_id=user.enterprise_id) if user.role == R.RP else crud.get_users(db)
    names = {}
    for u in users:
        if u.department and u.department.strip():
            names.setdefault(u.department.strip().casefold(), u.department.strip())
    return sorted(names.values())

@router.get("/{template_id}", response_model=schemas.TemplateOut)
def read_template(template_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return crud.build_template_out(get_template(db, template_id, current_user))

@router.get("/{template_id}/tasks", response_model=list[schemas.TemplateTaskOut])
def read_template_tasks(template_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    return get_template(db, template_id, current_user).tasks

def validate_task(t, blocks):
    if not t.name.strip() or not t.target_department.strip():
        raise HTTPException(422, "Проверьте название и отдел задачи")
    if t.block_name not in blocks:
        raise HTTPException(422, "Выберите существующий блок")

@router.post("/{template_id}/tasks", response_model=schemas.TemplateTaskOut, status_code=201)
def add_template_task(template_id: int, data: schemas.TemplateTaskCreate, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    tpl = get_template(db, template_id, current_user)
    editable(tpl, current_user)
    validate_task(data, tpl.blocks)
    return crud.add_template_task(db, template_id, data)

@router.patch("/{template_id}/publish", response_model=schemas.TemplateOut)
def publish_template(template_id: int, db: Session = Depends(get_db), current_user: models.User = Depends(get_current_user)):
    require_role(current_user, R.EXPERT_RCK)
    tpl = get_template(db, template_id, current_user)
    editable(tpl, current_user)
    if not tpl.tasks:
        raise HTTPException(400, "Нужен непустой шаблон")
    return crud.build_template_out(crud.publish_template(db, template_id))

class TemplateSave(BaseModel):
    tasks: list[schemas.TemplateTaskCreate]
    blocks: list[str] | None = None
    status: str | None = None

@router.put("/{template_id}", response_model=schemas.TemplateOut)
def replace_template(template_id: int, data: TemplateSave, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    tpl = get_template(db, template_id, user)
    editable(tpl, user)
    status = data.status or tpl.status
    allowed = (DRAFT, REVIEW) if user.role == R.METHODOLOGIST else (tpl.status, PUBLISHED)
    if status not in allowed:
        raise HTTPException(403, "Недопустимый статус для вашей роли")
    if status in (REVIEW, PUBLISHED) and not data.tasks:
        raise HTTPException(400, "Добавьте хотя бы одну задачу")
    blocks = data.blocks if data.blocks is not None else tpl.blocks
    if not blocks or any(not b.strip() or b != b.strip() or len(b) > 150 for b in blocks) or len({b.casefold() for b in blocks}) != len(blocks):
        raise HTTPException(422, "Укажите уникальные непустые названия блоков (до 150 символов)")
    for t in data.tasks:
        validate_task(t, blocks)
    tpl.blocks = blocks
    tpl.tasks = [models.TemplateTask(**t.model_dump()) for t in sorted(data.tasks, key=lambda t: blocks.index(t.block_name))]
    tpl.status = status
    db.commit()
    return crud.build_template_out(tpl)
