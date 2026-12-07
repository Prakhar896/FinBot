from pydantic import BaseModel

class JWTPayload(BaseModel):
    sub: str
    version: int
    exp: int | None = None

class AuthToken(BaseModel):
    token: str

class LoginRequest(BaseModel):
    usernameOrEmail: str
    password: str
