from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base

class AuthAttempt(Base):
    __tablename__="auth_attempts"
    __table_args__=(CheckConstraint("attempts >= 1",name="ck_auth_attempts_positive"),)
    key: Mapped[str]=mapped_column(String(64),primary_key=True)
    attempts: Mapped[int]=mapped_column(Integer)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True)

class GoogleChallenge(Base):
    __tablename__="google_challenges"
    digest: Mapped[str]=mapped_column(String(64),primary_key=True)
    expires_at: Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True)
