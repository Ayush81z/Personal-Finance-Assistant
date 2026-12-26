import os
import sys
from pathlib import Path

from app.core.config import Settings
from pyspark.sql import SparkSession


def build_spark_session(settings: Settings) -> SparkSession:
    """Create a configured local SparkSession without touching FastAPI startup."""
    os.environ["PYSPARK_PYTHON"] = sys.executable
    os.environ["PYSPARK_DRIVER_PYTHON"] = sys.executable

    builder = (
        SparkSession.builder.appName(settings.spark_app_name)
        .master(settings.spark_master)
        .config("spark.driver.memory", settings.spark_driver_memory)
        .config("spark.sql.shuffle.partitions", str(settings.spark_shuffle_partitions))
        .config("spark.sql.session.timeZone", "UTC")
    )

    if settings.spark_event_log_enabled:
        event_log_path = Path(settings.spark_event_log_dir).resolve()
        event_log_path.mkdir(parents=True, exist_ok=True)
        if os.name != "nt" or os.environ.get("HADOOP_HOME"):
            builder = builder.config("spark.eventLog.enabled", "true").config(
                "spark.eventLog.dir", event_log_path.as_uri()
            )

    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    return spark
