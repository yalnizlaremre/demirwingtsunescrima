from pydantic import BaseModel, field_validator

from app.schemas.validators import validate_media_url, validate_web_url
from datetime import datetime


class SchoolCreate(BaseModel):
    name: str
    address: str | None = None
    description: str | None = None
    phone: str | None = None
    email: str | None = None
    cover_image_url: str | None = None
    long_description: str | None = None
    youtube_url: str | None = None

    @field_validator("cover_image_url")
    @classmethod
    def _check_cover(cls, v):
        return validate_media_url(v)

    @field_validator("youtube_url")
    @classmethod
    def _check_youtube(cls, v):
        return validate_web_url(v)


class SchoolUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    description: str | None = None
    phone: str | None = None
    email: str | None = None
    is_active: bool | None = None
    cover_image_url: str | None = None
    long_description: str | None = None
    youtube_url: str | None = None

    @field_validator("cover_image_url")
    @classmethod
    def _check_cover(cls, v):
        return validate_media_url(v)

    @field_validator("youtube_url")
    @classmethod
    def _check_youtube(cls, v):
        return validate_web_url(v)


class SchoolMediaItem(BaseModel):
    id: str
    file_url: str
    title: str | None = None
    file_size: int
    thumb_url: str | None = None
    large_url: str | None = None

    model_config = {"from_attributes": True}


class SchoolResponse(BaseModel):
    id: str
    name: str
    address: str | None
    description: str | None
    phone: str | None
    email: str | None
    is_active: bool
    created_at: datetime
    cover_image_url: str | None = None
    long_description: str | None = None
    youtube_url: str | None = None
    media: list[SchoolMediaItem] = []

    model_config = {"from_attributes": True}


class PublicSchoolResponse(BaseModel):
    """Tanitim sitesine acik okul bilgisi: e-posta, aktiflik ve olusturma tarihi gibi
    ic alanlar disarida tutulur."""
    id: str
    name: str
    address: str | None
    description: str | None
    phone: str | None
    cover_image_url: str | None = None
    long_description: str | None = None
    youtube_url: str | None = None
    media: list[SchoolMediaItem] = []


class SchoolListResponse(BaseModel):
    items: list[SchoolResponse]
    total: int


class InstructorInfo(BaseModel):
    id: str
    first_name: str
    last_name: str
    email: str
    instructor_title: str | None = None

    model_config = {"from_attributes": True}


class LessonInfo(BaseModel):
    id: str
    branch: str
    lesson_type: str
    lesson_date: datetime
    duration_hours: float
    notes: str | None = None

    model_config = {"from_attributes": True}


class SchoolDetailResponse(BaseModel):
    id: str
    name: str
    address: str | None
    description: str | None
    phone: str | None
    email: str | None
    is_active: bool
    created_at: datetime
    instructors: list[InstructorInfo] = []
    lessons: list[LessonInfo] = []
    media: list[dict] = []

    model_config = {"from_attributes": True}


class AssignManagerRequest(BaseModel):
    user_id: str
