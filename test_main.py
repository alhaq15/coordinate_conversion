import pytest
from fastapi.testclient import TestClient
from main import app

client = TestClient(app)
# =========================
# POSITIVE TEST
# =========================
def test_valid_decimal_degree():
    response = client.post("/convert", json={
        "latitude": -6.1754,
        "longitude": 106.8272,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200
    data = response.json()
    assert "result_x" in data
    assert "result_y" in data


def test_valid_dms_format():
    response = client.post("/convert", json={
        "latitude": "6°10'31\"S",
        "longitude": "106°49'38\"E",
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200
    data = response.json()
    assert isinstance(data["result_x"], float)
    assert isinstance(data["result_y"], float)


# =========================
# NEGATIVE TEST
# =========================

def test_invalid_latitude_range():
    response = client.post("/convert", json={
        "latitude": -100,
        "longitude": 106,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 422


def test_invalid_longitude_range():
    response = client.post("/convert", json={
        "latitude": -6,
        "longitude": 200,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 422


def test_invalid_dms_format():
    response = client.post("/convert", json={
        "latitude": "invalid_format",
        "longitude": "106°49'38\"E",
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 422


def test_invalid_crs():
    response = client.post("/convert", json={
        "latitude": -6.17,
        "longitude": 106.82,
        "source_crs": "EPSG:999999",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 422


# =========================
# EDGE TEST
# =========================

def test_latitude_upper_edge():
    response = client.post("/convert", json={
        "latitude": 90,
        "longitude": 0,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200


def test_latitude_lower_edge():
    response = client.post("/convert", json={
        "latitude": -90,
        "longitude": 0,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200


def test_longitude_upper_edge():
    response = client.post("/convert", json={
        "latitude": 0,
        "longitude": 180,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200


def test_longitude_lower_edge():
    response = client.post("/convert", json={
        "latitude": 0,
        "longitude": -180,
        "source_crs": "EPSG:4326",
        "target_crs": "EPSG:3857"
    })

    assert response.status_code == 200
