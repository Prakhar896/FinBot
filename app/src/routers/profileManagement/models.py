from pydantic import BaseModel, EmailStr
from src.entities import User

class UserBase(BaseModel):
    username: str
    email: str
    fname: str | None = None
    lname: str | None = None

class UserModel(UserBase):
    id: str
    created: str
    emailVerified: bool
    
    @staticmethod
    def from_orm(obj: User) -> 'UserModel':
        return UserModel(
            username=obj.username,
            email=obj.email,
            fname=obj.fname,
            lname=obj.lname,
            id=str(obj.id),
            created=obj.created.isoformat(),
            emailVerified=obj.emailVerified
        )

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    username: str | None = None
    email: EmailStr | None = None
    fname: str | None = None
    lname: str | None = None

class VerifyEmailRequest(BaseModel):
    email: EmailStr
    verificationCode: str
