import logging


def pytest_unconfigure(config) -> None:
    """Stop any cached SparkSession and silence py4j shutdown logging after stream teardown."""
    try:
        from app.modules.etl import spark_session

        cached = getattr(spark_session, "_cached_spark", None)
        if cached is not None:
            cached.stop()
            spark_session._cached_spark = None
    except Exception:
        pass

    for name in ("py4j", "py4j.clientserver", "py4j.java_gateway"):
        logger = logging.getLogger(name)
        logger.handlers.clear()
        logger.propagate = False
        logger.disabled = True
