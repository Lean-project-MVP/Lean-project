"""Non-destructive, idempotent SQLite v0.2 -> v0.3 migration."""
from sqlalchemy import inspect, text

def migrate(engine):
    with engine.begin() as conn:
        for table, column, definition in (
            ("templates", "blocks", """JSON NOT NULL DEFAULT '["Основной блок"]'"""),
            ("template_tasks", "block_name", "VARCHAR NOT NULL DEFAULT 'Основной блок'"),
            ("project_tasks", "block_name", "VARCHAR NOT NULL DEFAULT 'Основной блок'"),
        ):
            if column not in {c["name"] for c in inspect(conn).get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {definition}"))
