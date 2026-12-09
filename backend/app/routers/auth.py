from typing import Annotated

from fastapi import APIRouter, Depends

from app.models.model import User
from app.models.schemas import (
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserPublic,
)
from app.services.auth import (
    authenticate_user,
    create_access_token,
    register_user,
)
from core.dependencies import get_current_user

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user),
        user=UserPublic(
            id=user.id,
            email=user.email,
            display_name=user.display_name,
        ),
    )


@router.post("/register", response_model=TokenResponse)
def register(body: RegisterRequest) -> TokenResponse:
    user = register_user(body.email, body.password, body.display_name)
    return _token_response(user)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest) -> TokenResponse:
    user = authenticate_user(body.email, body.password)
    return _token_response(user)


@router.get("/me", response_model=UserPublic)
def read_me(user: Annotated[User, Depends(get_current_user)]) -> UserPublic:
    return UserPublic(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
    )
