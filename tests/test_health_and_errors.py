def test_health_endpoints(client, fake_db):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    api_res = client.get("/api/health")
    assert api_res.status_code == 200
    assert api_res.json()["status"] == "ok"


def test_html_404_renders_custom_page(client):
    res = client.get("/nonexistent-page-xyz")
    assert res.status_code == 404
    assert "404" in res.text
    assert "Page Not Found" in res.text


def test_api_404_returns_json(client):
    res = client.get("/api/nonexistent-endpoint")
    assert res.status_code == 404
    assert res.json()["detail"] == "Not Found"
