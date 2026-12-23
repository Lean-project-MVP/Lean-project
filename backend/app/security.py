import hashlib, hmac, secrets, os
from pathlib import Path
from datetime import datetime, timedelta, timezone
import jwt


def password_hash(password):
    salt = secrets.token_hex(16)
    return salt + ':' + hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600000).hex()


def verify_password(password, encoded):
    if not encoded:
        return False
    salt, expected = encoded.split(':', 1)
    return hmac.compare_digest(expected, hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), 600000).hex())


def secret():
    if os.getenv('LEAN_JWT_SECRET'):
        return os.environ['LEAN_JWT_SECRET']
    path = Path(__file__).resolve().parents[1] / '.jwt-secret'
    try:
        with path.open('x') as out:
            out.write(secrets.token_hex(48))
    except FileExistsError:
        pass
    return path.read_text().strip()


def issue_token(user_id):
    return jwt.encode({'sub':str(user_id),'exp':datetime.now(timezone.utc)+timedelta(hours=8)},secret(),algorithm='HS256')


def token_user(token):
    return int(jwt.decode(token,secret(),algorithms=['HS256'],options={'require':['exp','sub']})['sub'])
