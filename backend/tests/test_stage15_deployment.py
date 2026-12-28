"""Stage 15 - Azure deployment and CI/CD configuration tests.

These tests validate production safety settings and the checked-in deployment
artifacts without provisioning any paid Azure resources.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.core.config import Settings

ROOT = Path(__file__).resolve().parents[2]


def test_production_settings_require_jwt_and_secure_cookie(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("AUTH_COOKIE_SECURE", raising=False)
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="",
            JWT_SECRET_KEY="short",
            AUTH_COOKIE_SECURE=True,
        )
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="",
            JWT_SECRET_KEY="x" * 48,
            AUTH_COOKIE_SECURE=False,
        )
    with pytest.raises(ValidationError):
        Settings(
            APP_ENV="production",
            DATABASE_URL="",
            JWT_SECRET_KEY="x" * 48,
            AUTH_COOKIE_SECURE=True,
            CORS_ORIGINS=["*"],
        )


def test_valid_production_settings_and_cors_normalisation(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.delenv("AUTH_COOKIE_SECURE", raising=False)
    settings = Settings(
        APP_ENV="production",
        DATABASE_URL="postgresql://user:pass@db.example.com:5432/postgres?sslmode=require",
        JWT_SECRET_KEY="x" * 48,
        AUTH_COOKIE_SECURE=True,
        CORS_ORIGINS=["https://fiscally-web.azurestaticapps.net/"],
        GROQ_API_KEY="test-only-not-a-real-key",
        GROQ_MODEL_PREFERENCES=["model-a", "model-b"],
    )
    assert settings.database_url == (
        "postgresql+psycopg://user:pass@db.example.com:5432/postgres?sslmode=require"
    )
    assert settings.cors_origins == ["https://fiscally-web.azurestaticapps.net"]
    assert settings.groq_api_key == "test-only-not-a-real-key"


def test_deployment_artifacts_present():
    expected = [
        ROOT / "backend/scripts/azure_start.sh",
        ROOT / "backend/scripts/azure_setup.sh",
        ROOT / "backend/.env.production.example",
        ROOT / "frontend/.env.production.example",
        ROOT / "frontend/public/staticwebapp.config.json",
        ROOT / ".github/workflows/ci-cd.yml",
        ROOT / "docs/azure-deployment.md",
    ]
    for path in expected:
        assert path.is_file(), f"Missing deployment artifact: {path}"


def test_startup_runs_migrations_before_uvicorn():
    script = (ROOT / "backend/scripts/azure_start.sh").read_text(encoding="utf-8")
    assert "python -m alembic upgrade head" in script
    assert "uvicorn app.main:app" in script
    assert "--proxy-headers" in script
    assert script.index("alembic upgrade head") < script.index("uvicorn app.main:app")


def test_provisioning_script_is_guarded_and_hardened():
    script = (ROOT / "backend/scripts/azure_setup.sh").read_text(encoding="utf-8")
    assert 'CONFIRM_PROVISION:-' in script
    assert "Refusing to provision resources" in script
    # Secrets must be injected as app settings, never echoed verbatim.
    assert "JWT_SECRET_KEY=${JWT_SECRET_KEY}" in script
    assert "GROQ_API_KEY=${GROQ_API_KEY}" in script
    assert "--https-only true" in script
    assert "--min-tls-version 1.2" in script
    assert "--ftps-state Disabled" in script
    assert "--application-logging" in script


def test_workflow_tests_and_gates_deployment():
    workflow = (ROOT / ".github/workflows/ci-cd.yml").read_text(encoding="utf-8")
    assert "python-version: \"3.11\"" in workflow
    assert "python -m pytest -q" in workflow
    assert "npm test" in workflow
    assert "npm run build" in workflow
    assert "vars.DEPLOY_ENABLED == 'true'" in workflow
    assert "azure/webapps-deploy@v3" in workflow
    assert "Azure/static-web-apps-deploy@v1" in workflow
    assert "/api/v1/health" in workflow
    assert "/api/v1/ready" in workflow
    assert "AZURE_WEBAPP_PUBLISH_PROFILE" in workflow
    assert "AZURE_STATIC_WEB_APPS_API_TOKEN" in workflow
    # CI never consumes or embeds the Groq key; the test job sets it to an empty
    # string so the suite exercises the disabled-assistant path.
    assert "secrets.GROQ_API_KEY" not in workflow
    assert not re.search(r"gsk_[A-Za-z0-9]{20,}", workflow)
    assert 'GROQ_API_KEY: ""' in workflow


def test_frontend_config_exposes_only_public_api_url():
    env_example = (ROOT / "frontend/.env.production.example").read_text(encoding="utf-8")
    assignments = [
        line.strip()
        for line in env_example.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert assignments == ["VITE_API_BASE_URL=https://<backend-app-name>.azurewebsites.net/api/v1"]

    frontend_env_files = list((ROOT / "frontend").glob(".env*"))
    for env_file in frontend_env_files:
        text = env_file.read_text(encoding="utf-8")
        assert "GROQ_API_KEY" not in text
        assert "JWT_SECRET_KEY" not in text
        assert "DATABASE_URL" not in text

    # No browser source may reference server-side secret names or Vite-exposed secrets.
    for source in (ROOT / "frontend/src").rglob("*"):
        if source.suffix not in {".ts", ".tsx", ".js", ".jsx"}:
            continue
        text = source.read_text(encoding="utf-8")
        assert not re.search(r"VITE_[A-Z0-9_]*(SECRET|GROQ|DATABASE)", text), source
        assert not re.search(r"gsk_[A-Za-z0-9]{20,}", text), source


def test_staticwebapp_config_spa_fallback_and_headers():
    config = json.loads(
        (ROOT / "frontend/public/staticwebapp.config.json").read_text(encoding="utf-8")
    )
    assert config["navigationFallback"]["rewrite"] == "/index.html"
    headers = config["globalHeaders"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert "Referrer-Policy" in headers
    assert "Permissions-Policy" in headers


def test_production_env_example_has_required_hardening():
    text = (ROOT / "backend/.env.production.example").read_text(encoding="utf-8")
    for required in (
        "APP_ENV=production",
        "AUTH_COOKIE_SECURE=true",
        "DB_SSL_MODE=require",
        "sslmode=require",
        "STORAGE_PROVIDER=local",
        "LOCAL_STORAGE_ROOT=/home/site/storage",
        "GROQ_API_KEY=<groq-api-key>",
        "GROQ_MODEL_PREFERENCES=",
        "OCR_ENABLED=false",
    ):
        assert required in text
    assert not re.search(r"gsk_[A-Za-z0-9]{20,}", text)
