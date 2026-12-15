from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class LoginDevice(Base):
    """A browser the owner has logged in from before (a "remembered device").

    After a successful login the browser gets a long random token in an HttpOnly cookie;
    only its SHA-256 is stored here. A browser holding one may log in with the right
    password even while a stranger's wrong guesses have locked that email for their address,
    so nobody can lock the owner out of their own usual browser (login_throttle.py).
    """

    __tablename__ = "login_devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    last_used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
