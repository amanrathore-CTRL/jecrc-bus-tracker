from __future__ import annotations

from datetime import datetime, timedelta, timezone

from app.models import RouteDeviationEvent, Trip
from app.services.tracking_math import (
    compute_stop_etas,
    haversine_meters,
    interpolate_along_polyline,
    project_point_onto_polyline,
)


def test_eta_computation_and_stale_stationary_fallbacks():
    poly = [[26.8548, 75.7947], [26.8240, 75.7985], [26.8012, 75.8224]]

    class FakeStop:
        def __init__(self, id, stop_order, name, lat, lng):
            self.id = id
            self.stop_order = stop_order
            self.name = name
            self.latitude = lat
            self.longitude = lng

    stops = [
        FakeStop(1, 1, "Durgapura", 26.8548, 75.7947),
        FakeStop(2, 2, "Sanganer Flyover", 26.8240, 75.7985),
        FakeStop(3, 3, "Pratap Nagar", 26.8012, 75.8224),
    ]

    # Bus halfway between stop 1 and stop 2 moving at 36 km/h
    mid_lat, mid_lng, _ = interpolate_along_polyline(poly, 0.25)
    res = compute_stop_etas(
        current_lat=mid_lat,
        current_lng=mid_lng,
        ema_speed_kmh=36.0,
        current_speed_kmh=36.0,
        accuracy_m=10.0,
        is_gps_stale=False,
        polyline=poly,
        stops=stops,
        default_avg_speed_kmh=30.0,
    )
    assert res["confidence"] == "high"
    assert res["stops"][0]["status"] == "passed"
    assert res["stops"][1]["status"] == "next"
    assert res["stops"][2]["status"] == "upcoming"
    assert res["stops"][1]["eta_minutes"] < res["stops"][2]["eta_minutes"]

    # Zero speed (traffic stop) falls back to average speed with low confidence
    stationary = compute_stop_etas(
        current_lat=mid_lat,
        current_lng=mid_lng,
        ema_speed_kmh=0.0,
        current_speed_kmh=0.0,
        accuracy_m=15.0,
        is_gps_stale=False,
        polyline=poly,
        stops=stops,
        default_avg_speed_kmh=30.0,
    )
    assert stationary["confidence"] == "low"
    assert stationary["effective_speed_kmh"] == 30.0
    assert stationary["stops"][1]["eta_minutes"] > 0

    # Stale GPS falls back with stale confidence
    stale = compute_stop_etas(
        current_lat=mid_lat,
        current_lng=mid_lng,
        ema_speed_kmh=40.0,
        current_speed_kmh=40.0,
        accuracy_m=15.0,
        is_gps_stale=True,
        polyline=poly,
        stops=stops,
        default_avg_speed_kmh=30.0,
    )
    assert stale["confidence"] == "stale"


def test_route_deviation_hysteresis_avoids_single_gps_spike_and_resolves(client, driver_headers):
    tid = client.post("/api/trips", headers=driver_headers, json={"route_id": 1, "bus_id": 1}).get_json()["trip"]["id"]
    client.post(f"/api/trips/{tid}/start", headers=driver_headers)

    t0 = datetime.now(timezone.utc) - timedelta(seconds=30)

    # Point 1: on route
    r1 = client.post(
        f"/api/trips/{tid}/location",
        headers=driver_headers,
        json={"latitude": 26.8548, "longitude": 75.7947, "speed_kmh": 30, "accuracy_m": 10, "sequence_no": 1, "recorded_at": t0.isoformat()},
    ).get_json()
    assert r1["deviation_triggered"] is False

    # Point 2: single outlier ~280m off route -> hysteresis prevents false alarm on 1st point
    r2 = client.post(
        f"/api/trips/{tid}/location",
        headers=driver_headers,
        json={"latitude": 26.8548, "longitude": 75.7978, "speed_kmh": 30, "accuracy_m": 10, "sequence_no": 2, "recorded_at": (t0 + timedelta(seconds=5)).isoformat()},
    ).get_json()
    assert r2["deviation_triggered"] is False
    assert r2["trip"]["is_deviated"] is False

    # Point 3: 2nd consecutive point off route -> triggers persistent RouteDeviationEvent!
    r3 = client.post(
        f"/api/trips/{tid}/location",
        headers=driver_headers,
        json={"latitude": 26.8520, "longitude": 75.7985, "speed_kmh": 30, "accuracy_m": 10, "sequence_no": 3, "recorded_at": (t0 + timedelta(seconds=10)).isoformat()},
    ).get_json()
    assert r3["deviation_triggered"] is True
    assert r3["trip"]["is_deviated"] is True
    assert RouteDeviationEvent.query.filter_by(trip_id=tid).count() == 1

    # Point 4: returns to route (Pratap Nagar Sec 8 stop on R-101) -> resolves deviation cleanly
    r4 = client.post(
        f"/api/trips/{tid}/location",
        headers=driver_headers,
        json={"latitude": 26.8012, "longitude": 75.8224, "speed_kmh": 30, "accuracy_m": 10, "sequence_no": 4, "recorded_at": (t0 + timedelta(seconds=15)).isoformat()},
    ).get_json()
    assert r4["deviation_resolved"] is True
    assert r4["trip"]["is_deviated"] is False
    assert RouteDeviationEvent.query.filter_by(trip_id=tid).first().resolved_at is not None


def test_polyline_projection_sanity():
    poly = [[26.80, 75.80], [26.80, 75.82]]
    proj = project_point_onto_polyline(26.801, 75.81, poly)
    expected_m = haversine_meters(26.80, 75.81, 26.801, 75.81)
    assert abs(proj.perpendicular_distance_m - expected_m) < 2.0
