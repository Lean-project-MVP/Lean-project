"""Serve the built React app and API on one origin; extra team-only gate for staging."""
import hashlib
import hmac
import os
import time
from collections import deque
from pathlib import Path
from urllib.parse import parse_qs

import jwt
from fastapi import Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse

COOKIE = "lean_team_access"
PAGE = """<!doctype html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lean Project — доступ команды</title>
<style>body{font:16px system-ui;background:#f4f6fa;color:#233249;min-height:100vh;display:grid;place-items:center;margin:0}main{box-sizing:border-box;width:min(400px,94vw);padding:32px;background:#fff;border:1px solid #dce1ea;border-radius:12px}h1{font-size:24px;margin-top:0}input,button{box-sizing:border-box;width:100%;padding:12px;margin:10px 0;border-radius:6px;border:1px solid #adb8c8;font:inherit}button{background:#467fbd;color:white;border:0;cursor:pointer}</style>
</head><body><main><h1>Lean Project</h1><p>Введите код доступа команды. Затем войдите в свой аккаунт.</p>
<form action="/team-access" method="post"><label for="key">Код доступа</label><input id="key" name="key" type="password" maxlength="256" required autocomplete="off"><button type="submit">Продолжить</button></form></main></body></html>"""


def configure(app):
    root = Path(__file__).resolve().parent / "web-dist"
    if not (root / "index.html").is_file():
        raise RuntimeError("React build not found")
    key = os.environ["LEAN_TEAM_KEY"]
    signing = hashlib.sha256((os.environ["LEAN_JWT_SECRET"] + "\0" + key).encode()).digest()
    attempts = deque()
    app.router.routes[:] = [r for r in app.router.routes if getattr(r,"path",None) not in ("/","/docs","/redoc","/openapi.json","/docs/oauth2-redirect")]

    def authorised(request):
        try:
            return jwt.decode(request.cookies.get(COOKIE,""), signing, algorithms=["HS256"], audience="lean-staging", options={"require":["exp","aud"]}).get("access") == "team"
        except jwt.PyJWTError:
            return False

    def gate():
        return HTMLResponse(PAGE, headers={"Cache-Control":"no-store", "Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"})

    @app.middleware("http")
    async def guard(request: Request, call_next):
        path = request.url.path
        if path == "/healthz":
            return await call_next(request)
        if path in ("/team-access","/api/auth/login") and request.method == "POST":
            now = time.monotonic()
            while attempts and now-attempts[0] > 60:
                attempts.popleft()
            if len(attempts)>=30:
                return JSONResponse({"detail":"Слишком много попыток. Подождите минуту."},status_code=429,headers={"Retry-After":"60"})
            attempts.append(now)
        if path != "/team-access" and not authorised(request):
            if path.startswith("/api"):
                return JSONResponse({"detail":"Сначала введите код доступа команды"},status_code=401)
            return gate()
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        if path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/healthz")
    def health():
        return {"status":"ok"}

    @app.get("/team-access")
    def access_page():
        return gate()

    @app.post("/team-access")
    async def access(request: Request):
        data = bytearray()
        async for part in request.stream():
            if len(data)+len(part)>4096:
                return HTMLResponse("Слишком большой запрос",status_code=413)
            data.extend(part)
        try:
            submitted = parse_qs(data.decode("utf-8")).get("key",[""])[0]
        except UnicodeError:
            submitted = ""
        if not hmac.compare_digest(submitted.encode(),key.encode()):
            return HTMLResponse(PAGE.replace("Введите код доступа команды.","Неверный код доступа. Попробуйте ещё раз."),status_code=401,headers={"Cache-Control":"no-store","Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"})
        response = RedirectResponse("/",status_code=303)
        response.set_cookie(COOKIE,jwt.encode({"access":"team","aud":"lean-staging","exp":int(time.time())+86400},signing,algorithm="HS256"),max_age=86400,httponly=True,secure=True,samesite="strict")
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/{path:path}")
    def frontend(path: str):
        if path=="api" or path.startswith("api/") or path in ("docs","redoc","openapi.json"):
            return JSONResponse({"detail":"Not found"},status_code=404)
        candidate=(root/path).resolve()
        if candidate.is_relative_to(root) and candidate.is_file():
            return FileResponse(candidate)
        if path.startswith("assets/"):
            return JSONResponse({"detail":"Not found"},status_code=404)
        return FileResponse(root/"index.html",headers={"Cache-Control":"no-store"})

    return app
