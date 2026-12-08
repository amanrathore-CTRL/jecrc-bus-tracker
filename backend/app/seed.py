from __future__ import annotations

import json
from flask import current_app

from app.extensions import db
from app.models import (
    Bus,
    Driver,
    Notification,
    Route,
    RouteStop,
    Schedule,
    Student,
    StudentTransportAllocation,
    SystemSetting,
    User,
)
from app.services.osrm_routing import fetch_osrm_road_polyline
from app.services.tracking_math import polyline_length_meters
from app.utils.auth import hash_password

DEFAULT_SETTINGS = [
    ("deviation_threshold_m", "150", "Maximum perpendicular distance (meters) from assigned route before triggering deviation alert"),
    ("deviation_consecutive_points", "2", "Consecutive out-of-corridor GPS updates required before raising deviation alert"),
    ("stale_gps_timeout_sec", "45", "Seconds without GPS heartbeat before marking bus location as STALE"),
    ("default_avg_speed_kmh", "30", "Fallback average bus speed (km/h) used when bus is stationary or GPS is stale"),
    ("min_moving_speed_kmh", "3", "Minimum speed (km/h) considered actively moving"),
    ("gps_update_interval_sec", "3", "Recommended smartphone GPS broadcast interval in seconds"),
    ("map_tile_url", "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "Configurable OpenStreetMap / Leaflet tile template URL"),
    ("map_attribution", "&copy; OpenStreetMap contributors", "Map tile attribution notice"),
]

JECRC_STOP = ("JECRC University Campus", "Vidhani Main Gate", 26.7755, 75.8772, 50)

ROUTE_SPECS = [
    ("R-101", "Mansarovar -> JECRC", "Mansarovar Metro", [
        ("Mansarovar Metro Station", "New Sanganer Rd", 26.8794, 75.7501, 0),
        ("Gopalpura Bypass", "Riddhi Siddhi", 26.8712, 75.7765, 10),
        ("Durgapura Bus Stand", "Tonk Road", 26.8548, 75.7947, 20),
        ("Pratap Nagar Sec 8", "Kumbha Marg", 26.8012, 75.8224, 35),
        JECRC_STOP,
    ]),
    ("R-102", "Vaishali Nagar -> JECRC", "Amrapali Circle", [
        ("Amrapali Circle", "Vaishali Nagar", 26.9120, 75.7445, 0),
        ("Sodala Metro", "Ajmer Road", 26.9012, 75.7740, 12),
        ("Rambagh Circle", "SMS Stadium", 26.8965, 75.8081, 24),
        ("World Trade Park", "JLN Marg", 26.8535, 75.8058, 36),
        JECRC_STOP,
    ]),
    ("R-103", "Malviya Nagar -> JECRC", "Gaurav Tower", [
        ("Gaurav Tower", "Malviya Nagar", 26.8542, 75.8054, 0),
        ("Jawahar Circle", "Patrika Gate", 26.8404, 75.8005, 10),
        ("Airport Terminal 2", "Sanganer Link", 26.8242, 75.8091, 20),
        ("Haldighati Marg", "Pratap Nagar", 26.7985, 75.8284, 32),
        JECRC_STOP,
    ]),
    ("R-104", "Jagatpura -> JECRC", "Jagatpura Railway Crossing", [
        ("Jagatpura Fatak", "Mahal Road", 26.8378, 75.8620, 0),
        ("SKIT Crossing", "Ramnagariya", 26.8215, 75.8645, 12),
        ("Bombay Hospital", "Mahal Rd South", 26.8035, 75.8602, 24),
        ("Sitapura RIICO", "Goner Mod", 26.7848, 75.8665, 36),
        JECRC_STOP,
    ]),
    ("R-105", "Vidyadhar Nagar -> JECRC", "National Handloom", [
        ("Vidyadhar Nagar", "Sector 2", 26.9605, 75.7832, 0),
        ("Sikar Road", "Ambabari", 26.9428, 75.7885, 12),
        ("Pani Pech", "Jhotwara Rd", 26.9295, 75.7960, 22),
        ("Badi Chaupar", "MI Road Link", 26.9212, 75.8260, 34),
        JECRC_STOP,
    ]),
    ("R-106", "Raja Park -> JECRC", "Panchwati Circle", [
        ("Panchwati Circle", "Raja Park", 26.8955, 75.8295, 0),
        ("Trimurti Circle", "JLN Marg", 26.8942, 75.8148, 10),
        ("Gandhi Nagar", "Tonk Phatak", 26.8810, 75.8012, 22),
        ("Sitapura Gate", "Tonk Road", 26.7834, 75.8542, 38),
        JECRC_STOP,
    ]),
    ("R-107", "C-Scheme -> JECRC", "Statue Circle", [
        ("Statue Circle", "C-Scheme", 26.9082, 75.8048, 0),
        ("Ajmeri Gate", "MI Road", 26.9152, 75.8180, 10),
        ("Nehru Garden", "Tonk Road", 26.8878, 75.8025, 22),
        ("Sanganer Flyover", "Tonk Road", 26.8240, 75.7985, 36),
        JECRC_STOP,
    ]),
    ("R-108", "Sodala - Civil Lines -> JECRC", "Civil Lines Metro", [
        ("Civil Lines Metro", "Ajmer Rd", 26.9068, 75.7850, 0),
        ("22 Godown", "Hawa Sadak", 26.9005, 75.7928, 10),
        ("Bapu Nagar", "Gandhi Nagar Stn", 26.8775, 75.8020, 22),
        ("Durgapura", "Maharani Farm", 26.8548, 75.7947, 34),
        JECRC_STOP,
    ]),
    ("R-109", "Jhotwara -> JECRC", "Kanta Chauraha", [
        ("Kanta Chauraha", "Jhotwara", 26.9420, 75.7470, 0),
        ("Khatipura Mode", "Queens Rd", 26.9218, 75.7565, 14),
        ("Gujar Ki Thadi", "New Sanganer", 26.8832, 75.7710, 28),
        ("Sanganer Bridge", "Tonk Rd", 26.8190, 75.7988, 40),
        JECRC_STOP,
    ]),
    ("R-110", "Shastri Nagar -> JECRC", "Bhatta Basti", [
        ("Shastri Nagar", "Science Park", 26.9462, 75.8012, 0),
        ("Sindhi Camp", "Station Road", 26.9225, 75.7980, 14),
        ("Tonk Phatak", "Lalkothi", 26.8850, 75.8010, 26),
        ("India Gate", "Sitapura", 26.7940, 75.8405, 40),
        JECRC_STOP,
    ]),
    ("R-111", "Ajmer Road (200ft) -> JECRC", "Heerapura 200ft", [
        ("200ft Bypass", "Heerapura", 26.8855, 75.7285, 0),
        ("Patrakar Colony", "Mansarovar Ext", 26.8495, 75.7485, 14),
        ("Vande Mataram", "Mansarovar", 26.8425, 75.7685, 26),
        ("Sanganer Stadium", "Malpura Gate", 26.8170, 75.7910, 38),
        JECRC_STOP,
    ]),
    ("R-112", "Transport Nagar -> JECRC", "Transport Nagar Circle", [
        ("Transport Nagar", "Agra Road", 26.9062, 75.8520, 0),
        ("Jawahar Nagar", "Bypass", 26.8885, 75.8390, 12),
        ("Apex Circle", "Malviya Ind.", 26.8540, 75.8290, 24),
        ("Kumbha Marg", "Pratap Nagar", 26.8050, 75.8350, 38),
        JECRC_STOP,
    ]),
    ("R-113", "Sanganer -> JECRC", "Sanganer Main Market", [
        ("Sanganer Bus Stand", "Diggi Rd", 26.8192, 75.7865, 0),
        ("Pinjrapole Gaushala", "Tonk Rd", 26.8112, 75.8145, 12),
        ("Bambala Pulia", "Pratap Nagar", 26.7980, 75.8355, 24),
        ("JECRC Foundation", "Sitapura", 26.7820, 75.8580, 36),
        JECRC_STOP,
    ]),
    ("R-114", "Muhana Mandi -> JECRC", "Muhana Terminal", [
        ("Muhana Mandi", "Ring Road", 26.8095, 75.7490, 0),
        ("Iskcon Temple", "Mansarovar Ext", 26.8260, 75.7625, 14),
        ("Sanganer Flyover", "Tonk Road", 26.8240, 75.7985, 26),
        ("Chokhi Dhani", "Tonk Road", 26.7685, 75.8380, 38),
        JECRC_STOP,
    ]),
    ("R-115", "Pratap Nagar -> JECRC", "NRI Circle", [
        ("NRI Circle", "Haldighati Marg", 26.8068, 75.8442, 0),
        ("Sector 11", "Pratap Nagar", 26.7995, 75.8315, 10),
        ("Global Circle", "Sitapura", 26.7862, 75.8465, 22),
        ("Mahatma Gandhi Hosp", "RIICO", 26.7795, 75.8620, 34),
        JECRC_STOP,
    ]),
]

DRIVER_NAMES = [
    "Rajesh Sharma", "Suresh Yadav", "Mahesh Verma", "Dinesh Choudhary", "Ramesh Jat",
    "Mukesh Gurjar", "Naresh Meena", "Harish Kumawat", "Vikram Singh", "Pawan Tiwari",
    "Sunil Rathore", "Anil Chauhan", "Manoj Prajapat", "Deepak Saini", "Vinod Agarwal",
    "Kailash Bairwa", "Govind Mali", "Ashok Pareek", "Sanjay Sharma", "Lokesh Gupta",
]

FIRST_NAMES = [
    "Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Ayaan", "Krishna", "Ishaan",
    "Ananya", "Diya", "Saanvi", "Aadhya", "Kiara", "Pari", "Myra", "Riya", "Avni", "Kavya",
    "Rohan", "Karan", "Dev", "Harsh", "Yash", "Neha", "Pooja", "Sneha", "Tanvi", "Shreya",
]
LAST_NAMES = [
    "Sharma", "Verma", "Gupta", "Jain", "Rathore", "Meena", "Choudhary", "Agarwal", "Patel", "Singh",
]
DEPARTMENTS = ["CSE", "IT", "ECE", "AI & DS", "Mechanical", "Civil"]


def ensure_default_settings() -> None:
    for key, val, desc in DEFAULT_SETTINGS:
        if not db.session.get(SystemSetting, key):
            db.session.add(SystemSetting(key=key, value=val, description=desc))
    db.session.commit()


def seed_demo_data() -> dict:
    """Idempotently seed 15 buses (AC/Non-AC), 20 drivers, 15 routes, 30 schedules, and 450 students."""
    ensure_default_settings()

    if User.query.filter_by(email="admin@jecrc.edu.in").first():
        return {"seeded": False, "reason": "Demo data already exists."}

    is_testing = bool(current_app.config.get("TESTING"))
    driver_pw_hash = hash_password("Driver@123")
    student_pw_hash = hash_password("Student@123")

    # 1. Admin
    admin = User(
        email="admin@jecrc.edu.in",
        password_hash=hash_password("Admin@123"),
        full_name="Transport Officer (JECRC)",
        phone="+91-9829000100",
        role="admin",
    )
    db.session.add(admin)

    # 2. 20 Drivers (DRV-01 .. DRV-20)
    drivers: list[Driver] = []
    for idx, dname in enumerate(DRIVER_NAMES, start=1):
        u = User(
            email=f"driver{idx}@jecrc.edu.in",
            password_hash=driver_pw_hash,
            full_name=dname,
            phone=f"+91-982901{1000 + idx:04d}",
            role="driver",
        )
        db.session.add(u)
        db.session.flush()
        d = Driver(
            user_id=u.id,
            license_number=f"RJ14-2020-{10000 + idx}",
            license_expiry="2031-12-31",
            badge_id=f"DRV-{idx:02d}",
            status="available",
        )
        db.session.add(d)
        db.session.flush()
        drivers.append(d)

    # 3. 15 Buses (Same model, AC & Non-AC mix)
    buses: list[Bus] = []
    for idx in range(1, 16):
        bus_type = "AC" if idx % 2 == 1 else "Non-AC"
        b = Bus(
            bus_number=f"RJ14-JC-{idx:02d}",
            registration_number=f"RJ14-PB-{4500 + idx}",
            capacity=45,
            model="Tata Starbus Ultra 45S",
            bus_type=bus_type,
            assigned_driver_id=drivers[idx - 1].id,
        )
        db.session.add(b)
        db.session.flush()
        buses.append(b)

    # 4. 15 Distinct Routes + Stops + Road-Following Polylines
    routes: list[Route] = []
    route_stops_map: dict[str, list[RouteStop]] = {}

    for code, name, origin, stops_spec in ROUTE_SPECS:
        waypoints = [[s[2], s[3]] for s in stops_spec]
        poly = waypoints if is_testing else fetch_osrm_road_polyline(waypoints, timeout_sec=3.0)
        total_km = polyline_length_meters(poly) / 1000.0
        r = Route(
            route_code=code,
            name=name,
            description=f"JECRC University corridor from {origin} to Vidhani Campus",
            origin_name=origin,
            destination_name="JECRC University Campus",
            polyline_json=json.dumps(poly),
            total_distance_km=round(total_km, 2),
            estimated_duration_min=50,
        )
        db.session.add(r)
        db.session.flush()
        routes.append(r)

        created_stops: list[RouteStop] = []
        cum_km = 0.0
        prev_pt = None
        for idx, (sname, landmark, lat, lng, offset_min) in enumerate(stops_spec, start=1):
            if prev_pt is not None:
                cum_km += polyline_length_meters([prev_pt, [lat, lng]]) / 1000.0
            prev_pt = [lat, lng]
            st = RouteStop(
                route_id=r.id,
                stop_order=idx,
                name=sname,
                landmark=landmark,
                latitude=lat,
                longitude=lng,
                offset_distance_km=round(cum_km, 2),
                scheduled_offset_min=offset_min,
                is_pickup=(idx < len(stops_spec)),
                is_dropoff=(idx == len(stops_spec)),
            )
            db.session.add(st)
            db.session.flush()
            created_stops.append(st)
        route_stops_map[code] = created_stops

    # 5. Morning Batch (8:00-12:50) & Evening Batch (1:00-6:00 PM) Schedules
    for idx, r in enumerate(routes):
        db.session.add(Schedule(
            route_id=r.id, bus_id=buses[idx].id, driver_id=drivers[idx].id,
            batch="morning", shift_name="Morning Pickup (8:00 AM Batch)",
            departure_time="07:05", arrival_time="07:55", days_of_week="Mon,Tue,Wed,Thu,Fri,Sat",
        ))
        db.session.add(Schedule(
            route_id=r.id, bus_id=buses[idx].id, driver_id=drivers[idx].id,
            batch="morning", shift_name="Morning Drop-off (12:50 PM Exit)",
            departure_time="13:00", arrival_time="13:50", days_of_week="Mon,Tue,Wed,Thu,Fri,Sat",
        ))
        db.session.add(Schedule(
            route_id=r.id, bus_id=buses[idx].id, driver_id=drivers[idx].id,
            batch="evening", shift_name="Evening Pickup (1:00 PM Batch)",
            departure_time="12:05", arrival_time="12:55", days_of_week="Mon,Tue,Wed,Thu,Fri,Sat",
        ))
        db.session.add(Schedule(
            route_id=r.id, bus_id=buses[idx].id, driver_id=drivers[idx].id,
            batch="evening", shift_name="Evening Drop-off (6:00 PM Exit)",
            departure_time="18:10", arrival_time="19:00", days_of_week="Mon,Tue,Wed,Thu,Fri,Sat",
        ))

    # 6. 450 Students (30 students per bus x 15 buses)
    named_overrides = {
        (0, 0): ("aman@jecrc.edu.in", "Aman Rathore", "23BCON1887", "morning"),
        (0, 1): ("nidhi@jecrc.edu.in", "Nidhi Sharma", "23BCON1888", "morning"),
        (1, 0): ("priyal@jecrc.edu.in", "Priyal Jain", "23BCON1889", "evening"),
    }

    student_count = 0
    for bus_idx in range(15):
        r = routes[bus_idx]
        b = buses[bus_idx]
        stops = route_stops_map[r.route_code]
        pickup_choices = stops[:-1]

        for slot in range(30):
            student_count += 1
            override = named_overrides.get((bus_idx, slot))
            if override:
                email, full_name, roll_no, batch = override
                dept = "CSE (Sec M)"
                sem = 7
            else:
                fname = FIRST_NAMES[(bus_idx * 3 + slot) % len(FIRST_NAMES)]
                lname = LAST_NAMES[(bus_idx + slot) % len(LAST_NAMES)]
                full_name = f"{fname} {lname}"
                roll_no = f"23BCON{2000 + student_count:04d}"
                email = f"student{student_count}@jecrc.edu.in"
                batch = "morning" if slot < 15 else "evening"
                dept = DEPARTMENTS[student_count % len(DEPARTMENTS)]
                sem = 7 if student_count % 2 == 0 else 5

            u = User(
                email=email,
                password_hash=student_pw_hash,
                full_name=full_name,
                phone=f"+91-9829{300000 + student_count:06d}",
                role="student",
            )
            db.session.add(u)
            db.session.flush()

            st = Student(
                user_id=u.id,
                roll_number=roll_no,
                department=dept,
                semester=sem,
                emergency_contact="+91-9829099999",
            )
            db.session.add(st)
            db.session.flush()

            pickup = pickup_choices[slot % len(pickup_choices)]
            db.session.add(StudentTransportAllocation(
                student_id=st.id,
                route_id=r.id,
                bus_id=b.id,
                pickup_stop_id=pickup.id,
                dropoff_stop_id=stops[-1].id,
                batch=batch,
                academic_year="2026-27",
                status="active",
            ))

    db.session.add(Notification(
        title="JECRC University Fleet Ready (15 Routes • Morning & Evening Batches)",
        message="Morning Batch (8:00 AM–12:50 PM) and Evening Batch (1:00 PM–6:00 PM) schedules are active across 15 AC/Non-AC buses.",
        category="announcement",
        severity="info",
        created_by=admin.id,
    ))

    db.session.commit()
    return {
        "seeded": True,
        "routes": len(routes),
        "buses": len(buses),
        "drivers": len(drivers),
        "students": student_count,
    }
