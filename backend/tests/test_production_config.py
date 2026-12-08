from __future__ import annotations

import pytest

from app.config import ProductionConfig, normalize_database_url


def test_database_url_normalization():
    assert normalize_database_url("postgres://u:p@host/db?sslmode=require").startswith("postgresql+psycopg://u:p@host/db")
    assert normalize_database_url("postgresql://u:p@host/db").startswith("postgresql+psycopg://u:p@host/db")
    assert normalize_database_url("").startswith("sqlite:///")


def test_production_config_rejects_weak_secrets(monkeypatch):
    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "dev-insecure-secret-key-change-me")
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "short")
    with pytest.raises(RuntimeError):
        ProductionConfig.validate()

    monkeypatch.setattr(ProductionConfig, "SECRET_KEY", "a-very-strong-production-secret-123456")
    monkeypatch.setattr(ProductionConfig, "JWT_SECRET_KEY", "another-very-strong-jwt-secret-7890")
    ProductionConfig.validate()
