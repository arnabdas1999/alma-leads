"""Creates the one ADMIN and one ATTORNEY user from env-configured seed
credentials. Idempotent — safe to re-run; existing users are left untouched.

Usage (from api/, with the venv activated):
    python scripts/seed.py
"""

import asyncio

from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import dispose_engine, get_sessionmaker
from app.models.enums import UserRole
from app.repositories.user_repository import UserRepository


async def _seed_user(repo: UserRepository, *, email: str, password: str, role: UserRole) -> None:
    existing = await repo.get_by_email(email)
    if existing is not None:
        print(f"skip  {role.value:<10} {email} (already exists)")
        return
    await repo.create(
        email=email,
        hashed_password=hash_password(password),
        full_name=f"Seed {role.value.title()}",
        role=role,
    )
    print(f"create {role.value:<10} {email}")


async def main() -> None:
    settings = get_settings()
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as session:
        repo = UserRepository(session)
        await _seed_user(
            repo,
            email=settings.seed_admin_email,
            password=settings.seed_admin_password,
            role=UserRole.ADMIN,
        )
        await _seed_user(
            repo,
            email=settings.seed_attorney_email,
            password=settings.seed_attorney_password,
            role=UserRole.ATTORNEY,
        )
        await session.commit()
    await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
