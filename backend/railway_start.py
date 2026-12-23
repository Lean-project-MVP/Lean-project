"""Private staging entrypoint. Fail closed if persistent storage/secrets are absent."""
import os
from pathlib import Path
import uvicorn


def required(name, minimum=1):
    value = os.environ.get(name, "")
    if len(value) < minimum:
        raise RuntimeError(f"Configure {name} (minimum length {minimum}) in Railway Variables")
    return value


def prepare():
    # Automatically supplied by Railway only when a Volume is attached.
    mount = Path(required("RAILWAY_VOLUME_MOUNT_PATH"))
    required("RAILWAY_VOLUME_NAME")
    if not mount.is_absolute() or not mount.is_dir():
        raise RuntimeError("Attach a persistent Railway Volume at /data")
    os.environ["LEAN_DATABASE_URL"] = "sqlite:///" + (mount / "lean_v02.db").as_posix()
    secret = required("LEAN_JWT_SECRET", 32)
    team_key = required("LEAN_TEAM_KEY", 24)
    if team_key == secret or "REPLACE_WITH" in secret or "REPLACE_WITH" in team_key:
        raise RuntimeError("Use independent randomly generated secrets")
    from app.main import app
    from app.database import SessionLocal
    from app import models
    from app.security import password_hash, verify_password
    with SessionLocal() as db:
        if not db.query(models.User).first():
            admin_email = required("LEAN_ADMIN_EMAIL").strip().lower()
            expert_email = required("LEAN_EXPERT_EMAIL").strip().lower()
            admin_password = required("LEAN_ADMIN_PASSWORD", 12)
            expert_password = required("LEAN_EXPERT_PASSWORD", 12)
            if (admin_email == expert_email or "@" not in admin_email or "@" not in expert_email
                or len({admin_password, expert_password, team_key, secret}) != 4
                or "LeanDemo2026!" in (admin_password, expert_password)
                or max(len(admin_password),len(expert_password)) > 128):
                raise RuntimeError("Provide unique emails and strong, distinct passwords")
            db.add_all([
                models.User(full_name="Администратор", email=admin_email, role=models.UserRole.ADMIN, password_hash=password_hash(admin_password)),
                models.User(full_name="Эксперт РЦК", email=expert_email, role=models.UserRole.EXPERT_RCK, password_hash=password_hash(expert_password))
            ])
            db.commit()
            print("Initial staging admin and expert created")
        # Never launch a demo database with a known default password.
        for user in db.query(models.User).filter_by(active=True).all():
            if verify_password("LeanDemo2026!", user.password_hash):
                raise RuntimeError("Refusing to expose a database with a known demo password")
        for role in (models.UserRole.ADMIN, models.UserRole.EXPERT_RCK):
            if not db.query(models.User).filter_by(role=role,active=True).first():
                raise RuntimeError(f"Missing active role: {role.value}")
    print("Persistent staging database ready")
    from railway_web import configure
    return configure(app)


if __name__ == "__main__":
    uvicorn.run(prepare(), host="0.0.0.0", port=int(os.environ.get("PORT","8000")), workers=1)
