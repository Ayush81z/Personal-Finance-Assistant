#!/usr/bin/env bash
# OPTIONAL provisioning helper for Fiscally on Azure.
#
# This script creates PAID Azure resources (App Service Plan) and a Static Web
# App. Do NOT run it without explicit approval. Development rules prohibit
# provisioning paid Azure resources automatically.
#
# Usage (only after explicit approval and after `az login`):
#   export CONFIRM_PROVISION=yes
#   export RESOURCE_GROUP=fiscally-rg
#   export LOCATION=centralindia
#   export APP_NAME=fiscally-api-<unique>
#   export PLAN_NAME=fiscally-plan
#   export STATIC_APP_NAME=fiscally-web-<unique>
#   export DATABASE_URL='postgresql+psycopg://...'
#   export JWT_SECRET_KEY='<at-least-32-random-chars>'
#   export GROQ_API_KEY='<groq-key>'
#   export CORS_ORIGINS='["https://<static-app>.azurestaticapps.net"]'
#   bash backend/scripts/azure_setup.sh
#
# Secrets are sent to App Service application settings, which are encrypted at
# rest by Azure and injected as environment variables. They are never printed
# by this script and must not be committed or placed in frontend build vars.
set -euo pipefail

if [[ "${CONFIRM_PROVISION:-}" != "yes" ]]; then
  echo "Refusing to provision resources. Set CONFIRM_PROVISION=yes only after explicit approval." >&2
  exit 1
fi

for var in RESOURCE_GROUP LOCATION APP_NAME DATABASE_URL JWT_SECRET_KEY; do
  if [[ -z "${!var:-}" ]]; then
    echo "Missing required environment variable: ${var}" >&2
    exit 1
  fi
done

APP_NAME="${APP_NAME}"
PLAN_NAME="${PLAN_NAME:-fiscally-plan}"
STATIC_APP_NAME="${STATIC_APP_NAME:-${APP_NAME}-web}"
CORS_ORIGINS="${CORS_ORIGINS:-[\"https://${STATIC_APP_NAME}.azurestaticapps.net\"]}"
SKU="${APP_SERVICE_SKU:-B1}"

echo "[azure] Using resource group=${RESOURCE_GROUP} location=${LOCATION}"
echo "[azure] App Service plan SKU=${SKU} (paid resource; requires approval)"

az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" --output none

az appservice plan create \
  --name "${PLAN_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --is-linux \
  --sku "${SKU}" \
  --output none

az webapp create \
  --name "${APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --plan "${PLAN_NAME}" \
  --runtime "PYTHON:3.11" \
  --output none

# Build dependencies remotely on deploy, use persistent /home for uploaded files,
# and force production security validation in Settings.
APP_SETTINGS=(
  "SCM_DO_BUILD_DURING_DEPLOYMENT=true"
  "WEBSITES_PORT=8000"
  "APP_ENV=production"
  "LOG_LEVEL=INFO"
  "DB_SSL_MODE=require"
  "AUTH_COOKIE_SECURE=true"
  "CORS_ORIGINS=${CORS_ORIGINS}"
  "DATABASE_URL=${DATABASE_URL}"
  "JWT_SECRET_KEY=${JWT_SECRET_KEY}"
  "STORAGE_PROVIDER=local"
  "LOCAL_STORAGE_ROOT=/home/site/storage"
)
if [[ -n "${GROQ_API_KEY:-}" ]]; then
  APP_SETTINGS+=("GROQ_API_KEY=${GROQ_API_KEY}")
fi
if [[ -n "${GROQ_MODEL_PREFERENCES:-}" ]]; then
  APP_SETTINGS+=("GROQ_MODEL_PREFERENCES=${GROQ_MODEL_PREFERENCES}")
fi
if [[ -n "${OCR_ENABLED:-}" ]]; then
  APP_SETTINGS+=("OCR_ENABLED=${OCR_ENABLED}")
fi

az webapp config appsettings set \
  --name "${APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --settings "${APP_SETTINGS[@]}" \
  --output none

az webapp config set \
  --name "${APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --startup-file "bash scripts/azure_start.sh" \
  --always-on true \
  --min-tls-version 1.2 \
  --ftps-state Disabled \
  --output none

az webapp update \
  --name "${APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --https-only true \
  --output none

az webapp log config \
  --name "${APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --application-logging filesystem \
  --level information \
  --detailed-error-messages true \
  --failed-request-tracing true \
  --output none

az staticwebapp create \
  --name "${STATIC_APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --sku Free \
  --output none

echo "[azure] Backend URL: https://${APP_NAME}.azurewebsites.net"
echo "[azure] Frontend URL: https://${STATIC_APP_NAME}.azurestaticapps.net"
echo "[azure] Next steps:"
echo "  1. Configure GitHub secrets/variables listed in docs/azure-deployment.md."
echo "  2. Add the backend publish profile XML as AZURE_WEBAPP_PUBLISH_PROFILE."
echo "  3. Add the Static Web App deployment token as AZURE_STATIC_WEB_APPS_API_TOKEN."
echo "  4. Set repository variable DEPLOY_ENABLED=true and push to main."
