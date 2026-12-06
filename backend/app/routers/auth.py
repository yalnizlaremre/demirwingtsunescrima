from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.auth import (
    get_password_hash,
    verify_password,
    issue_tokens,
    token_version_matches,
    create_password_reset_token,
    password_hash_fingerprint,
    get_current_user,
)
from app.rate_limit import limiter
from app.models.user import User, UserRole, UserStatus
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    RefreshRequest,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
)
from app.schemas.user import UserResponse
from app.services.mail import send_email
from jose import JWTError, jwt
from app.config import settings
import logging
import time

logger = logging.getLogger(__name__)

MIN_REGISTER_FORM_SECONDS = 2

router = APIRouter()


def _user_to_response(user: User) -> UserResponse:
    return UserResponse(
        id=str(user.id),
        email=user.email,
        first_name=user.first_name,
        last_name=user.last_name,
        phone=user.phone,
        role=user.role,
        status=user.status,
        instructor_title=user.instructor_title,
        can_upload_media=user.can_upload_media,
        avatar_url=user.avatar_url,
        bio=user.bio,
        display_order=user.display_order,
        is_featured_instructor=user.is_featured_instructor,
        instagram_url=user.instagram_url,
        extra_permissions=user.extra_permissions or [],
        created_at=user.created_at,
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("5/minute")
async def login(request: Request, data: LoginRequest, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta veya şifre hatalı",
        )

    if user.status != UserStatus.ACTIVE.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Hesabınız henüz aktif değil. Onay bekleniyor.",
        )

    access_token, refresh_token = issue_tokens(user)

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/register", response_model=UserResponse)
@limiter.limit("5/minute")
async def register(request: Request, data: RegisterRequest, db: AsyncSession = Depends(get_db)):
    if data.website:
        # Honeypot: gercek kullanicilar bu alani gormez, sadece botlar doldurur.
        logger.info("Spam kaydi engellendi (honeypot): %s", data.email)
        raise HTTPException(status_code=400, detail="Kayıt başarısız, lütfen tekrar deneyin")

    if data.form_rendered_at is not None:
        elapsed_seconds = (time.time() * 1000 - data.form_rendered_at) / 1000
        if elapsed_seconds < MIN_REGISTER_FORM_SECONDS:
            logger.info("Spam kaydi engellendi (cok hizli gonderim): %s", data.email)
            raise HTTPException(status_code=400, detail="Kayıt başarısız, lütfen tekrar deneyin")

    existing = await db.execute(select(User).where(User.email == data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bu e-posta adresi zaten kayıtlı",
        )

    user = User(
        email=data.email,
        password_hash=get_password_hash(data.password),
        first_name=data.first_name,
        last_name=data.last_name,
        phone=data.phone,
        role=UserRole.MEMBER.value,
        status=UserStatus.PENDING.value,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)

    return _user_to_response(user)


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = jwt.decode(data.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id = payload.get("sub")
        token_type = payload.get("type")
        if user_id is None or token_type != "refresh":
            raise HTTPException(status_code=401, detail="Geçersiz token")
    except JWTError:
        raise HTTPException(status_code=401, detail="Geçersiz token")

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user or user.status != UserStatus.ACTIVE.value:
        raise HTTPException(status_code=401, detail="Kullanıcı bulunamadı")
    if not token_version_matches(payload, user):
        raise HTTPException(status_code=401, detail="Oturum sonlandırılmış, lütfen tekrar giriş yapın")

    access_token, refresh_token = issue_tokens(user)

    return TokenResponse(access_token=access_token, refresh_token=refresh_token)


@router.post("/logout")
async def logout(data: RefreshRequest, db: AsyncSession = Depends(get_db)):
    """Kullanicinin tum oturumlarini kapatir (eski access/refresh token'lar gecersiz olur).

    Refresh token ile calisir: panel uzun sure acik kalip access token'in suresi
    dolmus olsa bile cikis sunucuda gercekten uygulanir."""
    try:
        payload = jwt.decode(data.refresh_token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        return {"message": "Çıkış yapıldı"}
    if payload.get("type") != "refresh" or not payload.get("sub"):
        return {"message": "Çıkış yapıldı"}
    user = await db.get(User, payload["sub"])
    if user and token_version_matches(payload, user):
        user.token_version = (user.token_version or 0) + 1
        await db.commit()
    return {"message": "Çıkış yapıldı"}


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    return _user_to_response(current_user)


@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    if not verify_password(data.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="Mevcut şifre hatalı")

    current_user.password_hash = get_password_hash(data.new_password)
    # Diger cihazlardaki oturumlar kapanir; bu oturum yeni token'larla devam eder
    current_user.token_version = (current_user.token_version or 0) + 1
    await db.commit()
    access_token, refresh_token = issue_tokens(current_user)
    return {
        "message": "Şifre başarıyla değiştirildi",
        "access_token": access_token,
        "refresh_token": refresh_token,
    }


_FORGOT_PASSWORD_GENERIC_RESPONSE = {
    "message": "Bu e-posta adresi sistemde kayıtlıysa, şifre sıfırlama linki gönderildi."
}


@router.post("/forgot-password")
@limiter.limit("3/minute")
async def forgot_password(request: Request, data: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    """Kullanici var/yok/aktif degil farketmeksizin ayni genel mesaji doner
    (e-posta enumeration'ini onlemek icin)."""
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    if user and user.status == UserStatus.ACTIVE.value:
        token = create_password_reset_token(user)
        reset_link = f"{settings.FRONTEND_URL}/reset-password?token={token}"
        body = (
            f"Merhaba {user.first_name},\n\n"
            "Şifrenizi sıfırlamak için aşağıdaki linke tıklayın (link 30 dakika geçerlidir):\n"
            f"{reset_link}\n\n"
            "Bu talebi siz yapmadıysanız bu e-postayı yok sayabilirsiniz."
        )
        try:
            await send_email(to_emails=[user.email], subject="Şifre Sıfırlama Talebi", body=body)
        except Exception:
            logger.exception("Sifre sifirlama maili gonderilemedi: %s", user.email)
        if not settings.MAIL_ENABLED:
            logger.info("MAIL_ENABLED=false, sifre sifirlama linki (sadece log): %s", reset_link)

    return _FORGOT_PASSWORD_GENERIC_RESPONSE


@router.post("/reset-password")
async def reset_password(data: ResetPasswordRequest, db: AsyncSession = Depends(get_db)):
    try:
        payload = jwt.decode(data.token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=400, detail="Link geçersiz veya süresi dolmuş")

    if payload.get("type") != "password_reset":
        raise HTTPException(status_code=400, detail="Link geçersiz veya süresi dolmuş")

    result = await db.execute(select(User).where(User.id == payload.get("sub")))
    user = result.scalar_one_or_none()
    if not user or payload.get("pwh") != password_hash_fingerprint(user.password_hash):
        raise HTTPException(status_code=400, detail="Link daha önce kullanılmış veya geçersiz")

    user.password_hash = get_password_hash(data.new_password)
    # Sifre sifirlaninca acik kalmis tum oturumlar kapanir
    user.token_version = (user.token_version or 0) + 1
    await db.commit()
    return {"message": "Şifreniz başarıyla değiştirildi"}
