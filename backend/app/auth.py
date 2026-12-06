import hashlib
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, status, Request
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.user import User, UserRole, UserStatus
from app.permissions import Permission, user_has_permission

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    to_encode.update({"exp": expire, "type": "access"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token(data: dict) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def issue_tokens(user: User) -> tuple[str, str]:
    """Kullanici icin (access, refresh) token cifti uretir. `ver`, kullanicinin
    token_version degeridir; cikis yapilinca artar ve eski token'lar reddedilir."""
    claims = {"sub": str(user.id), "ver": user.token_version or 0}
    return create_access_token(data=claims), create_refresh_token(data=claims)


def token_version_matches(payload: dict, user: User) -> bool:
    return payload.get("ver", 0) == (user.token_version or 0)


def password_hash_fingerprint(password_hash: str) -> str:
    """Bir sifre hash'inin kisa bir parmak izi - reset token'i iceine gomulur.

    Sifre degistirildiginde bu fingerprint de degisir, boylece eski
    sifirlama linkleri ayrica bir DB kaydi tutmaya gerek kalmadan otomatik
    olarak gecersiz kalir (tek kullanimlik gibi davranir)."""
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def create_password_reset_token(user: User) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=30)
    to_encode = {
        "sub": str(user.id),
        "type": "password_reset",
        "pwh": password_hash_fingerprint(user.password_hash),
        "exp": expire,
    }
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Kimlik doğrulama başarısız",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        if user_id is None or token_type != "access":
            raise credentials_exception
    except JWTError:
        raise credentials_exception

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None or not token_version_matches(payload, user):
        raise credentials_exception
    # Hesap pasife alindiysa/askiya alindiysa token suresini beklemeden erisim kesilir
    if user.status != UserStatus.ACTIVE.value:
        raise credentials_exception
    return user


async def get_current_user_optional(request: Request, db: AsyncSession = Depends(get_db)) -> User | None:
    """Return current user if Authorization header present, otherwise None."""
    auth = request.headers.get("authorization")
    if not auth:
        return None
    token = None
    if auth.startswith("Bearer "):
        token = auth.split(" ", 1)[1]
    else:
        token = auth

    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        if user_id is None or token_type != "access":
            return None
    except JWTError:
        return None

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not token_version_matches(payload, user) or user.status != UserStatus.ACTIVE.value:
        return None
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    return current_user


def require_roles(*roles: UserRole):
    async def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in [r.value for r in roles]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Bu işlem için yetkiniz yok",
            )
        return current_user
    return role_checker


# Convenience dependencies
require_super_admin = require_roles(UserRole.SUPER_ADMIN)
require_admin_or_above = require_roles(UserRole.SUPER_ADMIN, UserRole.ADMIN)
require_manager_or_above = require_roles(UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER)
require_member_or_above = require_roles(UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER, UserRole.USER, UserRole.MEMBER)


def require_admin_or_permission(permission: Permission):
    """Gercek ADMIN/SUPER_ADMIN her zaman gecer; MANAGER sadece ilgili extra_permissions
    anahtarina sahipse gecer. Granular yetki sistemi icin (bkz. app/permissions.py)."""
    async def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role in (UserRole.SUPER_ADMIN.value, UserRole.ADMIN.value):
            return current_user
        if current_user.role == UserRole.MANAGER.value and user_has_permission(current_user, permission):
            return current_user
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Bu işlem için yetkiniz yok")
    return checker


require_manage_schools = require_admin_or_permission(Permission.MANAGE_SCHOOLS)
require_manage_site_content = require_admin_or_permission(Permission.MANAGE_SITE_CONTENT)
require_manage_events = require_admin_or_permission(Permission.MANAGE_EVENTS)
require_manage_products = require_admin_or_permission(Permission.MANAGE_PRODUCTS)
require_manage_grades = require_admin_or_permission(Permission.MANAGE_GRADES)
require_manage_users = require_admin_or_permission(Permission.MANAGE_USERS)
