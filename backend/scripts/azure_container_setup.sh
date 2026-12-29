#!/usr/bin/env bash
# OPTIONAL Docker/container deployment helper for Fiscally on Azure.
#
# Creates PAID Azure Container Registry + Container Apps environment/app and
# builds the backend Docker image. Requires explicit CONFIRM_PROVISION=yes and
# `az login`. Identity/permissions (Entra ID/RBAC/managed identities) are not
# configured here; registry credentials are passed as Container Apps secrets.
#
# Usage:
#   export CONFIRM_PROVISION=yes
#   export RESOURCE_GROUP=fiscally-rg
#   export LOCATION=centralindia
#   export CONTAINER_APP_NAME=fiscally-api-container
#   export ACR_NAME=fiscallyacr<unique>
#   export IMAGE_TAG=latest
#   export AZURE_DATABASE_URL='postgresql+psycopg://...'
#   export SUPABASE_DATABASE_URL='postgresql+psycopg://...'
#   export JWT_SECRET_KEY='<at-least-32-random-chars>'
#   export GROQ_API_KEY='<groq-key>'
#   export AZURE_STORAGE_CONNECTION_STRING='...'
#   export CORS_ORIGINS='["https://<static-app>.azurestaticapps.net"]'
#   bash backend/scripts/azure_container_setup.sh
set -euo pipefail

if [[ "${CONFIRM_PROVISION:-}" != "yes" ]]; then
  echo "Refusing to provision resources. Set CONFIRM_PROVISION=yes only after explicit approval." >&2
  exit 1
fi

for var in RESOURCE_GROUP LOCATION CONTAINER_APP_NAME ACR_NAME AZURE_DATABASE_URL JWT_SECRET_KEY AZURE_STORAGE_CONNECTION_STRING; do
  if [[ -z "${!var:-}" ]]; then
    echo "Missing required environment variable: ${var}" >&2
    exit 1
  fi
done

SUPABASE_DATABASE_URL="${SUPABASE_DATABASE_URL:-${DATABASE_URL:-}}"
if [[ -z "${SUPABASE_DATABASE_URL}" ]]; then
  echo "Missing required environment variable: SUPABASE_DATABASE_URL" >&2
  exit 1
fi
if [[ "${AZURE_DATABASE_URL}" == "${SUPABASE_DATABASE_URL}" ]]; then
  echo "AZURE_DATABASE_URL and SUPABASE_DATABASE_URL must point to different databases." >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
IMAGE_TAG="${IMAGE_TAG:-latest}"
CONTAINER_ENV_NAME="${CONTAINER_ENV_NAME:-${CONTAINER_APP_NAME}-env}"
LOG_WORKSPACE_NAME="${LOG_WORKSPACE_NAME:-${CONTAINER_APP_NAME}-logs}"
APP_INSIGHTS_NAME="${APP_INSIGHTS_NAME:-${CONTAINER_APP_NAME}-appinsights}"
AZURE_KEY_VAULT_NAME="${AZURE_KEY_VAULT_NAME:-$(printf '%s' "${CONTAINER_APP_NAME}kv" | tr -cd '[:alnum:]-' | cut -c1-24)}"
AZURE_MONTHLY_BUDGET="${AZURE_MONTHLY_BUDGET:-50}"
AZURE_BUDGET_ALERT_EMAIL="${AZURE_BUDGET_ALERT_EMAIL:-}"
OCR_ENABLED="${OCR_ENABLED:-false}"
CORS_ORIGINS="${CORS_ORIGINS:-[\"https://localhost\"]}"
AZURE_STORAGE_CONTAINER="${AZURE_STORAGE_CONTAINER:-fiscally-documents}"

az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" --output none

az acr create \
  --resource-group "${RESOURCE_GROUP}" \
  --name "${ACR_NAME}" \
  --sku Basic \
  --location "${LOCATION}" \
  --output none

echo "[container] Building backend image ${ACR_NAME}.azurecr.io/fiscally-backend:${IMAGE_TAG}"
az acr build \
  --registry "${ACR_NAME}" \
  --image "fiscally-backend:${IMAGE_TAG}" \
  --file "${BACKEND_DIR}/Dockerfile" \
  "${BACKEND_DIR}"

az monitor log-analytics workspace create \
  --resource-group "${RESOURCE_GROUP}" \
  --workspace-name "${LOG_WORKSPACE_NAME}" \
  --location "${LOCATION}" \
  --output none
LOG_WORKSPACE_ID="$(az monitor log-analytics workspace show \
  --resource-group "${RESOURCE_GROUP}" \
  --workspace-name "${LOG_WORKSPACE_NAME}" \
  --query id --output tsv)"
APPLICATIONINSIGHTS_CONNECTION_STRING="$(az monitor app-insights component create \
  --app "${APP_INSIGHTS_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --workspace "${LOG_WORKSPACE_ID}" \
  --application-type web \
  --query connectionString --output tsv)"

echo "[container] Creating Key Vault=${AZURE_KEY_VAULT_NAME}"
az keyvault create \
  --name "${AZURE_KEY_VAULT_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --output none
