"""Login da gerência: token assinado (HMAC-SHA256) com validade, sem dependências extras."""
import base64
import hashlib
import hmac
import json
import time
from collections import defaultdict, deque

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel

from app.config import get_settings

router = APIRouter(prefix="/auth", tags=["auth"])
_falhas: dict[str, deque] = defaultdict(deque)
MAX_FALHAS, JANELA_S = 5, 60


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _sign(body: str) -> str:
    key = get_settings().auth_secret.encode()
    return _b64(hmac.new(key, body.encode(), hashlib.sha256).digest())


def create_token(user: str) -> tuple[str, int]:
    exp = int(time.time()) + get_settings().auth_token_hours * 3600
    body = _b64(json.dumps({"sub": user, "exp": exp}).encode())
    return f"{body}.{_sign(body)}", exp


def verify_token(token: str) -> str | None:
    if not get_settings().auth_secret:
        return None  # sem segredo configurado nenhum token vale
    try:
        body, sig = token.split(".")
        if not hmac.compare_digest(sig, _sign(body)):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return data["sub"] if data["exp"] > time.time() else None
    except Exception:
        return None


def require_manager(authorization: str | None = Header(default=None)) -> str:
    """Dependência do FastAPI: exige 'Authorization: Bearer <token>' válido."""
    if authorization and authorization.startswith("Bearer "):
        user = verify_token(authorization[7:])
        if user:
            return user
    raise HTTPException(401, "Não autenticado")


class LoginRequest(BaseModel):
    usuario: str
    senha: str


@router.post("/login")
def login(req: LoginRequest, request: Request):
    s = get_settings()
    if not (s.dashboard_user and s.dashboard_password and s.auth_secret):
        raise HTTPException(503, "Login do painel não configurado")
    ip = request.client.host if request.client else "?"
    falhas, agora = _falhas[ip], time.time()
    while falhas and agora - falhas[0] > JANELA_S:
        falhas.popleft()
    if len(falhas) >= MAX_FALHAS:
        raise HTTPException(429, "Muitas tentativas")
    ok = (hmac.compare_digest(req.usuario.encode(), s.dashboard_user.encode())
          & hmac.compare_digest(req.senha.encode(), s.dashboard_password.encode()))
    if not ok:
        falhas.append(agora)
        raise HTTPException(401, "Usuário ou senha incorretos")
    token, exp = create_token(req.usuario)
    return {"token": token, "expira_em": exp}
