import pytest

from app import create_app, db
from app.models import User


@pytest.fixture()
def app(tmp_path):
    database_path = tmp_path / "test-mediflow.db"

    application = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "SECRET_KEY": "test-secret-key-not-for-production",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path}",
    })

    with application.app_context():
        db.create_all()

        user = User(username="testadmin", role="admin")
        user.set_password("test-password-123")
        db.session.add(user)
        db.session.commit()

    yield application

    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def authenticated_client(client):
    response = client.post(
        "/login",
        data={
            "username": "testadmin",
            "password": "test-password-123",
        },
    )
    assert response.status_code == 302
    return client
