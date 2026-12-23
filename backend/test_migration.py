"""Verify migration leaves existing rows intact and remains idempotent."""
import sqlite3
import tempfile
from pathlib import Path
from sqlalchemy import create_engine
from app.migrations import migrate
with tempfile.TemporaryDirectory() as tmp:
    path=Path(tmp)/"legacy.db"
    with sqlite3.connect(path) as c:
        c.executescript("""
        CREATE TABLE templates(id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE template_tasks(id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE project_tasks(id INTEGER PRIMARY KEY, name TEXT);
        INSERT INTO templates VALUES(1,'Существующий шаблон');
        INSERT INTO template_tasks VALUES(1,'Существующая задача');
        INSERT INTO project_tasks VALUES(1,'Задача проекта');
        """)
    engine=create_engine("sqlite:///"+path.as_posix())
    migrate(engine)
    migrate(engine)
    engine.dispose()
    with sqlite3.connect(path) as c:
        assert c.execute("SELECT name,blocks FROM templates").fetchone()==('Существующий шаблон','["Основной блок"]')
        assert c.execute("SELECT name,block_name FROM template_tasks").fetchone()==('Существующая задача','Основной блок')
        assert c.execute("SELECT name,block_name FROM project_tasks").fetchone()==('Задача проекта','Основной блок')
    print("PASS: v0.2 migration preserves rows and is idempotent")
