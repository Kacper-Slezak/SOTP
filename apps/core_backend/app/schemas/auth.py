from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field

BCRYPT_MAX_BYTES = 72


def _fits_in_bcrypt(password: str) -> str:
    # bcrypt silently ignores everything after 72 bytes
    if len(password.encode()) > BCRYPT_MAX_BYTES:
        raise ValueError(f"Password must be at most {BCRYPT_MAX_BYTES} bytes")
    return password


NewPassword = Annotated[str, Field(min_length=12), AfterValidator(_fits_in_bcrypt)]


class TokenResponse(BaseModel):
    access_token: str
    token_type: str
    refresh_token: str


class LoginRequest(BaseModel):
    email: str
    password: str


class RegisterRequest(BaseModel):
    name: str
    email: str
    password: NewPassword


class RefreshRequest(BaseModel):
    refresh_token: str
