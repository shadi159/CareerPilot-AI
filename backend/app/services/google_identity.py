"""Google ID tokens are verified server-side; no auto-linking by e-mail."""
from datetime import datetime,timedelta,timezone
import hashlib
import secrets
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from sqlalchemy import delete,select
from sqlalchemy.exc import IntegrityError
from app.core.security import hash_password
from app.models import User, GoogleChallenge
from app.schemas.user import UserBase

class GoogleIdentityError(Exception):
    pass

class GoogleCollision(Exception):
    pass

def digest_nonce(nonce:str)->str:
    return hashlib.sha256(nonce.encode()).hexdigest()

def issue_challenge(db)->str:
    now=datetime.now(timezone.utc)
    db.execute(delete(GoogleChallenge).where(GoogleChallenge.expires_at<=now))
    nonce=secrets.token_urlsafe(32)
    db.add(GoogleChallenge(digest=digest_nonce(nonce),expires_at=now+timedelta(minutes=5)))
    db.commit()
    return nonce

def consume_challenge(db,nonce:str)->bool:
    stmt=delete(GoogleChallenge).where(GoogleChallenge.digest==digest_nonce(nonce),
        GoogleChallenge.expires_at>datetime.now(timezone.utc)).returning(GoogleChallenge.digest)
    used=db.execute(stmt).scalar_one_or_none()
    db.commit()
    return used is not None

class _TimedRequest(Request):
    def __call__(self,*args,**kwargs):
        kwargs["timeout"]=10
        return super().__call__(*args,**kwargs)

def verify_google(credential:str,client_id:str,nonce:str):
    # Official library verifies signature, audience, issuer and lifetime.
    claims=id_token.verify_oauth2_token(credential,_TimedRequest(),client_id)
    if (not isinstance(claims.get("nonce"),str) or
        not secrets.compare_digest(claims["nonce"].encode(),nonce.encode()) or
        claims.get("email_verified") is not True or
        not isinstance(claims.get("sub"),str) or not 1<=len(claims["sub"])<=255):
        raise GoogleIdentityError("Unverified identity")
    return claims

def federated_user(db,claims:dict)->User:
    subject=claims["sub"]
    existing=db.scalar(select(User).where(User.google_subject==subject))
    if existing:
        if not existing.is_active:
            raise GoogleIdentityError("Inactive identity")
        return existing
    email=claims.get("email")
    if not isinstance(email,str):
        raise GoogleIdentityError("Missing verified email")
    full_name=claims.get("name")
    if not isinstance(full_name,str) or len(full_name.strip())<2:
        full_name="Google user"
    data=UserBase(email=email,full_name=full_name.strip()[:150])
    if db.scalar(select(User).where(User.email==data.email)) is not None:
        raise GoogleCollision("Existing account must use its original sign-in method")
    user=User(email=data.email,full_name=data.full_name,google_subject=subject,
              password_hash=hash_password(secrets.token_urlsafe(48)))
    try:
        db.add(user)
        db.commit()
        db.refresh(user)
        return user
    except IntegrityError as exc:
        db.rollback()
        raise GoogleCollision("Existing account or concurrent registration") from exc
