#!/usr/bin/env bash
# OPTIONAL provisioning helper for Fiscally on Azure.
#
# Creates PAID Azure resources (App Service Plan, PostgreSQL storage account,
# Log Analytics/Application Insights, Key Vault). Do NOT run without explicit
# approval. Development rules prohibit provisioning paid resources automatically.
# Identity/permissions (Entra ID, RBAC, managed identities) are intentionally
# NOT configured by this script.
#
# Usage (only after explicit approval and after `az login`):
#   export CONFIRM_PROVISION=yes
#   export RESOURCE_GROUP=fiscally-rg
#   export LOCATION=centralindia
#   export APP_NAME=fiscally-api-<unique>
#   export PLAN_NAME=fiscally-plan
#   export STATIC_APP_NAME=fiscally-web-<unique>
#   export AZURE_DATABASE_URL='postgresql+psycopg://...'
#   export SUPABASE_DATABASE_URL='postgresql+psycopg://...'
#   export JWT_SECRET_KEY='<at-least-32-random-chars>'
#   export GROQ_API_KEY='<groq-key>'
#   export CORS_ORIGINS='["https://<static-app>.azurestaticapps.net"]'
#   bash backend/scripts/azure_setup.sh
#
# Secrets are stored in Key Vault and injected as App Service application
# settings (encrypted at rest by Azure). They are never printed by this script
# and must not be committed or placed in frontend build vars.
set -euo pipefail

if [[ "${CONFIRM_PROVISION:-}" != "yes" ]]; then
  echo "Refusing to provision resources. Set CONFIRM_PROVISION=yes only after explicit approval." >&2
  exit 1
fi

for var in RESOURCE_GROUP LOCATION APP_NAME AZURE_DATABASE_URL JWT_SECRET_KEY; do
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
APP_NAME="${APP_NAME}"
PLAN_NAME="${PLAN_NAME:-fiscally-plan}"
STATIC_APP_NAME="${STATIC_APP_NAME:-${APP_NAME}-web}"
CORS_ORIGINS="${CORS_ORIGINS:-[\"https://${STATIC_APP_NAME}.azurestaticapps.net\"]}"
SKU="${APP_SERVICE_SKU:-B1}"
OCR_ENABLED="${OCR_ENABLED:-false}"
AZURE_STORAGE_CONTAINER="${AZURE_STORAGE_CONTAINER:-fiscally-documents}"
AZURE_STORAGE_PREFIX="${AZURE_STORAGE_PREFIX:-}"
AZURE_KEY_VAULT_NAME="${AZURE_KEY_VAULT_NAME:-$(printf '%s' "${APP_NAME}kv" | tr -cd '[:alnum:]-' | cut -c1-24)}"
LOG_WORKSPACE_NAME="${LOG_WORKSPACE_NAME:-${APP_NAME}-logs}"
APP_INSIGHTS_NAME="${APP_INSIGHTS_NAME:-${APP_NAME}-appinsights}"
AZURE_MONTHLY_BUDGET="${AZURE_MONTHLY_BUDGET:-50}"
AZURE_BUDGET_ALERT_EMAIL="${AZURE_BUDGET_ALERT_EMAIL:-}"

echo "[azure] Using resource group=${RESOURCE_GROUP} location=${LOCATION}"
echo "[azure] App Service plan SKU=${SKU} (paid resource; requires approval)"

az group create --name "${RESOURCE_GROUP}" --location "${LOCATION}" --output none

