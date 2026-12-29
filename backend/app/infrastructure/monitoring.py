"""Optional Azure Monitor / Application Insights integration.

When ``APPLICATIONINSIGHTS_CONNECTION_STRING`` is configured, the Azure Monitor
OpenTelemetry distro exports request traces, exceptions, and logs. Without the
connection string (local development/tests), logging remains stdout-only as
before. The connection string is never logged or returned to clients.
"""

from __future__ import annotations

from typing import Any

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)
_configured_connection_string: str | None = None


def configure_monitoring(settings: Settings) -> bool:
    """Configure Azure Monitor export when configured; returns True if enabled.

    Idempotent per process: repeated calls with the same connection string do
    not re-register OpenTelemetry exporters.
    """
    global _configured_connection_string
    connection_string = settings.applicationinsights_connection_string
    if not connection_string:
        return False
    if _configured_connection_string == connection_string:
        return True
    try:
        from azure.monitor.opentelemetry import configure_azure_monitor
    except ImportError:
        logger.warning(
            "APPLICATIONINSIGHTS_CONNECTION_STRING is set but "
            "azure-monitor-opentelemetry is not installed; Azure Monitor export disabled."
        )
        return False

    configure_azure_monitor(connection_string=connection_string)
    _configured_connection_string = connection_string
    logger.info("Azure Monitor / Application Insights telemetry enabled.")
    return True


def monitoring_status(settings: Settings) -> dict[str, Any]:
    """Return non-secret monitoring state for diagnostics."""
    return {
        "azure_monitor_configured": bool(settings.applicationinsights_connection_string),
    }


__all__ = ["configure_monitoring", "monitoring_status"]
