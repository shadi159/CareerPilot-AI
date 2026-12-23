from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.models import User
from app.api.dependencies import get_current_user
from app.schemas.profile import ProfileResponse,ProfileRevision,ProfileUpdate
from app.services.profile_service import get_profile,change_profile
from app.services.analysis_service import AnalysisNotFound,AnalysisConflict

router=APIRouter(prefix="/api/v1/analyses",tags=["Resume profiles"])


def _invoke(response,fn,*args,**kwargs):
    response.headers["Cache-Control"]="no-store"
    try:
        return fn(*args,**kwargs)
    except AnalysisNotFound as exc:
        raise HTTPException(404,"Profile not found") from exc
    except AnalysisConflict as exc:
        raise HTTPException(409,str(exc)) from exc


@router.get("/{analysis_id}/profile",response_model=ProfileResponse)
def get(analysis_id:UUID,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return _invoke(response,get_profile,db,user.id,analysis_id)


@router.put("/{analysis_id}/profile",response_model=ProfileResponse)
def update(analysis_id:UUID,body:ProfileUpdate,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return _invoke(response,change_profile,db,user.id,analysis_id,body.revision,action="update",data=body.profile_data)


@router.post("/{analysis_id}/profile/confirm",response_model=ProfileResponse)
def confirm(analysis_id:UUID,body:ProfileRevision,response:Response,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return _invoke(response,change_profile,db,user.id,analysis_id,body.revision,action="confirm")


@router.delete("/{analysis_id}/profile",response_model=ProfileResponse)
def restore(analysis_id:UUID,response:Response,revision:int,user:User=Depends(get_current_user),db:Session=Depends(get_db)):
    return _invoke(response,change_profile,db,user.id,analysis_id,revision,action="restore")
