from collections.abc import Generator
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.main import app
from app.models import CareerResult, CareerRoadmap, User
from app.schemas import CareerDiscoverResponse, CareerRoadmapResponse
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


def fake_roadmap() -> CareerRoadmapResponse:
    return CareerRoadmapResponse(
        career_title="Data Analyst",
        country="India",
        overview="Learn data analysis skills and build practical projects.",
        estimated_duration="6 months",
        important_notes=[],
        roadmap=[
            {
                "id": "learn-python",
                "title": "Learn Python",
                "description": "Understand Python basics and data handling.",
                "category": "skill",
                "level": "beginner",
                "children": [],
            }
        ],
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


def test_identical_career_request_uses_cache(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    calls = []

    def fake_discover_careers(**kwargs):
        calls.append(kwargs)
        return fake_career_result()

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        fake_discover_careers,
    )

    request_data = career_request(user_id)

    first_response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=request_data,
    )

    second_response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=request_data,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert first_response.json() == second_response.json()

    assert len(calls) == 1

    saved_results = db_session.scalars(
        select(CareerResult).where(CareerResult.user_id == user_id)
    ).all()

    assert len(saved_results) == 1


def test_changed_career_inputs_generate_fresh_results(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    calls = []

    def fake_discover_careers(**kwargs):
        calls.append(kwargs)
        return fake_career_result()

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        fake_discover_careers,
    )

    first_request = career_request(user_id)
    second_request = career_request(user_id)
    second_request["interests"] = ["Design", "Creativity"]

    first_response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=first_request,
    )

    second_response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=second_request,
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200

    assert len(calls) == 2

    saved_results = db_session.scalars(
        select(CareerResult).where(CareerResult.user_id == user_id)
    ).all()

    assert len(saved_results) == 2


def test_invalid_cached_result_generates_fresh_result(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)

    request_data = career_request(user_id)

    invalid_cached_result = CareerResult(
        user_id=user_id,
        input_json={
            "interests": request_data["interests"],
            "skills": request_data["skills"],
            "education_profile": None,
        },
        result_json={},
    )

    db_session.add(invalid_cached_result)
    db_session.commit()

    from app.routers import career as career_router

    calls = []

    def fake_discover_careers(**kwargs):
        calls.append(kwargs)
        return fake_career_result()

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        fake_discover_careers,
    )

    response = client.post(
        "/api/career/discover",
        headers=auth_headers(token),
        json=request_data,
    )

    assert response.status_code == 200
    assert len(response.json()["recommendations"]) == 1
    assert len(calls) == 1

    saved_results = db_session.scalars(
        select(CareerResult).where(CareerResult.user_id == user_id)
    ).all()

    assert len(saved_results) == 2


def test_career_cache_is_isolated_between_users(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    first_user_id, _ = create_authenticated_user(db_session)
    second_user_id, second_token = create_authenticated_user(db_session)

    request_data = career_request(first_user_id)

    first_user_cached_result = CareerResult(
        user_id=first_user_id,
        input_json={
            "interests": request_data["interests"],
            "skills": request_data["skills"],
            "education_profile": None,
        },
        result_json=fake_career_result().model_dump(),
    )

    db_session.add(first_user_cached_result)
    db_session.commit()

    from app.routers import career as career_router

    calls = []

    def fake_discover_careers(**kwargs):
        calls.append(kwargs)
        return fake_career_result()

    monkeypatch.setattr(
        career_router,
        "discover_careers",
        fake_discover_careers,
    )

    response = client.post(
        "/api/career/discover",
        headers=auth_headers(second_token),
        json=career_request(second_user_id),
    )

    assert response.status_code == 200
    assert len(calls) == 1

    second_user_results = db_session.scalars(
        select(CareerResult).where(CareerResult.user_id == second_user_id)
    ).all()

    assert len(second_user_results) == 1
    assert second_user_results[0].user_id != first_user_id


def test_identical_roadmap_request_uses_cache(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    _, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    calls = []

    def fake_generate_roadmap(**kwargs):
        calls.append(kwargs)
        return fake_roadmap()

    monkeypatch.setattr(
        career_router,
        "generate_career_roadmap",
        fake_generate_roadmap,
    )

    request_data = {
        "career_query": "  data   analyst  ",
        "country": "  INDIA  ",
    }

    first = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(token),
        json=request_data,
    )

    second = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(token),
        json=request_data,
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
    assert len(calls) == 1

    saved = db_session.scalars(select(CareerRoadmap)).all()
    assert len(saved) == 1


def test_roadmap_cache_ignores_case_and_outer_whitespace(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    _, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    calls = []

    def fake_generate_roadmap(**kwargs):
        calls.append(kwargs)
        return fake_roadmap()

    monkeypatch.setattr(
        career_router,
        "generate_career_roadmap",
        fake_generate_roadmap,
    )

    first = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(token),
        json={
            "career_query": "Data Analyst",
            "country": "India",
        },
    )

    second = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(token),
        json={
            "career_query": "  data analyst  ",
            "country": "  INDIA  ",
        },
    )

    assert first.status_code == 200
    assert second.status_code == 200
    assert len(calls) == 1

    saved = db_session.scalars(select(CareerRoadmap)).all()
    assert len(saved) == 1