# --- Azure Blob Storage for uploaded documents (S3 equivalent) ---
if [[ -z "${AZURE_STORAGE_CONNECTION_STRING:-}" ]]; then
  STORAGE_ACCOUNT_NAME="${AZURE_STORAGE_ACCOUNT_NAME:-$(printf '%s' "fiscally${APP_NAME}" | tr -cd '[:lower:][:digit:]' | cut -c1-24)}"
  if [[ ${#STORAGE_ACCOUNT_NAME} -lt 3 ]]; then
    STORAGE_ACCOUNT_NAME="fiscally$(date -u +%s | tail -c 9)"
  fi
  echo "[azure] Creating StorageV2 account=${STORAGE_ACCOUNT_NAME} (private container)"
  az storage account create \
    --name "${STORAGE_ACCOUNT_NAME}" \
    --resource-group "${RESOURCE_GROUP}" \
    --location "${LOCATION}" \
    --sku Standard_LRS \
    --kind StorageV2 \
    --min-tls-version TLS1_2 \
    --allow-blob-public-access false \
    --output none
  AZURE_STORAGE_CONNECTION_STRING="$(az storage account show-connection-string \
    --name "${STORAGE_ACCOUNT_NAME}" \
    --resource-group "${RESOURCE_GROUP}" \
    --output tsv)"
fi
az storage container create \
  --name "${AZURE_STORAGE_CONTAINER}" \
  --connection-string "${AZURE_STORAGE_CONNECTION_STRING}" \
  --public-access off \
  --output none

# --- Log Analytics + Application Insights (CloudWatch equivalent) ---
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

# --- Azure Key Vault for application secrets ---
echo "[azure] Creating Key Vault=${AZURE_KEY_VAULT_NAME}"
az keyvault show --name "${AZURE_KEY_VAULT_NAME}" --resource-group "${RESOURCE_GROUP}" --output none 2>/dev/null || az keyvault create \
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

# Build dependencies remotely on deploy, force production security validation,
# and configure Azure-primary/Supabase-fallback PostgreSQL plus Blob storage.
APP_SETTINGS=(
  "SCM_DO_BUILD_DURING_DEPLOYMENT=true"
  "WEBSITES_PORT=8000"
  "APP_ENV=production"
  "LOG_LEVEL=INFO"
  "DB_SSL_MODE=require"
  "DB_CONNECT_TIMEOUT_SECONDS=5"
  "DB_PRIMARY_FAILURE_COOLDOWN_SECONDS=30"
  "AUTH_COOKIE_SECURE=true"
  "CORS_ORIGINS=${CORS_ORIGINS}"
  "AZURE_DATABASE_URL=${AZURE_DATABASE_URL}"
  "SUPABASE_DATABASE_URL=${SUPABASE_DATABASE_URL}"
  "JWT_SECRET_KEY=${JWT_SECRET_KEY}"
  "STORAGE_PROVIDER=azure_blob"
  "AZURE_STORAGE_CONNECTION_STRING=${AZURE_STORAGE_CONNECTION_STRING}"
  "AZURE_STORAGE_CONTAINER=${AZURE_STORAGE_CONTAINER}"
  "AZURE_STORAGE_PREFIX=${AZURE_STORAGE_PREFIX}"
  "APPLICATIONINSIGHTS_CONNECTION_STRING=${APPLICATIONINSIGHTS_CONNECTION_STRING}"
  "AZURE_KEY_VAULT_NAME=${AZURE_KEY_VAULT_NAME}"
  "OCR_ENABLED=${OCR_ENABLED}"
)
if [[ -n "${GROQ_API_KEY:-}" ]]; then
  APP_SETTINGS+=("GROQ_API_KEY=${GROQ_API_KEY}")
fi
if [[ -n "${GROQ_MODEL_PREFERENCES:-}" ]]; then
  APP_SETTINGS+=("GROQ_MODEL_PREFERENCES=${GROQ_MODEL_PREFERENCES}")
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

# --- Cost Management monthly budget + alerts (Cost Explorer equivalent) ---
BUDGET_START_DATE="${AZURE_BUDGET_START_DATE:-$(date -u +%Y-%m-01T00:00:00Z)}"
BUDGET_END_DATE="${AZURE_BUDGET_END_DATE:-2031-01-01T00:00:00Z}"
az deployment group create \
  --resource-group "${RESOURCE_GROUP}" \
  --template-file "${SCRIPT_DIR}/azure_cost_budget.json" \
  --parameters \
    budgetName="${APP_NAME}-monthly-budget" \
    amount="${AZURE_MONTHLY_BUDGET}" \
    startDate="${BUDGET_START_DATE}" \
    endDate="${BUDGET_END_DATE}" \
    alertEmail="${AZURE_BUDGET_ALERT_EMAIL}" \
  --output none

echo "[azure] Backend URL: https://${APP_NAME}.azurewebsites.net"
echo "[azure] Frontend URL: https://${STATIC_APP_NAME}.azurestaticapps.net"
echo "[azure] Key Vault: ${AZURE_KEY_VAULT_NAME}"
echo "[azure] Application Insights: ${APP_INSIGHTS_NAME}"
echo "[azure] Next steps:"
echo "  1. Configure GitHub secrets/variables listed in docs/azure-deployment.md."
echo "  2. Add the backend publish profile XML as AZURE_WEBAPP_PUBLISH_PROFILE."
echo "  3. Add the Static Web App deployment token as AZURE_STATIC_WEB_APPS_API_TOKEN."
echo "  4. Set repository variable DEPLOY_ENABLED=true and push to main."
echo "  5. Deploy the optional Azure Functions blob trigger using backend/scripts/package_azure_function.sh."
