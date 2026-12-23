from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app import models, schemas, crud
from app.database import get_db
from app.deps import get_current_user, require_role

router = APIRouter(prefix="/api/tasks", tags=["Tasks"])


@router.get("", response_model=list[schemas.TaskOut])
def read_my_tasks(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Экран «Мои задачи». Видит любой пользователь — только свои."""
    require_role(current_user, models.UserRole.DEPT_HEAD, models.UserRole.EMPLOYEE)
    tasks = crud.get_my_tasks(db, current_user.id)
    return [crud.build_task_out(t) for t in tasks]


@router.get("/department", response_model=list[schemas.TaskOut])
def read_department_tasks(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Экран «Задачи отдела». Только для Начальника."""
    require_role(current_user, models.UserRole.DEPT_HEAD)
    tasks = crud.get_department_tasks(db, current_user)
    return [crud.build_task_out(t) for t in tasks]


@router.get("/{task_id}", response_model=schemas.TaskOut)
def read_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    task = db.query(models.ProjectTask).filter(models.ProjectTask.id == task_id).first()
    if not task:
        raise HTTPException(404, "Задача не найдена")
    # Доступ: владелец, РП проекта, начальник того же завода, РЦК (сводка)
    if not (task.assigned_user_id == current_user.id
            or can_manage(task, current_user)):
        raise HTTPException(403, "Нет доступа к задаче")
    return crud.build_task_out(task)


@router.patch("/{task_id}/assign", response_model=schemas.TaskOut)
def assign_task(
    task_id: int,
    data: schemas.TaskAssign,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """РП назначает «красную» задачу; Начальник делегирует подчинённому."""
    require_role(current_user, models.UserRole.RP, models.UserRole.DEPT_HEAD)
    task = db.get(models.ProjectTask, task_id)
    assignee = db.get(models.User, data.assigned_user_id)
    if not task or not assignee or not assignee.active:
        raise HTTPException(404, "Задача или сотрудник не найден")
    if not can_manage(task, current_user) or assignee.enterprise_id != task.project.enterprise_id or assignee.role not in (models.UserRole.DEPT_HEAD, models.UserRole.EMPLOYEE, models.UserRole.RP):
        raise HTTPException(403, "Нет права назначать этого исполнителя")
    if current_user.role == models.UserRole.RP and (task.project.status != models.ProjectStatus.DRAFT or assignee.role != models.UserRole.DEPT_HEAD):
        raise HTTPException(403, "РП назначает начальника отдела в черновике")
    if current_user.role == models.UserRole.DEPT_HEAD and (task.project.status != models.ProjectStatus.IN_PROGRESS or (assignee.department or "").casefold() != (current_user.department or "").casefold() or assignee.id != current_user.id and assignee.role != models.UserRole.EMPLOYEE):
        raise HTTPException(403, "Только сотрудники своего отдела")
    if task.project.status == models.ProjectStatus.COMPLETED or task.status not in (models.TaskStatus.UNASSIGNED, models.TaskStatus.NOT_STARTED):
        raise HTTPException(400, "Нельзя переназначить начатую задачу")
    if current_user.role == models.UserRole.RP:
        task.target_department = assignee.department
    result = crud.assign_task(db, task_id, data.assigned_user_id)
    if result is None:
        raise HTTPException(404, "Задача не найдена")
    if result == "wrong_enterprise":
        raise HTTPException(400, "Сотрудник с другого завода")
    return crud.build_task_out(result)


@router.patch("/{task_id}/status", response_model=schemas.TaskOut)
def update_status(
    task_id: int,
    data: schemas.TaskStatusUpdate,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    task = db.get(models.ProjectTask, task_id)
    if not task:
        raise HTTPException(404, "Задача не найдена")
    if task.project.status != models.ProjectStatus.IN_PROGRESS:
        raise HTTPException(400, "Проект не запущен или завершен")
    try:
        ns = models.TaskStatus(data.status)
    except ValueError:
        raise HTTPException(422, "Неизвестный статус")
    S = models.TaskStatus
    R = models.UserRole
    own = task.assigned_user_id == current_user.id
    if own and task.status == S.NOT_STARTED and ns == S.IN_PROGRESS:
        pass
    elif own and task.status in (S.IN_PROGRESS,S.REWORK) and ns == S.UNDER_REVIEW:
        ns = S.RP_REVIEW if current_user.role == R.DEPT_HEAD else S.UNDER_REVIEW
    elif current_user.role == R.DEPT_HEAD and can_manage(task,current_user) and not own and task.status == S.UNDER_REVIEW and ns in (S.RP_REVIEW,S.IN_PROGRESS):
        pass
    elif current_user.role == R.RP and can_manage(task,current_user) and task.status == S.RP_REVIEW and ns in (S.DONE,S.IN_PROGRESS):
        pass
    else:
        raise HTTPException(403, "Недоступный переход статуса")
    if task.status in (S.UNDER_REVIEW,S.RP_REVIEW) and ns == S.IN_PROGRESS:
        ns = S.REWORK
    task.status = ns
    if ns == models.TaskStatus.DONE:
        from datetime import date
        task.fact_end = date.today()
    db.commit()
    return crud.build_task_out(task)


def can_manage(task, user):
    if user.role == models.UserRole.RP:
        return task.project.rp_id == user.id and task.project.enterprise_id == user.enterprise_id
    return (user.role == models.UserRole.DEPT_HEAD and task.project.enterprise_id == user.enterprise_id and bool(user.department) and (task.target_department or "").strip().casefold() == user.department.strip().casefold())
