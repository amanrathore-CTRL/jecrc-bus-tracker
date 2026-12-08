# JECRC University — College Bus Tracking and Route Management System
### With Real-Time GPS Tracking and Intelligent ETA Prediction

Developed for **JECRC University, Jaipur**  
**Team:** Aman Rathore, Nidhi Sharma, Priyal Jain — **BTech CSE, 7th Semester, Section M**

---

## 1. Overview
A complete, zero-cost, full-stack web application for university bus fleet management, real-time smartphone GPS broadcasting, live OpenStreetMap/Leaflet tracking, intelligent stop-by-stop ETA prediction, and hysteresis-based route deviation detection.

### Key Capabilities
- **Three Role-Based Dashboards (Backend-Enforced RBAC + JWT):**
  - **Administrator:** Manage buses, drivers, students, routes & ordered stops (click-on-map), schedules, trips, student allocations, live fleet map, GPS simulator, announcements, CSV reports, and system thresholds.
  - **Driver:** View assigned bus/schedules, start/end trips, broadcast live smartphone GPS (`navigator.geolocation.watchPosition`), report delays/breakdowns/route changes, view trip history.
  - **Student:** Self-register, view allocated bus/route/pickup stop, track live bus location & heading on Leaflet map, inspect per-stop ETAs, receive real-time notifications, view trip history.
- **Real-Time Dual Transport:** Flask-SocketIO (`gevent` + `gevent-websocket`) with automatic REST fallback and auto-reconnection.
- **Intelligent ETA & Route Deviation:** Planar tangent-plane projection onto route polylines, Exponential Moving Average (EMA) speed smoothing, stationary/stale GPS fallbacks, and consecutive-point hysteresis to prevent false deviation alerts.
- **Built-in Demo Simulator:** Reuses the exact same backend GPS pipeline with clear `DEMO MODE` indicators and an interactive off-route deviation test toggle.

---

## 2. Project Structure
```text
jecrc-bus-tracker/
├── .env.example                 # Environment variable template
├── .python-version              # Pinned Python 3.12.16 for Render
├── Procfile                     # Gunicorn + GeventWebSocketWorker start command
├── render.yaml                  # Zero-cost Render Blueprint
├── README.md
├── backend/
│   ├── pyproject.toml
│   ├── requirements.txt
│   ├── run.py                   # Local development server (SQLite + gevent)
│   ├── wsgi.py                  # Production WSGI entrypoint
│   ├── migrations/              # Alembic database migrations
│   ├── app/
│   │   ├── config.py            # SQLite / PostgreSQL + Env config
│   │   ├── extensions.py        # SQLAlchemy, Migrate, SocketIO
│   │   ├── models.py            # 14 normalized relational tables
│   │   ├── seed.py              # Optional JECRC Jaipur demo data
│   │   ├── utils/               # JWT auth, RBAC, validators, rate limiter
│   │   ├── services/            # ETA math, deviation engine, notifications, simulator
│   │   ├── routes/              # REST API blueprints
│   │   └── sockets/             # Socket.IO auth & real-time events
│   └── tests/                   # Automated pytest unit, integration, API & WS suite
├── frontend/
│   ├── package.json
│   ├── vite.config.ts
│   └── src/
│       ├── types/
│       ├── lib/                 # API client (cold-start aware), Socket.IO client
│       ├── context/             # AuthContext
│       ├── components/          # Layout, LiveMap (Leaflet), StatusBadge, ColdStartBanner
│       └── pages/               # Role dashboards & management pages
├── scripts/
│   ├── evaluate_eta_deviation.py
│   └── verify_e2e_browsers.mjs  # Two-browser-session Playwright E2E test
└── docs/                        # Academic report, ER/UML diagrams, API & test docs, viva Q&A
```

---

## 3. Local Installation & Running (Zero Cloud Account Needed)

### Prerequisites
- Python 3.12+ (or `uv`)
- Node.js 20+ and npm

### Backend Setup & Run
```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux:        source .venv/bin/activate
pip install -r requirements.txt
flask --app run.py db upgrade
flask --app run.py seed
python run.py
```
Backend runs at `http://localhost:5000` using local SQLite (`backend/instance/jecrc_bus.db`).

### Frontend Setup & Run
```bash
cd frontend
npm install
npm run dev
```
Frontend runs at `http://localhost:5173`.

### Optional Demo Credentials (when `AUTO_SEED_DEMO=true`)
| Role | Email | Password |
| :--- | :--- | :--- |
| Administrator | `admin@jecrc.edu.in` | `Admin@123` |
| Driver 1 | `driver1@jecrc.edu.in` | `Driver@123` |
| Student (Aman) | `aman@jecrc.edu.in` | `Student@123` |

---

## 4. Running Tests & Benchmarks
```bash
# Backend automated unit, API, RBAC, Socket.IO & restart persistence tests
cd backend
pytest -v

# Quantitative ETA & Route Deviation accuracy benchmark
python ../scripts/evaluate_eta_deviation.py

# Frontend TypeScript check & production bundle build
cd ../frontend
npm run build
```

---

## 5. Documentation Index
- [Architecture & Zero-Cost Deployment Guide](docs/ARCHITECTURE_AND_DEPLOYMENT.md)
- [Database Design & Schema](docs/DATABASE_DESIGN.md)
- [REST & Socket.IO API Documentation](docs/API_DOCUMENTATION.md)
- [ER, Architecture & UML Diagrams](docs/DIAGRAMS.md)
- [Testing Documentation & Actual Results](docs/TESTING_DOCUMENTATION.md)
- [Academic Project Report](docs/PROJECT_REPORT.md)
- [Presentation Slides Outline](docs/PRESENTATION_OUTLINE.md)
- [Viva Questions & Answers](docs/VIVA_QA.md)
