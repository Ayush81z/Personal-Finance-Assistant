import os
import sys
import threading

from app.core.config import Settings
from pyspark.sql import SparkSession

_spark_lock = threading.Lock()
_cached_spark: SparkSession | None = None


def build_spark_session(settings: Settings, *, enable_ui: bool = True) -> SparkSession:
    """Create a configured local SparkSession (with optional Web UI)."""
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    builder = (
        SparkSession.builder.appName(settings.spark_app_name)
        .master(settings.spark_master)
        .config("spark.driver.host", "127.0.0.1")
        .config("spark.driver.bindAddress", "127.0.0.1")
        .config("spark.driver.memory", settings.spark_driver_memory)
        .config("spark.sql.shuffle.partitions", str(settings.spark_shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "true" if enable_ui else "false")
    )
    if enable_ui:
        builder = builder.config("spark.ui.port", str(settings.spark_ui_port))

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark


def get_shared_spark_session(settings: Settings) -> SparkSession:
    """Return a warm reusable local SparkSession to avoid JVM startup on every click."""
    global _cached_spark
    with _spark_lock:
        if _cached_spark is None or _cached_spark.sparkContext._jsc is None:  # noqa: SLF001
            _cached_spark = build_spark_session(settings, enable_ui=False)
        return _cached_spark
