def test_api_dashboard(client, fake_db):
    res = client.get("/api/dashboard")
    assert res.status_code == 200
    body = res.json()
    assert "total_customers" in body
    assert "active_subs" in body
    assert "total_plans" in body


def test_api_plans_list_and_single(client, fake_db):
    list_res = client.get("/api/plans")
    assert list_res.status_code == 200
    assert isinstance(list_res.json(), list)

    get_res = client.get("/api/plans/1")
    assert get_res.status_code == 200
    assert get_res.json()["name"] == "Pro"


def test_api_customers_invoices_and_activity(client, fake_db):
    cust_res = client.get("/api/customers?page=1&per_page=10")
    assert cust_res.status_code == 200
    assert "customers" in cust_res.json()

    inv_res = client.get("/api/invoices?page=1")
    assert inv_res.status_code == 200
    assert "invoices" in inv_res.json()

    act_res = client.get("/api/activity?page=1")
    assert act_res.status_code == 200
    assert "logs" in act_res.json()
