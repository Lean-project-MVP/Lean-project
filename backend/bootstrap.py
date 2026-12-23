"""Interactive bootstrap for a shared staging instance; never seeds demo users."""
from getpass import getpass
from app.database import Base, engine, SessionLocal
from app.migrations import migrate
from app import models
from app.security import password_hash
Base.metadata.create_all(engine)
migrate(engine)
with SessionLocal() as db:
    for role in (models.UserRole.ADMIN, models.UserRole.EXPERT_RCK):
        if db.query(models.User).filter_by(role=role, active=True).first():
            print(f"{role.value}: already exists, skipped")
            continue
        email = input(f"{role.value}: email: ").strip().lower()
        if not email or "@" not in email or db.query(models.User).filter_by(email=email).first():
            raise SystemExit("Invalid or duplicate email")
        password = getpass("Password (at least 12 characters): ")
        if not 12 <= len(password) <= 128 or password != getpass("Repeat password: "):
            raise SystemExit("Passwords do not match or invalid length")
        db.add(models.User(full_name=role.value, email=email, role=role, password_hash=password_hash(password)))
        db.commit()
        print(f"Account {role.value} created.")
