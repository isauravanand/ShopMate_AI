from typing import Optional, List, Any
from datetime import datetime
import uuid
from pydantic import BaseModel, EmailStr, Field, ConfigDict, model_validator


class UserBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: EmailStr = Field(..., json_schema_extra={"example": "john.doe@example.com"})
    first_name: Optional[str] = Field(None, json_schema_extra={"example": "John"})
    last_name: Optional[str] = Field(None, json_schema_extra={"example": "Doe"})
    is_active: Optional[bool] = Field(True, json_schema_extra={"example": True})


class UserCreate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: EmailStr = Field(..., json_schema_extra={"example": "john.doe@example.com"})
    password: str = Field(..., min_length=6, json_schema_extra={"example": "SecurePassword&*1234"})
    first_name: Optional[str] = Field(None, json_schema_extra={"example": "John"})
    last_name: Optional[str] = Field(None, json_schema_extra={"example": "Doe"})


class UserUpdate(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    email: Optional[EmailStr] = Field(None, json_schema_extra={"example": "john.doe@example.com"})
    first_name: Optional[str] = Field(None, json_schema_extra={"example": "John"})
    last_name: Optional[str] = Field(None, json_schema_extra={"example": "Doe"})
    is_active: Optional[bool] = Field(None, json_schema_extra={"example": True})

    @model_validator(mode="before")
    @classmethod
    def check_at_least_one_value(cls, values: Any) -> Any:
        if isinstance(values, dict):
            if not any(values.values()):
                raise ValueError("At least one field must be provided for update")
        return values


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    uuid: uuid.UUID
    id: Optional[uuid.UUID] = None
    email: EmailStr
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    is_active: Optional[bool] = True

    @model_validator(mode="before")
    @classmethod
    def normalize_identifiers(cls, data: Any) -> Any:
        if hasattr(data, "uuid"):
            return {
                "uuid": data.uuid,
                "id": data.uuid,
                "email": data.email,
                "first_name": data.first_name,
                "last_name": data.last_name,
                "is_active": data.is_active,
            }
        elif isinstance(data, dict):
            u = data.get("uuid") or data.get("id")
            if u:
                data["uuid"] = u
                data["id"] = u
        return data


class LoginRequest(BaseModel):
    email: EmailStr = Field(..., json_schema_extra={"example": "john.doe@example.com"})
    password: str = Field(..., json_schema_extra={"example": "SecurePassword&*1234"})


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: Optional["UserResponse"] = None


class GoogleAuthRequest(BaseModel):
    credential: str = Field(..., description="Google ID Token credential from Google Identity Services")


class ErrorResponse(BaseModel):
    error: str = Field(..., json_schema_extra={"example": "Not Found"})
    details: Optional[str] = Field(None, json_schema_extra={"example": "The requested resource was not found."})
