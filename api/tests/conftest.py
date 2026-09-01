"""Every test that touches the database runs inside a SAVEPOINT nested in
an outer transaction that is rolled back at the end of the test, per
SQLAlchemy's documented pattern for joining a session into an external
transaction. The app's own session.commit()/rollback() calls only affect
the savepoint, so nothing a test does ever survives it — the real
Supabase dev database (from .env) is used, but always left exactly as it
was found.
"""

import asyncio
import sys
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio

if sys.platform == "win32":
    # asyncpg's SSL transport (Supabase requires TLS) is unreliable on
    # Windows' default ProactorEventLoop — connections fail to tear down
    # cleanly across the per-test event loops pytest-asyncio creates,
    # surfacing as "Event loop is closed" in unrelated later tests.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncConnection,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import get_settings
from app.core.rate_limit import lead_submission_limiter, login_email_limiter, login_ip_limiter
from app.core.security import hash_password
from app.core.storage import get_storage_backend
from app.db.session import get_db
from app.main import app
from app.models.enums import UserRole
from app.models.user import User
from tests.fakes import FakeEmailProvider, InMemoryStorageBackend


@pytest_asyncio.fixture
async def db_engine():
    # Function-scoped (not session-scoped): pytest-asyncio gives each test
    # function its own event loop by default, and an asyncpg connection
    # pool created in one loop breaks when reused from another.
    settings = get_settings()
    engine = create_async_engine(
        settings.database_url, connect_args={"statement_cache_size": 0}
    )
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def db_connection(db_engine) -> AsyncGenerator[AsyncConnection, None]:
    async with db_engine.connect() as connection:
        await connection.begin()
        yield connection
        await connection.rollback()


@pytest_asyncio.fixture
async def db_session(db_connection: AsyncConnection) -> AsyncGenerator[AsyncSession, None]:
    sessionmaker = async_sessionmaker(
        bind=db_connection,
        join_transaction_mode="create_savepoint",
        expire_on_commit=False,
    )
    async with sessionmaker() as session:
        yield session


@pytest.fixture(autouse=True)
def reset_rate_limiters():
    for limiter in (lead_submission_limiter, login_ip_limiter, login_email_limiter):
        limiter._buckets.clear()
    yield


@pytest.fixture
def storage_backend() -> InMemoryStorageBackend:
    return InMemoryStorageBackend()


@pytest.fixture
def email_provider() -> FakeEmailProvider:
    return FakeEmailProvider()


@pytest_asyncio.fixture
async def client(
    db_session: AsyncSession, storage_backend: InMemoryStorageBackend
) -> AsyncGenerator[AsyncClient, None]:
    async def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_storage_backend] = lambda: storage_backend
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.pop(get_db, None)
    app.dependency_overrides.pop(get_storage_backend, None)


async def create_user(
    session: AsyncSession, *, email: str, password: str, role: UserRole = UserRole.ADMIN
) -> User:
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name="Test User",
        role=role,
        is_active=True,
    )
    session.add(user)
    await session.flush()
    return user


@pytest_asyncio.fixture
async def authed_client(client: AsyncClient, db_session: AsyncSession) -> AsyncClient:
    password = "correct-horse-battery-staple"
    await create_user(db_session, email="attorney-test@example.com", password=password)
    response = await client.post(
        "/api/v1/auth/login",
        json={"email": "attorney-test@example.com", "password": password},
    )
    assert response.status_code == 200, response.text
    return client
