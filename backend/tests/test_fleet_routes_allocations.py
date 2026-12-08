from __future__ import annotations


def test_route_and_stop_creation_and_reorder(client, admin_headers):
    res = client.post(
        "/api/routes",
        headers=admin_headers,
        json={
            "route_code": "R-201",
            "name": "Bapu Nagar -> JECRC University",
            "origin_name": "Bapu Nagar",
            "destination_name": "JECRC University Campus",
            "stops": [
                {"name": "Bapu Nagar", "latitude": 26.8775, "longitude": 75.8020, "scheduled_offset_min": 0},
                {"name": "JLN Marg", "latitude": 26.8530, "longitude": 75.8060, "scheduled_offset_min": 12},
                {"name": "JECRC Campus", "latitude": 26.7755, "longitude": 75.8772, "scheduled_offset_min": 40},
            ],
        },
    )
    assert res.status_code == 201
    route = res.get_json()["route"]
    assert route["route_code"] == "R-201"
    assert route["stop_count"] == 3
    assert route["total_distance_km"] > 10.0

    # Add a 4th stop at position 2
    stop_res = client.post(
        f"/api/routes/{route['id']}/stops",
        headers=admin_headers,
        json={
            "name": "Gopalpura Mode",
            "latitude": 26.8650,
            "longitude": 75.7980,
            "stop_order": 2,
        },
    )
    assert stop_res.status_code == 201
    updated_stops = stop_res.get_json()["route"]["stops"]
    assert [s["name"] for s in updated_stops] == ["Bapu Nagar", "Gopalpura Mode", "JLN Marg", "JECRC Campus"]

    # Reorder stops safely
    reordered_ids = [updated_stops[0]["id"], updated_stops[2]["id"], updated_stops[1]["id"], updated_stops[3]["id"]]
    reorder_res = client.put(
        f"/api/routes/{route['id']}/stops/reorder",
        headers=admin_headers,
        json={"stop_ids": reordered_ids},
    )
    assert reorder_res.status_code == 200
    assert [s["id"] for s in reorder_res.get_json()["route"]["stops"]] == reordered_ids


def test_bus_driver_and_student_allocation_flow(client, admin_headers, student_headers):
    bus_res = client.post(
        "/api/buses",
        headers=admin_headers,
        json={
            "bus_number": "RJ14-JC-99",
            "registration_number": "RJ14-PB-9999",
            "capacity": 50,
            "model": "Tata Starbus Ultra 45S",
            "bus_type": "AC",
            "assigned_driver_id": 1,
        },
    )
    assert bus_res.status_code == 201
    bus_id = bus_res.get_json()["bus"]["id"]

    # Allocate student 1 to route 2 and new bus
    r2 = client.get("/api/routes", headers=admin_headers).get_json()["routes"][1]
    alloc_res = client.post(
        "/api/allocations",
        headers=admin_headers,
        json={
            "student_id": 1,
            "route_id": r2["id"],
            "bus_id": bus_id,
            "pickup_stop_id": r2["stops"][1]["id"],
            "dropoff_stop_id": r2["stops"][-1]["id"],
            "status": "active",
        },
    )
    assert alloc_res.status_code == 200
    assert alloc_res.get_json()["allocation"]["bus_number"] == "RJ14-JC-99"

    # Student 1 sees updated allocation
    me = client.get("/api/allocations/me", headers=student_headers).get_json()
    assert me["allocation"]["route_id"] == r2["id"]
    assert me["allocation"]["bus_number"] == "RJ14-JC-99"
