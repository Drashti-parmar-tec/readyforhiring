from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import CareerResult, User
from app.schemas import CareerDiscoverResponse
from app.security import create_access_token


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    testing_session_local = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )

    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = testing_session_local()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


@pytest.fixture
def db_session(client: TestClient) -> Generator[Session, None, None]:
    override = app.dependency_overrides[get_db]
    db_generator = override()
    db = next(db_generator)

    try:
        yield db
    finally:
        db.close()
        db_generator.close()


def create_authenticated_user(
    db_session: Session,
    user_id: UUID | None = None,
) -> tuple[UUID, str]:
    user_id = user_id or uuid4()

    user = User(
        id=user_id,
        full_name="Test User",
        email=f"{user_id}@example.com",
        password_hash="test-password-hash",
        language="en",
    )

    db_session.add(user)
    db_session.commit()

    return user_id, create_access_token(user_id)


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def career_request(user_id: UUID) -> dict:
    return {
        "user_id": str(user_id),
        "interests": ["Technology", "Problem solving"],
        "skills": ["Python", "SQL"],
    }


def fake_career_result() -> CareerDiscoverResponse:
    return CareerDiscoverResponse(
        recommendations=[
            {
                "career_id": "software-developer",
                "match_score": 85,
                "reason": "Matches the user's technical interests.",
                "matching_skills": ["Python"],
                "skill_gaps": ["Docker"],
                "next_steps": ["Build a backend project"],
            }
        ]
    )


def test_career_discovery_requires_authentication(client: TestClient):
    response = client.post(
        "/api/career/discover",
        json=career_request(uuid4()),
    )

    assert response.status_code == 401


def test_career_discovery_uses_authenticated_user(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        lambda **kwargs: fake_career_result(),
    )

    response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=career_request(uuid4()),
    )

    assert response.status_code == 200

    saved_results = db_session.scalars(
        select(CareerResult).where(CareerResult.user_id == user_id)
    ).all()

    assert len(saved_results) == 1
    assert saved_results[0].result_json is not None


def test_career_discovery_does_not_save_data_for_spoofed_user(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    authenticated_user_id, token = create_authenticated_user(db_session)
    another_user_id, _ = create_authenticated_user(db_session)

    from app.routers import career as career_router

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        lambda **kwargs: fake_career_result(),
    )

    response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=career_request(another_user_id),
    )

    assert response.status_code == 200

    saved_results = db_session.scalars(select(CareerResult)).all()

    assert len(saved_results) == 1
    assert saved_results[0].user_id == authenticated_user_id
    assert saved_results[0].user_id != another_user_id
