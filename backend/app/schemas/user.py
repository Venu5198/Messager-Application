"""User profile schemas."""

from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator


class UpdateProfileRequest(BaseModel):
    """Editable profile fields for the authenticated user."""

    display_name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    avatar: Optional[str] = Field(default=None, max_length=128)
    chat_wallpaper: Optional[str] = Field(default=None, max_length=32)
    bio: Optional[str] = Field(default=None, max_length=200)
    specialty: Optional[str] = Field(default=None, max_length=80)
    easy_read_mode: Optional[bool] = None
    neuropathy_mode: Optional[bool] = None
    preferred_language: Optional[Literal["en", "hi", "te", "ta"]] = None

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Display name cannot be empty")
        return cleaned
