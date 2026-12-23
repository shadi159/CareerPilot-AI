

from fastapi import (
    APIRouter,
    Request,
    Depends,
    HTTPException,
    status
)
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token
from app.core.rate_limit import enforce

from app.schemas import (
    UserCreate,
    UserLogin,
    UserResponse,
    TokenResponse
)

from app.services.user_service import (
    create_user,
    authenticate_user,
    EmailAlreadyExistsError
)

from app.api.dependencies import get_current_user
from app.models import User


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"]
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register(
    user_data: UserCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    enforce(db, request, "register", limit=10)
    try:
        return create_user(db, user_data)

    except EmailAlreadyExistsError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered"
        )



@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK
)
def login(
    user_data: UserLogin,
    request: Request,
    db: Session = Depends(get_db)
):
    enforce(db, request, "login", limit=40, email=user_data.email)
    user = authenticate_user(
        db,
        user_data.email,
        user_data.password
    )

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token(user.id)

    return TokenResponse(
        access_token=access_token
    )



@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK
)
def get_me(
    current_user: User = Depends(get_current_user)
):
    """Return the authenticated user's profile."""

    return current_user