az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name azure-database-url --value "${AZURE_DATABASE_URL}" --output none
az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name supabase-database-url --value "${SUPABASE_DATABASE_URL}" --output none
az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name jwt-secret-key --value "${JWT_SECRET_KEY}" --output none
az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name azure-storage-connection-string --value "${AZURE_STORAGE_CONNECTION_STRING}" --output none
az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name applicationinsights-connection-string --value "${APPLICATIONINSIGHTS_CONNECTION_STRING}" --output none
if [[ -n "${GROQ_API_KEY:-}" ]]; then
  az keyvault secret set --vault-name "${AZURE_KEY_VAULT_NAME}" --name groq-api-key --value "${GROQ_API_KEY}" --output none
fi

az containerapp env create \
  --name "${CONTAINER_ENV_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --location "${LOCATION}" \
  --output none

ACR_USERNAME="$(az acr credential show --name "${ACR_NAME}" --query username --output tsv)"
ACR_PASSWORD="$(az acr credential show --name "${ACR_NAME}" --query 'passwords[0].value' --output tsv)"

SECRETS=(
  "azure-database-url=${AZURE_DATABASE_URL}"
  "supabase-database-url=${SUPABASE_DATABASE_URL}"
  "jwt-secret-key=${JWT_SECRET_KEY}"
  "azure-storage-connection-string=${AZURE_STORAGE_CONNECTION_STRING}"
  "applicationinsights-connection-string=${APPLICATIONINSIGHTS_CONNECTION_STRING}"
)
ENV_VARS=(
  "APP_ENV=production"
  "LOG_LEVEL=INFO"
  "DB_SSL_MODE=require"
  "DB_CONNECT_TIMEOUT_SECONDS=5"
  "DB_PRIMARY_FAILURE_COOLDOWN_SECONDS=30"
  "AUTH_COOKIE_SECURE=true"
  "CORS_ORIGINS=${CORS_ORIGINS}"
  "STORAGE_PROVIDER=azure_blob"
  "AZURE_STORAGE_CONTAINER=${AZURE_STORAGE_CONTAINER}"
  "AZURE_KEY_VAULT_NAME=${AZURE_KEY_VAULT_NAME}"
  "OCR_ENABLED=${OCR_ENABLED}"
  "PORT=8000"
  "WEBSITES_PORT=8000"
  "AZURE_DATABASE_URL=secretref:azure-database-url"
  "SUPABASE_DATABASE_URL=secretref:supabase-database-url"
  "JWT_SECRET_KEY=secretref:jwt-secret-key"
  "AZURE_STORAGE_CONNECTION_STRING=secretref:azure-storage-connection-string"
  "APPLICATIONINSIGHTS_CONNECTION_STRING=secretref:applicationinsights-connection-string"
)
if [[ -n "${GROQ_API_KEY:-}" ]]; then
  SECRETS+=("groq-api-key=${GROQ_API_KEY}")
  ENV_VARS+=("GROQ_API_KEY=secretref:groq-api-key")
fi
if [[ -n "${GROQ_MODEL_PREFERENCES:-}" ]]; then
  ENV_VARS+=("GROQ_MODEL_PREFERENCES=${GROQ_MODEL_PREFERENCES}")
fi

SECRET_ARGS=()
for secret in "${SECRETS[@]}"; do
  SECRET_ARGS+=("${secret}")
done
ENV_ARGS=()
for variable in "${ENV_VARS[@]}"; do
  ENV_ARGS+=("${variable}")
done

az containerapp create \
  --name "${CONTAINER_APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --environment "${CONTAINER_ENV_NAME}" \
  --image "${ACR_NAME}.azurecr.io/fiscally-backend:${IMAGE_TAG}" \
  --registry-server "${ACR_NAME}.azurecr.io" \
  --registry-username "${ACR_USERNAME}" \
  --registry-password "${ACR_PASSWORD}" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 2 \
  --secrets "${SECRET_ARGS[@]}" \
  --env-vars "${ENV_ARGS[@]}" \
  --output none

# --- Cost Management monthly budget + alerts ---
BUDGET_START_DATE="${AZURE_BUDGET_START_DATE:-$(date -u +%Y-%m-01T00:00:00Z)}"
BUDGET_END_DATE="${AZURE_BUDGET_END_DATE:-2031-01-01T00:00:00Z}"
az deployment group create \
  --resource-group "${RESOURCE_GROUP}" \
  --template-file "${SCRIPT_DIR}/azure_cost_budget.json" \
  --parameters \
    budgetName="${CONTAINER_APP_NAME}-monthly-budget" \
    amount="${AZURE_MONTHLY_BUDGET}" \
    startDate="${BUDGET_START_DATE}" \
    endDate="${BUDGET_END_DATE}" \
    alertEmail="${AZURE_BUDGET_ALERT_EMAIL}" \
  --output none

echo "[container] Container App URL: https://$(az containerapp show \
  --name "${CONTAINER_APP_NAME}" \
  --resource-group "${RESOURCE_GROUP}" \
  --query properties.configuration.ingress.fqdn --output tsv)"
echo "[container] Key Vault: ${AZURE_KEY_VAULT_NAME}"
echo "[container] Application Insights: ${APP_INSIGHTS_NAME}"
