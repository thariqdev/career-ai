"""Small helpers shared by tests that call services directly."""

from sqlalchemy.orm import Session

from app.core.services import user_service
from app.db.models import User


def default_user(db: Session) -> User:
    """The built-in test user: the account every API test runs as (no login cookie)."""
    return user_service.get_or_create_default_user(db)
