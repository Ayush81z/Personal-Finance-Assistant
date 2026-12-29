#!/usr/bin/env bash
# Assemble a deployable Azure Functions app for the uploaded-document blob trigger.
# Usage: bash backend/scripts/package_azure_function.sh [output_dir]
# Then:  cd <output_dir> && func azure functionapp publish <function-app-name> --python
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
BUILD_DIR="${1:-${BACKEND_DIR}/../dist/azure-function}"

rm -rf "${BUILD_DIR}"
mkdir -p "${BUILD_DIR}"

cp -R "${BACKEND_DIR}/app" "${BUILD_DIR}/app"
cp "${BACKEND_DIR}/azure_functions/function_app.py" "${BUILD_DIR}/function_app.py"
cp "${BACKEND_DIR}/azure_functions/host.json" "${BUILD_DIR}/host.json"
cp "${BACKEND_DIR}/requirements.txt" "${BUILD_DIR}/requirements.txt"
if ! grep -q '^azure-functions' "${BUILD_DIR}/requirements.txt"; then
  printf '\nazure-functions>=1.20.0,<2.0.0\n' >> "${BUILD_DIR}/requirements.txt"
fi

find "${BUILD_DIR}" -type d -name "__pycache__" -prune -exec rm -rf {} +

echo "[function] Packaged Azure Function app at ${BUILD_DIR}"
echo "[function] Publish with: cd \"${BUILD_DIR}\" && func azure functionapp publish <function-app-name> --python"
