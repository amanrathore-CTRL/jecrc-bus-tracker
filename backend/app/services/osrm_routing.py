from __future__ import annotations

import json
import urllib.request


def fetch_osrm_road_polyline(waypoints: list[list[float]], timeout_sec: float = 4.0) -> list[list[float]]:
    """
    Fetch real road-following coordinates from the free public OSRM routing server.
    Falls back cleanly to straight stop-to-stop segments if offline or rate-limited.
    """
    if len(waypoints) < 2:
        return waypoints

    coords_param = ";".join(f"{pt[1]:.6f},{pt[0]:.6f}" for pt in waypoints)
    url = f"https://router.project-osrm.org/route/v1/driving/{coords_param}?overview=full&geometries=geojson"

    try:
        req = urllib.request.Request(url, headers={"User-Agent": "JECRC-Bus-Tracker/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        routes = data.get("routes") or []
        if routes and routes[0].get("geometry", {}).get("coordinates"):
            # GeoJSON returns [lng, lat] -> convert to Leaflet [lat, lng]
            coords = [[round(c[1], 6), round(c[0], 6)] for c in routes[0]["geometry"]["coordinates"]]
            if len(coords) >= 2:
                return coords
    except Exception:
        pass
    return waypoints
