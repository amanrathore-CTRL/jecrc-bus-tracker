import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent

# Load root .env first, then backend/.env if present
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env")


def normalize_database_url(raw_url: str | None) -> str:
    """Normalize PostgreSQL URLs for SQLAlchemy + psycopg3 and fallback to local SQLite."""
    if not raw_url or not raw_url.strip():
        instance_dir = BASE_DIR / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        db_path = (instance_dir / "jecrc_bus.db").as_posix()
        return f"sqlite:///{db_path}"

    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://") and "+psycopg" not in url:
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def parse_cors_origins(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return ["http://localhost:5173", "http://127.0.0.1:5173"]
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-insecure-secret-key-change-me-32chars"
    JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY") or "dev-insecure-jwt-key-change-me-32chars"
    JWT_EXPIRES_HOURS = int(os.environ.get("JWT_EXPIRES_HOURS", "24"))

    SQLALCHEMY_DATABASE_URI = normalize_database_url(os.environ.get("DATABASE_URL"))
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
    }

    CORS_ORIGINS = parse_cors_origins(os.environ.get("CORS_ORIGINS"))
    SOCKETIO_ASYNC_MODE = os.environ.get("SOCKETIO_ASYNC_MODE", "gevent")
    AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "true").lower() in ("1", "true", "yes")

    DEVIATION_THRESHOLD_M = float(os.environ.get("DEVIATION_THRESHOLD_M", "150"))
    DEVIATION_CONSECUTIVE_POINTS = int(os.environ.get("DEVIATION_CONSECUTIVE_POINTS", "2"))
    STALE_GPS_TIMEOUT_SEC = int(os.environ.get("STALE_GPS_TIMEOUT_SEC", "45"))
    DEFAULT_AVG_SPEED_KMH = float(os.environ.get("DEFAULT_AVG_SPEED_KMH", "30"))
    MIN_MOVING_SPEED_KMH = float(os.environ.get("MIN_MOVING_SPEED_KMH", "3"))


class DevelopmentConfig(BaseConfig):
    DEBUG = True


class TestingConfig(BaseConfig):
    TESTING = True
    DEBUG = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SOCKETIO_ASYNC_MODE = "threading"
    AUTO_SEED_DEMO = False
    SECRET_KEY = "test-secret-key-with-at-least-32-bytes-len"
    JWT_SECRET_KEY = "test-jwt-secret-key-with-at-least-32-bytes"


class ProductionConfig(BaseConfig):
    DEBUG = False
    AUTO_SEED_DEMO = os.environ.get("AUTO_SEED_DEMO", "false").lower() in ("1", "true", "yes")

    @classmethod
    def validate(cls) -> None:
        if cls.SECRET_KEY.startswith("dev-insecure") or len(cls.SECRET_KEY) < 16:
            raise RuntimeError("Production requires a strong SECRET_KEY (>= 16 chars).")
        if cls.JWT_SECRET_KEY.startswith("dev-insecure") or len(cls.JWT_SECRET_KEY) < 16:
            raise RuntimeError("Production requires a strong JWT_SECRET_KEY (>= 16 chars).")


CONFIG_MAP = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}
