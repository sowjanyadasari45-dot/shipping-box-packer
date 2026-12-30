"""API integration tests for the FastAPI endpoints."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_boxes_endpoint():
    response = client.get("/boxes")
    assert response.status_code == 200
    assert [b["name"] for b in response.json()] == ["A", "B", "C"]


def test_pack_example_payload():
    payload = [
        {"id": 123, "width": 10, "height": 10, "length": 10, "weight": 5},
        {"id": 125, "width": 5, "height": 5, "length": 10, "weight": 10},
    ]
    response = client.post("/pack", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["box_count"] == 1
    assert body["boxes"][0]["box_type"] == "B"
    assert sorted(body["boxes"][0]["package_ids"]) == [123, 125]
    assert body["boxes"][0]["total_weight"] == 15.0


def test_pack_empty_list():
    response = client.post("/pack", json=[])
    assert response.status_code == 200
    assert response.json() == {"box_count": 0, "boxes": []}


def test_pack_unpackable_returns_422():
    payload = [
        {"id": 1, "width": 10, "height": 10, "length": 10, "weight": 5},
        {"id": 2, "width": 500, "height": 100, "length": 100, "weight": 10},
    ]
    response = client.post("/pack", json=payload)
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "unpackable_packages"
    assert body["unpackable_packages"][0]["id"] == 2


def test_pack_negative_dimension_returns_422():
    payload = [{"id": 1, "width": -5, "height": 10, "length": 10, "weight": 5}]
    response = client.post("/pack", json=payload)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_pack_zero_weight_returns_422():
    payload = [{"id": 1, "width": 10, "height": 10, "length": 10, "weight": 0}]
    response = client.post("/pack", json=payload)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_pack_missing_field_returns_422():
    payload = [{"id": 1, "width": 10, "height": 10, "length": 10}]
    response = client.post("/pack", json=payload)
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"


def test_pack_duplicate_ids_returns_422():
    payload = [
        {"id": 1, "width": 10, "height": 10, "length": 10, "weight": 5},
        {"id": 1, "width": 5, "height": 5, "length": 5, "weight": 2},
    ]
    response = client.post("/pack", json=payload)
    assert response.status_code == 422
    assert response.json()["error"] == "duplicate_package_ids"


def test_pack_invalid_json_returns_422():
    response = client.post(
        "/pack",
        content="{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422
    assert response.json()["error"] == "validation_error"
