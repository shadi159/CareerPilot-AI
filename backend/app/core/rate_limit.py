"""Shared fixed-window counters; never stores email addresses or IPs in plaintext."""
from datetime import datetime,timedelta,timezone
import hashlib
import hmac
from fastapi import HTTPException, Request
from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert
from app.core.config import settings
from app.models.auth_security import AuthAttempt

WINDOW=timedelta(minutes=5)

def enforce(db,request:Request,action:str,*,limit:int,email:str|None=None):
    now=datetime.now(timezone.utc)
    db.execute(delete(AuthAttempt).where(AuthAttempt.expires_at<=now))
    identity=request.client.host if request.client else "unknown"
    keys=[(f"{action}:ip:{identity}",limit)]
    if email:
        keys.append((f"{action}:email:{email.lower()}",min(limit,20)))
    allowed=True
    for key,cap in keys:
        digest=hmac.new(settings.JWT_SECRET_KEY.get_secret_value().encode(),key.encode(),hashlib.sha256).hexdigest()
        stmt=insert(AuthAttempt).values(key=digest,attempts=1,expires_at=now+WINDOW)
        stmt=stmt.on_conflict_do_update(index_elements=[AuthAttempt.key],
          set_={"attempts":AuthAttempt.attempts+1},where=AuthAttempt.attempts<cap).returning(AuthAttempt.key)
        if db.execute(stmt).scalar_one_or_none() is None:
            allowed=False
    db.commit()
    if not allowed:
        raise HTTPException(429,"Too many attempts. Try again later.",headers={"Retry-After":"300"})
