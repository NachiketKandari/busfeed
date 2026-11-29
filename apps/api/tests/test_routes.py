from __future__ import annotations

from datetime import date, datetime
from uuid import uuid4

from sqlalchemy import select

from app.db import SessionLocal
from app.domain.models import Route, Trip


def _route_payload(code: str | None = None) -> dict:
    return {
        "code": code or f"RTE-{uuid4().hex[:8].upper()}",
        "name": "Pune → Mumbai",
        "origin": "Pune",
        "destination": "Mumbai",
        "service_name": "Deccan Voyager",
        "stops": [
            {"name": "Pune Station", "offset_minutes": 0},
            {"name": "Wakad", "offset_minutes": 45},
            {"name": "Dadar", "offset_minutes": 200},
        ],
    }


def test_create_route_and_list_it(client):
    payload = _route_payload()
    response = client.post("/api/routes", json=payload)
    assert response.status_code == 201, response.text
    route = response.json()
    assert route["code"] == payload["code"]
    assert [stop["name"] for stop in route["stops"]] == [
        "Pune Station",
        "Wakad",
        "Dadar",
    ]
    assert [stop["sequence"] for stop in route["stops"]] == [1, 2, 3]
    assert route["trips_count"] == 0

    listed = client.get("/api/routes")
    assert listed.status_code == 200
    assert any(row["id"] == route["id"] for row in listed.json())


def test_route_code_must_be_unique(client):
    payload = _route_payload()
    assert client.post("/api/routes", json=payload).status_code == 201
    duplicate = client.post("/api/routes", json=payload)
    assert duplicate.status_code == 409
    assert "already exists" in duplicate.json()["error"]["message"]


def test_route_rejects_duplicate_stops_and_decreasing_offsets(client):
    payload = _route_payload(code="PUNE-BOM-03")
    payload["stops"] = [
        {"name": "Pune Station", "offset_minutes": 30},
        {"name": "Pune Station", "offset_minutes": 60},
    ]
    duplicate = client.post("/api/routes", json=payload)
    assert duplicate.status_code == 409
    assert "unique" in duplicate.json()["error"]["message"]

    payload["stops"] = [
        {"name": "Pune Station", "offset_minutes": 60},
        {"name": "Wakad", "offset_minutes": 30},
    ]
    decreasing = client.post("/api/routes", json=payload)
    assert decreasing.status_code == 409
    assert "increase" in decreasing.json()["error"]["message"]


def test_create_trip_instantiates_route_stops(client):
    route = client.post("/api/routes", json=_route_payload()).json()
    response = client.post(
        "/api/trips",
        json={
            "route_id": route["id"],
            "service_date": date.today().isoformat(),
            "departure": "07:30:00",
            "bus_number": "mh-12-xy-9001",
            "conductor_name": "Suresh Pawar",
        },
    )
    assert response.status_code == 201, response.text
    trip = response.json()
    assert trip["route"] == "Pune → Mumbai"
    assert trip["bus_number"] == "MH-12-XY-9001"
    assert trip["status"] == "scheduled"
    assert [stop["name"] for stop in trip["stops"]] == [
        "Pune Station",
        "Wakad",
        "Dadar",
    ]
    offsets = [
        (
            datetime.fromisoformat(stop["scheduled_arrival_at"])
            - datetime.fromisoformat(trip["scheduled_start_at"])
        ).total_seconds()
        / 60
        for stop in trip["stops"]
    ]
    assert offsets == [0, 45, 200]

    with SessionLocal() as db:
        stored = db.get(Trip, trip["id"])
        assert stored is not None and stored.route_id == route["id"]
        assert db.scalar(select(Route.id).where(Route.id == route["id"])) == route["id"]


def test_trip_requires_a_known_route_and_no_duplicate_bus(client):
    missing = client.post(
        "/api/trips",
        json={
            "route_id": "rte_missing",
            "service_date": date.today().isoformat(),
            "departure": "07:30:00",
            "bus_number": "MH-12-XY-9002",
            "conductor_name": "Suresh Pawar",
        },
    )
    assert missing.status_code == 404

    route = client.post(
        "/api/routes", json=_route_payload(code="PUNE-BOM-04")
    ).json()
    payload = {
        "route_id": route["id"],
        "service_date": date.today().isoformat(),
        "departure": "07:30:00",
        "bus_number": "MH-12-XY-9003",
        "conductor_name": "Suresh Pawar",
    }
    assert client.post("/api/trips", json=payload).status_code == 201
    duplicate = client.post("/api/trips", json=payload)
    assert duplicate.status_code == 409
    assert "already scheduled" in duplicate.json()["error"]["message"]
