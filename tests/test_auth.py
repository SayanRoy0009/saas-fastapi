import pytest


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard",
        "/customers",
        "/customers/1",
        "/subscriptions",
        "/plans",
        "/invoices",
        "/activity",
        "/settings",
    ],
)
def test_admin_pages_require_login(client, path):
    res = client.get(path, follow_redirects=False)
    assert res.status_code == 303
    assert res.headers["location"] == "/login"


def test_login_and_register_pages_render(client):
    login_res = client.get("/login")
    assert login_res.status_code == 200
    assert "Login Here" in login_res.text

    reg_res = client.get("/register")
    assert reg_res.status_code == 200
    assert "Register Here" in reg_res.text
