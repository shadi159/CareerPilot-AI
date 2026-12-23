import secrets
from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from google.auth.exceptions import GoogleAuthError, TransportError
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import enforce
from app.core.security import create_access_token
from app.schemas import TokenResponse
from app.services.google_identity import (issue_challenge,consume_challenge,verify_google,
    federated_user,GoogleIdentityError,GoogleCollision)

router=APIRouter(prefix="/api/v1/auth/google",tags=["Google sign-in"])

def require_origin(request:Request):
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(404,"Google sign-in is not configured")
    if request.headers.get("origin")!=settings.GOOGLE_ALLOWED_ORIGIN:
        raise HTTPException(403,"Invalid request origin")

@router.get("/config")
def config():
    return {"client_id":settings.GOOGLE_CLIENT_ID}

@router.post("/challenge")
def challenge(request:Request,response:Response,db:Session=Depends(get_db)):
    require_origin(request)
    enforce(db,request,"google-challenge",limit=20)
    nonce=issue_challenge(db)
    response.set_cookie("cp_google_nonce",nonce,max_age=300,httponly=True,
        secure=settings.GOOGLE_COOKIE_SECURE,samesite="strict",path="/api/v1/auth/google")
    return {"nonce":nonce}

class GoogleCredential(BaseModel):
    credential:str=Field(min_length=10,max_length=12000)
    nonce:str=Field(min_length=32,max_length=128)

@router.post("",response_model=TokenResponse)
def google_login(body:GoogleCredential,request:Request,response:Response,
                 db:Session=Depends(get_db),cp_google_nonce:str|None=Cookie(default=None)):
    require_origin(request)
    enforce(db,request,"google-login",limit=20)
    if (cp_google_nonce is None or len(cp_google_nonce)>128 or
        not secrets.compare_digest(cp_google_nonce.encode(),body.nonce.encode())):
        raise HTTPException(403,"Invalid sign-in challenge")
    try:
        claims=verify_google(body.credential,settings.GOOGLE_CLIENT_ID,body.nonce)
        if not consume_challenge(db,body.nonce):
            raise HTTPException(403,"Expired or used sign-in challenge")
        user=federated_user(db,claims)
    except TransportError as exc:
        raise HTTPException(503,"Google verification temporarily unavailable") from exc
    except (GoogleAuthError,GoogleIdentityError,ValueError,ValidationError) as exc:
        raise HTTPException(401,"Invalid Google credential") from exc
    except GoogleCollision as exc:
        raise HTTPException(409,"Account already exists; use its original sign-in method") from exc
    response.delete_cookie("cp_google_nonce",path="/api/v1/auth/google",
                           secure=settings.GOOGLE_COOKIE_SECURE,httponly=True,samesite="strict")
    return TokenResponse(access_token=create_access_token(user.id))
