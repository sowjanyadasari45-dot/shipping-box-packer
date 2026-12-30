"""Integration tests for the FastAPI HTTP endpoints."""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


class TestHealthAndBoxes:
    def test_health_endpoint(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_boxes_endpoint_returns_fixed_catalogue(self):
        response = client.get("/boxes")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert [item["name"] for item in data] == ["A", "B", "C"]


class TestPackEndpoint:
    def test_example_payload_from_assignment(self):
        payload = [
            {"id": 123, "width": 10, "height": 10, "length": 10, "weight": 5},
            {"id": 125, "width": 5, "height": 5, "length": 10, "weight": 10},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 200
        body = response.json()
        assert body["box_count"] == 1
        assert len(body["boxes"]) == 1
        assert body["boxes"][0]["box_type"] == "B"
        assert sorted(body["boxes"][0]["package_ids"]) == [123, 125]
        assert body["boxes"][0]["total_weight"] == 15.0

    def test_empty_list_returns_zero_boxes(self):
        response = client.post("/pack", json=[])
        assert response.status_code == 200
        assert response.json() == {"box_count": 0, "boxes": []}

    def test_string_package_ids_are_supported(self):
        payload = [
            {"id": "pkg-a", "width": 10, "height": 10, "length": 10, "weight": 5},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 200
        body = response.json()
        assert body["box_count"] == 1
        assert body["boxes"][0]["package_ids"] == ["pkg-a"]

    def test_unpackable_package_returns_422_with_details(self):
        payload = [
            {"id": 1, "width": 10, "height": 10, "length": 10, "weight": 5},
            {"id": 2, "width": 500, "height": 100, "length": 100, "weight": 10},
            {"id": 3, "width": 10, "height": 10, "length": 10, "weight": 5000},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"] == "unpackable_packages"
        assert [item["id"] for item in body["unpackable_packages"]] == [2, 3]

    def test_negative_dimension_returns_422(self):
        payload = [
            {"id": 1, "width": -10, "height": 10, "length": 10, "weight": 5},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"] == "validation_error"
        assert "width" in body["detail"]

    def test_zero_weight_returns_422(self):
        payload = [
            {"id": 1, "width": 10, "height": 10, "length": 10, "weight": 0},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"] == "validation_error"
        assert "weight" in body["detail"]

    def test_missing_required_field_returns_422(self):
        payload = [
            {"id": 1, "width": 10, "height": 10, "length": 10},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"] == "validation_error"
        assert "weight" in body["detail"]

    def test_duplicate_ids_return_422(self):
        payload = [
            {"id": 1, "width": 10, "height": 10, "length": 10, "weight": 5},
            {"id": 1, "width": 5, "height": 5, "length": 5, "weight": 2},
        ]
        response = client.post("/pack", json=payload)
        assert response.status_code == 422
        body = response.json()
        assert body["error"] == "duplicate_package_ids"

    def test_non_list_body_returns_422(self):
        response = client.post("/pack", json={"id": 1, "width": 10})
        assert response.status_code == 422
        assert response.json()["error"] == "validation_error"

    def test_malformed_json_returns_422(self):
        response = client.post(
            "/pack",
            content="{invalid json",
            headers={"Content-Type": "application/json"},
        )
        assert response.status_code == 422
        assert response.json()["error"] == "validation_error"
