FROM eclipse-temurin:21-jre-jammy AS java21
FROM apache/airflow:3.0.1-python3.11

USER root
COPY --from=java21 /opt/java/openjdk /opt/java/openjdk
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    tesseract-ocr-eng \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/fiscally/venv \
    && chown -R airflow:0 /opt/fiscally

ENV JAVA_HOME=/opt/java/openjdk
ENV PATH="${JAVA_HOME}/bin:${PATH}"

USER airflow
COPY backend/requirements.txt /tmp/backend-requirements.txt
RUN pip install --no-cache-dir pytesseract==0.3.13 \
    && python -m venv /opt/fiscally/venv \
    && /opt/fiscally/venv/bin/pip install --no-cache-dir -r /tmp/backend-requirements.txt