def test_different_roadmap_inputs_generate_fresh_results(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    _, token = create_authenticated_user(db_session)

    from app.routers import career as career_router

    calls = []

    def fake_generate_roadmap(**kwargs):
        calls.append(kwargs)
        return fake_roadmap()

    monkeypatch.setattr(
        career_router,
        "generate_career_roadmap",
        fake_generate_roadmap,
    )

    requests = [
        {"career_query": "Data Analyst", "country": "India"},
        {"career_query": "Software Developer", "country": "India"},
        {"career_query": "Data Analyst", "country": "Canada"},
    ]

    for request_data in requests:
        response = client.post(
            "/api/career/roadmap/generate",
            headers=auth_headers(token),
            json=request_data,
        )
        assert response.status_code == 200

    assert len(calls) == 3

    saved = db_session.scalars(select(CareerRoadmap)).all()
    assert len(saved) == 3


def test_invalid_cached_roadmap_generates_fresh_result(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    user_id, token = create_authenticated_user(db_session)

    db_session.add(
        CareerRoadmap(
            user_id=user_id,
            career_query="Data Analyst",
            career_query_key="data analyst",
            country_key="india",
            result_json={},
        )
    )
    db_session.commit()

    from app.routers import career as career_router

    calls = []

    def fake_generate_roadmap(**kwargs):
        calls.append(kwargs)
        return fake_roadmap()

    monkeypatch.setattr(
        career_router,
        "generate_career_roadmap",
        fake_generate_roadmap,
    )

    response = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(token),
        json={
            "career_query": "Data Analyst",
            "country": "India",
        },
    )

    assert response.status_code == 200
    assert response.json()["career_title"] == "Data Analyst"
    assert len(calls) == 1

    saved = db_session.scalars(
        select(CareerRoadmap).where(CareerRoadmap.user_id == user_id)
    ).all()

    assert len(saved) == 1
    assert saved[0].result_json["career_title"] == "Data Analyst"


def test_roadmap_cache_is_isolated_between_users(
    client: TestClient,
    db_session: Session,
    monkeypatch,
):
    first_user_id, _ = create_authenticated_user(db_session)
    second_user_id, second_token = create_authenticated_user(db_session)

    cached = CareerRoadmap(
        user_id=first_user_id,
        career_query="Data Analyst",
        career_query_key="data analyst",
        country_key="india",
        result_json=fake_roadmap().model_dump(mode="json"),
    )

    db_session.add(cached)
    db_session.commit()

    from app.routers import career as career_router

    calls = []

    def fake_generate_roadmap(**kwargs):
        calls.append(kwargs)
        return fake_roadmap()

    monkeypatch.setattr(
        career_router,
        "generate_career_roadmap",
        fake_generate_roadmap,
    )

    response = client.post(
        "/api/career/roadmap/generate",
        headers=auth_headers(second_token),
        json={
            "career_query": "Data Analyst",
            "country": "India",
        },
    )

    assert response.status_code == 200
    assert len(calls) == 1

    second_user_records = db_session.scalars(
        select(CareerRoadmap).where(CareerRoadmap.user_id == second_user_id)
    ).all()

    assert len(second_user_records) == 1
    assert second_user_records[0].user_id != first_user_id
