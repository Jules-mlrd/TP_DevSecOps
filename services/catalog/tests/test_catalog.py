from services.catalog.app import app


def test_health_endpoint():
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data["status"] == "ok"
    assert data["service"] == "catalog"


def test_items_endpoint():
    client = app.test_client()
    response = client.get("/items")
    assert response.status_code == 200
    data = response.get_json()
    assert "items" in data
    assert isinstance(data["items"], list)


def test_discount_should_return_200():
    """
    Test correspondant au scénario du sujet : il doit être rouge
    tant que l'endpoint /discount est buggé, puis vert une fois corrigé.
    Dans notre version corrigée, il doit donc passer.
    """
    client = app.test_client()
    response = client.post("/discount", json={"pct": 10})
    assert response.status_code == 200
    data = response.get_json()
    assert "new_price" in data

