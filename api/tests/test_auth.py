from tests.conftest import create_user


async def test_unauthenticated_request_returns_401(client):
    response = await client.get("/api/v1/leads")
    assert response.status_code == 401


async def test_wrong_password_and_unknown_user_return_identical_message(client, db_session):
    password = "correct-horse-battery-staple"
    await create_user(db_session, email="attorney-test@example.com", password=password)

    wrong_password = await client.post(
        "/api/v1/auth/login",
        json={"email": "attorney-test@example.com", "password": "not-the-password"},
    )
    unknown_user = await client.post(
        "/api/v1/auth/login",
        json={"email": "nobody-test@example.com", "password": "not-the-password"},
    )

    assert wrong_password.status_code == 401
    assert unknown_user.status_code == 401
    assert wrong_password.json()["detail"] == unknown_user.json()["detail"]
