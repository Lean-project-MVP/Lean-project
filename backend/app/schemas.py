from pydantic import BaseModel, ConfigDict, Field
from datetime import date
from typing import Optional


# ---------- Projects ----------
class ProjectCreate(BaseModel):
    template_id: int
    name: str
    description: Optional[str] = None


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str] = None
    status: str
    enterprise_name: Optional[str] = None
    rp_name: Optional[str] = None
    start_date: Optional[date] = None
    plan_end_date: Optional[date] = None
    progress: int = 0
    display_status: str = ""


# ---------- Templates ----------
class TemplateCreate(BaseModel):
    name: str
    description: Optional[str] = None


class TemplateTaskCreate(BaseModel):
    name: str                      # обязательно
    target_department: str = Field(min_length=1, max_length=120)
    description: Optional[str] = None
    block_name: str = Field(default="Основной блок", min_length=1, max_length=150)
    duration_days: int = Field(default=1, ge=1, le=3650, strict=True)


class TemplateTaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str] = None
    target_department: str
    duration_days: int
    block_name: str = "Основной блок"


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str] = None
    status: str
    task_count: int
    creator_id: int | None = None
    blocks: list[str] = Field(default_factory=lambda: ["Основной блок"])


# ---------- Enterprises ----------
class EnterpriseCreate(BaseModel):
    name: str
    region: Optional[str] = None


class EnterpriseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    region: Optional[str] = None
    users_count: int = 0


# ---------- Users ----------
class UserCreate(BaseModel):
    password: Optional[str] = Field(default=None, min_length=10, max_length=128)
    full_name: str
    email: str
    role: str
    department: Optional[str] = None
    enterprise_id: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    active: bool = True
    full_name: str
    email: str
    role: str
    department: Optional[str] = None
    enterprise_id: Optional[int] = None
    enterprise_name: Optional[str] = None


# ---------- Tasks ----------
class ArtifactOut(BaseModel):
    id: int
    name: str
    size: int

class TaskOut(BaseModel):
    files: list[ArtifactOut] = Field(default_factory=list)
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    description: Optional[str] = None
    status: str
    target_department: Optional[str] = None
    plan_start: Optional[date] = None
    plan_end: Optional[date] = None
    fact_end: Optional[date] = None
    assigned_user_id: Optional[int] = None
    assigned_user_name: Optional[str] = None
    block_name: str = "Основной блок"
    project_id: int
    project_name: Optional[str] = None


class TaskAssign(BaseModel):
    assigned_user_id: int


class TaskStatusUpdate(BaseModel):
    status: str


class TaskCreate(BaseModel):
    name: str
    target_department: Optional[str] = None
    description: Optional[str] = None