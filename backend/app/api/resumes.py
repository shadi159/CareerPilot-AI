
from uuid import UUID
from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas import ResumeResponse, ResumeListResponse
from app.services.file_validation_service import (
    MAX_FILE_SIZE,
    FileTooLargeError,
    FileValidationError,
    UnsupportedFileTypeError,
    validate_resume_file,
)
from app.services.resume_service import (
    ResumeLimitExceededError,
    ResumeOwnerNotFoundError,
    create_resume,
    get_user_resumes,
    get_resume_by_id,
    get_resume_for_download,
    delete_resume,
)
from urllib.parse import quote
from fastapi.responses import Response

router = APIRouter(
    prefix="/api/v1/resumes",
    tags=["Resumes"],
)


@router.post(
    "",
    response_model=ResumeResponse,
    status_code=status.HTTP_201_CREATED,
)
def upload_resume(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload and store a validated PDF or DOCX resume."""

    try:
        file_content = file.file.read(MAX_FILE_SIZE + 1)

        metadata = validate_resume_file(
            filename=file.filename,
            content_type=file.content_type,
            file_content=file_content,
        )

        resume = create_resume(
            db=db,
            user_id=current_user.id,
            metadata=metadata,
            file_content=file_content,
        )

        return resume

    except FileTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=str(exc),
        ) from exc

    except UnsupportedFileTypeError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=str(exc),
        ) from exc

    except FileValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    except ResumeLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Maximum number of resumes reached",
        ) from exc

    except ResumeOwnerNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    finally:
        file.file.close()


@router.get(
    "",
    response_model=ResumeListResponse,
    status_code=status.HTTP_200_OK,
)
def list_resumes(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return all resumes owned by the authenticated user."""

    resumes = get_user_resumes(
        db=db,
        user_id=current_user.id,
    )

    return ResumeListResponse(
        items=[
            ResumeResponse.model_validate(resume)
            for resume in resumes
        ],
        total=len(resumes),
    )



@router.get(
    "/{resume_id}",
    response_model=ResumeResponse,
    status_code=status.HTTP_200_OK,
)
def get_resume_details(
    resume_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return metadata for a resume owned by the user."""

    resume = get_resume_by_id(
        db=db,
        resume_id=resume_id,
        user_id=current_user.id,
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    return resume



@router.get(
    "/{resume_id}/download",
    response_class=Response,
    status_code=status.HTTP_200_OK,
    responses={
        200: {
            "description": "Resume file downloaded successfully",
            "content": {
                "application/pdf": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                },
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document": {
                    "schema": {
                        "type": "string",
                        "format": "binary",
                    }
                },
            },
        },
        404: {
            "description": "Resume not found",
        },
    },
)
def download_resume(
    resume_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Download an original resume owned by the user."""

    resume = get_resume_for_download(
        db=db,
        resume_id=resume_id,
        user_id=current_user.id,
    )

    if resume is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    encoded_filename = quote(
        resume.original_filename,
        safe="",
    )

    fallback_filename = f"resume.{resume.file_extension}"

    headers = {
        "Content-Disposition": (
            f'attachment; filename="{fallback_filename}"; '
            f"filename*=UTF-8''{encoded_filename}"
        ),
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
    }

    return Response(
        content=resume.file_content,
        media_type=resume.mime_type,
        headers=headers,
    )



@router.delete(
    "/{resume_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses={
        204: {
            "description": "Resume deleted successfully",
        },
        404: {
            "description": "Resume not found",
        },
    },
)
def delete_resume_endpoint(
    resume_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a resume owned by the authenticated user."""

    deleted = delete_resume(
        db=db,
        resume_id=resume_id,
        user_id=current_user.id,
    )

    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Resume not found",
        )

    return Response(
        status_code=status.HTTP_204_NO_CONTENT,
    )
