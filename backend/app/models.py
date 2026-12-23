from sqlalchemy import Column, Integer, String, ForeignKey, Date, Enum, LargeBinary, Boolean, JSON
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class UserRole(str, enum.Enum):
    METHODOLOGIST = "Методолог"
    EXPERT_RCK = "Эксперт РЦК"
    ADMIN = "Администратор"
    RP = "РП"
    DEPT_HEAD = "Начальник отдела"
    EMPLOYEE = "Сотрудник"


class ProjectStatus(str, enum.Enum):
    DRAFT = "Черновик"
    IN_PROGRESS = "В работе"
    COMPLETED = "Завершен"


class TaskStatus(str, enum.Enum):
    UNASSIGNED = "Не назначено"
    NOT_STARTED = "Не начато"
    IN_PROGRESS = "В работе"
    UNDER_REVIEW = "На проверке у начальника отдела"
    RP_REVIEW = "На проверке у РП"
    REWORK = "На доработке"
    DONE = "Выполнено"


class Enterprise(Base):
    __tablename__ = "enterprises"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    region = Column(String)
    users = relationship("User", back_populates="enterprise")


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String)
    email = Column(String, unique=True, index=True)
    active = Column(Boolean, default=True, nullable=False)
    password_hash = Column(String, nullable=True)
    role = Column(Enum(UserRole))
    department = Column(String, nullable=True)
    enterprise_id = Column(Integer, ForeignKey("enterprises.id"))
    enterprise = relationship("Enterprise", back_populates="users")


class Template(Base):
    __tablename__ = "templates"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String)
    description = Column(String, nullable=True)
    status = Column(String, default="Черновик")
    blocks = Column(JSON, default=lambda: ["Основной блок"], nullable=False)
    creator_id = Column(Integer, ForeignKey("users.id"))
    tasks = relationship("TemplateTask", back_populates="template", cascade="all, delete-orphan", order_by="TemplateTask.id")


class TemplateTask(Base):
    __tablename__ = "template_tasks"
    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("templates.id"))
    name = Column(String)
    description = Column(String, nullable=True)
    block_name = Column(String, default="Основной блок", nullable=False)
    target_department = Column(String)
    duration_days = Column(Integer, default=1)
    template = relationship("Template", back_populates="tasks")


class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, index=True)
    template_id = Column(Integer, ForeignKey("templates.id"))
    name = Column(String)
    description = Column(String, nullable=True)
    enterprise_id = Column(Integer, ForeignKey("enterprises.id"))
    rp_id = Column(Integer, ForeignKey("users.id"))
    status = Column(Enum(ProjectStatus), default=ProjectStatus.DRAFT)
    start_date = Column(Date, nullable=True)
    plan_end_date = Column(Date, nullable=True)
    tasks = relationship("ProjectTask", back_populates="project", cascade="all, delete-orphan", order_by="ProjectTask.id")
    enterprise = relationship("Enterprise")
    rp = relationship("User", foreign_keys=[rp_id])


class ProjectTask(Base):
    __tablename__ = "project_tasks"
    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"))
    name = Column(String)
    description = Column(String, nullable=True)
    block_name = Column(String, default="Основной блок", nullable=False)
    target_department = Column(String)
    assigned_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    plan_start = Column(Date, nullable=True)
    plan_end = Column(Date, nullable=True)
    fact_end = Column(Date, nullable=True)
    status = Column(Enum(TaskStatus), default=TaskStatus.UNASSIGNED)
    project = relationship("Project", back_populates="tasks")
    files = relationship("Artifact", back_populates="task", cascade="all, delete-orphan")
    assigned_user = relationship("User", foreign_keys=[assigned_user_id])

class Artifact(Base):
    __tablename__ = 'artifacts'
    id = Column(Integer, primary_key=True)
    task_id = Column(Integer, ForeignKey('project_tasks.id'), nullable=False)
    name = Column(String, nullable=False)
    content = Column(LargeBinary, nullable=False)
    task = relationship('ProjectTask', back_populates='files')
