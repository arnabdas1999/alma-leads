from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Unauthorized
from app.core.security import hash_password, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository

# Same message for "no such user" and "wrong password" so the endpoint never
# reveals which one happened. Verifying against a dummy hash on the
# no-such-user path keeps the response time roughly the same as the
# wrong-password path.
_INVALID_CREDENTIALS_MESSAGE = "Incorrect email or password."
_DUMMY_HASH = hash_password("not-a-real-password-used-only-for-timing")


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self._users = UserRepository(session)

    async def authenticate(self, *, email: str, password: str) -> User:
        user = await self._users.get_by_email(email)
        if user is None:
            verify_password(password, _DUMMY_HASH)
            raise Unauthorized(_INVALID_CREDENTIALS_MESSAGE)
        if not verify_password(password, user.hashed_password):
            raise Unauthorized(_INVALID_CREDENTIALS_MESSAGE)
        if not user.is_active:
            raise Unauthorized(_INVALID_CREDENTIALS_MESSAGE)
        return user
