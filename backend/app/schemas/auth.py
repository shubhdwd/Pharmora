
from pydantic import BaseModel, EmailStr, Field
from app.models.enums import Role

class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=2, max_length=255)
    role: Role = Role.PHARMACY_OWNER

class UserOut(BaseModel):
    id: str
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    model_config = {"from_attributes": True}

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserOut


class OtpSendRequest(BaseModel):
    email: str | None = None
    phone: str | None = None


class OtpVerifyRequest(BaseModel):
    email: str | None = None
    phone: str | None = None
    otp: str = Field(min_length=4, max_length=10)
    portal: str = "pharmacy"  # "pharmacy" | "patient"


class OtpVerifyResponse(BaseModel):
    ok: bool
    access_token: str | None = None
    token_type: str = "bearer"
    expires_in: int | None = None
    pharmacy_id: str | None = None
    onboarded: bool = False
    user: UserOut | None = None


class PharmacySignupRequest(BaseModel):
    shop_name: str = Field(min_length=2, max_length=255)
    owner_name: str = Field(min_length=2, max_length=255)
    address: str = Field(min_length=3, max_length=500)
    pincode: str = Field(min_length=4, max_length=20)
    area: str | None = None
    city: str | None = None
    state: str | None = None
    license_no: str | None = None
    email: EmailStr
    phone: str | None = None
    password: str = Field(min_length=8)
    opens_at: str = "08:30"
    closes_at: str = "22:30"
    billing_software: str = "Marg-style ERP"


class PharmacySignupResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    pharmacy_id: str
    user: UserOut
