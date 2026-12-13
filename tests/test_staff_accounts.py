from app import db
from app.models import User


def test_inactive_user_cannot_log_in(app, client):
    with app.app_context():
        user = User(username="inactive-user", role="receptionist", is_active=False)
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()

    response = client.post("/login", data={
        "username": "inactive-user",
        "password": "long-test-password",
    })
    assert response.status_code == 200
    assert b"Invalid username or password" in response.data


def test_non_admin_cannot_open_staff_management(app, client):
    with app.app_context():
        user = User(username="reception-user", role="receptionist")
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()

    client.post("/login", data={
        "username": "reception-user",
        "password": "long-test-password",
    })
    assert client.get("/admin/users").status_code == 403


def test_admin_can_create_staff_account(app, authenticated_client):
    response = authenticated_client.post("/admin/users", data={
        "username": "new-receptionist",
        "password": "long-test-password",
        "role": "receptionist",
    })
    assert response.status_code == 302

    with app.app_context():
        user = db.session.scalar(
            db.select(User).where(User.username == "new-receptionist")
        )
        assert user is not None
        assert user.role == "receptionist"
        assert user.is_active is True
        assert user.check_password("long-test-password")


def test_admin_can_deactivate_and_reactivate_account(app, authenticated_client):
    with app.app_context():
        user = User(username="toggle-user", role="billing")
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()
        user_id = user.id

    response = authenticated_client.post(f"/admin/users/{user_id}/toggle")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(User, user_id).is_active is False

    response = authenticated_client.post(f"/admin/users/{user_id}/toggle")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(User, user_id).is_active is True


def test_admin_cannot_deactivate_own_account(authenticated_client, app):
    with app.app_context():
        admin = db.session.scalar(
            db.select(User).where(User.username == "testadmin")
        )
        admin_id = admin.id

    response = authenticated_client.post(f"/admin/users/{admin_id}/toggle")
    assert response.status_code == 302
    with app.app_context():
        assert db.session.get(User, admin_id).is_active is True


def test_last_active_admin_cannot_be_deactivated(app, authenticated_client):
    with app.app_context():
        admin = db.session.scalar(
            db.select(User).where(User.username == "testadmin")
        )
        admin_id = admin.id

    # A second admin is created and logged in as the actor.
    with app.app_context():
        second = User(username="second-admin", role="admin")
        second.set_password("long-test-password")
        db.session.add(second)
        db.session.commit()
        second_id = second.id

    # Deactivate the second admin while the original admin is still active.
    authenticated_client.post(f"/admin/users/{second_id}/toggle")

    with app.app_context():
        assert db.session.get(User, second_id).is_active is False
        assert db.session.get(User, admin_id).is_active is True
