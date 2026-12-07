"""Autenticação: familiares (JWT do Supabase) e celulares (token de dispositivo)."""
import hashlib
import secrets
import uuid

import jwt
from fastapi import Depends, Header
from sqlmodel import Session, select

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.db import get_session
from app.core.errors import DomainError
from app.models import Device, Elder, ElderMember


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_device_token() -> str:
    return secrets.token_urlsafe(32)


def _unauthorized(message: str = "Faça login para continuar.") -> DomainError:
    return DomainError("unauthorized", message, 401)


def _decode_supabase(token: str) -> uuid.UUID:
    settings = get_settings()
    try:
        if settings.supabase_jwks_url:
            key = jwt.PyJWKClient(settings.supabase_jwks_url).get_signing_key_from_jwt(token).key
            claims = jwt.decode(token, key, algorithms=["ES256", "RS256"], audience="authenticated")
        else:
            claims = jwt.decode(token, settings.supabase_jwt_secret, algorithms=["HS256"], audience="authenticated")
        return uuid.UUID(claims["sub"])
    except Exception as exc:  # noqa: BLE001 - qualquer falha de validação = não autenticado
        raise _unauthorized("Sessão inválida ou expirada.") from exc


def current_user_id(authorization: str | None = Header(default=None)) -> uuid.UUID:
    if not authorization or not authorization.startswith("Bearer "):
        raise _unauthorized()
    token = authorization[7:].strip()
    settings = get_settings()
    if settings.auth_mode == "dev":
        # SOMENTE desenvolvimento: "Bearer dev:<uuid>"
        if token.startswith("dev:"):
            try:
                return uuid.UUID(token[4:])
            except ValueError as exc:
                raise _unauthorized() from exc
        raise _unauthorized()
    return _decode_supabase(token)


def current_device(authorization: str | None = Header(default=None), session: Session = Depends(get_session)) -> Device:
    if not authorization or not authorization.startswith("Device "):
        raise _unauthorized("Celular não conectado.")
    token = authorization[7:].strip()
    device = session.exec(select(Device).where(Device.token_hash == hash_token(token))).first()
    if device is None:
        raise _unauthorized("Celular não conectado.")
    if device.revoked_at is not None:
        raise DomainError("device_revoked", "Este celular foi desconectado. Conecte de novo com um código.", 401)
    device.last_seen_at = utcnow()  # qualquer contato do celular conta como sinal de vida
    session.add(device)
    session.commit()
    return device


def member_of(session: Session, elder_id: uuid.UUID, user_id: uuid.UUID, admin: bool = False) -> tuple[Elder, ElderMember]:
    member = session.get(ElderMember, (elder_id, user_id))
    elder = session.get(Elder, elder_id)
    if member is None or elder is None:
        raise DomainError("not_found", "Pessoa não encontrada.", 404)
    if admin and member.role != "admin":
        raise DomainError("forbidden", "Só quem criou pode fazer isso.", 403)
    return elder, member
