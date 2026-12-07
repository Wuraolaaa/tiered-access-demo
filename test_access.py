"""
Access tests. Run with:  pytest

Each test is a sentence: "as [who], I ask for [what], and I expect [result]".
They should all FAIL until you write require_role() in app.py.
"""
import pytest

from app import PUBLIC_FIELDS, create_app

USERS = {
    "pat": ("pat-demo-pass", 1),     # public
    "blake": ("blake-demo-pass", 2),  # private (board)
    "alex": ("alex-demo-pass", 3),    # admin
}
HISTORICAL_IDS = {1, 2, 3, 4, 5}
ACTIVE_ID = 6
INACTIVE_LIVING_ID = 10


@pytest.fixture
def app(tmp_path):
    app = create_app(str(tmp_path / "test.db"))
    app.config["TESTING"] = True
    return app


def login(app, username):
    """Return a fresh client that is logged in as the given demo user."""
    client = app.test_client()
    password, _ = USERS[username]
    res = client.post("/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return client


# ----------------------------------------------------- not logged in (401)

def test_anonymous_cannot_list_members(app):
    assert app.test_client().get("/members").status_code == 401


def test_anonymous_cannot_read_a_record(app):
    assert app.test_client().get(f"/members/{ACTIVE_ID}").status_code == 401


def test_wrong_password_is_refused(app):
    res = app.test_client().post("/login", json={"username": "alex", "password": "nope"})
    assert res.status_code == 401


# ----------------------------------------------------- public account

def test_public_list_is_historical_members_only(app):
    res = login(app, "pat").get("/members")
    assert res.status_code == 200
    assert {m["id"] for m in res.get_json()} == HISTORICAL_IDS


def test_public_list_only_contains_allowed_fields(app):
    members = login(app, "pat").get("/members").get_json()
    for m in members:
        assert set(m.keys()) <= set(PUBLIC_FIELDS)
        assert "notes" not in m


def test_public_gets_not_found_for_a_current_member(app):
    client = login(app, "pat")
    assert client.get(f"/members/{ACTIVE_ID}").status_code == 404
    assert client.get(f"/members/{INACTIVE_LIVING_ID}").status_code == 404


def test_public_cannot_tell_a_hidden_record_from_a_missing_one(app):
    client = login(app, "pat")
    hidden = client.get(f"/members/{ACTIVE_ID}")
    missing = client.get("/members/9999")
    assert hidden.status_code == missing.status_code == 404


def test_public_cannot_edit(app):
    res = login(app, "pat").put("/members/1", json={"name": "Hacked"})
    assert res.status_code == 403


# ----------------------------------------------------- private (board) account

def test_private_sees_every_member(app):
    res = login(app, "blake").get("/members")
    assert res.status_code == 200
    assert len(res.get_json()) == 12


def test_private_can_read_a_current_member(app):
    assert login(app, "blake").get(f"/members/{ACTIVE_ID}").status_code == 200


def test_private_cannot_edit(app):
    res = login(app, "blake").put(f"/members/{ACTIVE_ID}", json={"name": "Hacked"})
    assert res.status_code == 403


def test_private_cannot_change_roles(app):
    res = login(app, "blake").put("/users/1/role", json={"role": "admin"})
    assert res.status_code == 403


# ----------------------------------------------------- admin account

def test_admin_can_edit_and_the_change_sticks(app):
    admin = login(app, "alex")
    res = admin.put(f"/members/{ACTIVE_ID}", json={"name": "Renamed Member"})
    assert res.status_code == 200
    assert admin.get(f"/members/{ACTIVE_ID}").get_json()["name"] == "Renamed Member"


def test_admin_can_change_a_role(app):
    res = login(app, "alex").put("/users/1/role", json={"role": "private"})
    assert res.status_code == 200


def test_admin_cannot_set_a_role_that_does_not_exist(app):
    res = login(app, "alex").put("/users/1/role", json={"role": "superuser"})
    assert res.status_code == 400


# ----------------------------------------------------- role changes are immediate

def test_demotion_takes_effect_on_the_very_next_request(app):
    board = login(app, "blake")          # logged in as private
    assert len(board.get("/members").get_json()) == 12

    admin = login(app, "alex")
    assert admin.put("/users/2/role", json={"role": "public"}).status_code == 200

    # same session, no new login: the server must notice the new role
    after = board.get("/members").get_json()
    assert {m["id"] for m in after} == HISTORICAL_IDS
