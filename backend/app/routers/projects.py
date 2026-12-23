from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional
from app import models, schemas, crud
from app.database import get_db

router = APIRouter(prefix="/api/projects", tags=["Projects"])


from app.deps import get_current_user
from datetime import date, timedelta

@router.get("", response_model=list[schemas.ProjectOut])
def read_projects(
    status: Optional[str] = Query(None),
    enterprise_id: Optional[int] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role == models.UserRole.RP:
        ent_id = current_user.enterprise_id
        projects = crud.get_projects(db, rp_id=current_user.id,
                                     enterprise_id=ent_id,
                                     status=status, search=search)
    elif current_user.role == models.UserRole.EXPERT_RCK:
        projects = crud.get_all_projects(db, status=status, search=search)
    else:
        raise HTTPException(status_code=403, detail="Нет доступа к проектам")

    return [crud.build_project_out(db, p) for p in projects]


@router.post("", response_model=schemas.ProjectOut, status_code=201)
def create_project(
    data: schemas.ProjectCreate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    if current_user.role != models.UserRole.RP:
        raise HTTPException(status_code=403, detail="Только РП может создавать проекты")

    tpl = db.get(models.Template, data.template_id)
    if not tpl or tpl.status != "Опубликован" or not tpl.tasks:
        raise HTTPException(400, "Нужен опубликованный непустой шаблон")
    if not current_user.enterprise_id:
        raise HTTPException(400, "РП не привязан к заводу")
    project = crud.create_project_from_template(
        db,
        template_id=data.template_id,
        name=data.name,
        enterprise_id=current_user.enterprise_id,
        rp_id=current_user.id, description=data.description,
    )
    if not project:
        raise HTTPException(status_code=404, detail="Шаблон не найден")
    return crud.build_project_out(db, project)


def permitted_project(db, project_id, user, write=False):
    p = db.get(models.Project, project_id)
    if not p:
        raise HTTPException(404, "Проект не найден")
    if not (user.role == models.UserRole.RP and p.rp_id == user.id and p.enterprise_id == user.enterprise_id or not write and user.role == models.UserRole.EXPERT_RCK):
        raise HTTPException(403, "Нет доступа к проекту")
    return p

@router.get("/{project_id}")
def project_details(project_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    p = permitted_project(db, project_id, user)
    return {**crud.build_project_out(db,p).model_dump(), "enterprise_id":p.enterprise_id, "tasks":[crud.build_task_out(t) for t in p.tasks]}

@router.patch("/{project_id}/start", response_model=schemas.ProjectOut)
def start_project(project_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    # Serialize launches on SQLite so parallel launches see current loads.
    from sqlalchemy import text
    db.execute(text("BEGIN IMMEDIATE"))
    p = permitted_project(db, project_id, user, True)
    if p.status != models.ProjectStatus.DRAFT or not p.tasks or any(t.assigned_user is None or not t.assigned_user.active or t.assigned_user.role != models.UserRole.DEPT_HEAD for t in p.tasks):
        raise HTTPException(400, "Назначьте всех исполнителей в черновике")
    crud.distribute_project_tasks(db, p)
    today = date.today()
    for t in p.tasks:
        duration = (t.plan_end - t.plan_start).days if t.plan_end and t.plan_start else 1
        t.plan_start = today
        t.plan_end = today + timedelta(days=duration)
    p.start_date = today
    p.plan_end_date = max(t.plan_end for t in p.tasks)
    p.status = models.ProjectStatus.IN_PROGRESS
    db.commit()
    return crud.build_project_out(db,p)

@router.patch("/{project_id}/complete", response_model=schemas.ProjectOut)
def complete_project(project_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    p = permitted_project(db, project_id, user, True)
    if p.status != models.ProjectStatus.IN_PROGRESS or not p.tasks or any(t.status != models.TaskStatus.DONE for t in p.tasks):
        raise HTTPException(400, "Сначала завершите все задачи")
    p.status = models.ProjectStatus.COMPLETED
    db.commit()
    return crud.build_project_out(db,p)
