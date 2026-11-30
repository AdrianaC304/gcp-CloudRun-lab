#!/usr/bin/env bash
# STUDENT: deploys your store (Cloud Run service) in the student project.
#   bash impostor/deploy_store.sh <your-name>              honest store
#   bash impostor/deploy_store.sh <your-name> impostor     impostor store
# The directory URL is read from the teacher project, or set it with DIRECTORY_URL=...
set -euo pipefail
source "$(dirname "$0")/env.sh"

STUDENT="${1:?usage: deploy_store.sh <your-name> [impostor]}"
IMPOSTOR="false"
[[ "${2:-}" == "impostor" ]] && IMPOSTOR="true"
DIRECTORY_URL="${DIRECTORY_URL:-$(directory_url)}"

use_project "$STUDENT_PROJECT"

SLUG="$(echo "$STUDENT" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/-/g; s/^-+|-+$//g')"
STORE_NAME="store-${SLUG}"

gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com
if ! gcloud iam service-accounts describe "$STORE_SA" >/dev/null 2>&1; then
  gcloud iam service-accounts create run-store --display-name="impostor: store"
  sleep 10
fi
grant_project "serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" roles/cloudbuild.builds.builder

gcloud run deploy "$STORE_NAME" \
  --source="$(dirname "$0")/store" \
  --region="$REGION" \
  --service-account="$STORE_SA" \
  --set-env-vars="^|^STUDENT=${STUDENT}|IMPOSTOR=${IMPOSTOR}|DIRECTORY_URL=${DIRECTORY_URL}" \
  --no-invoker-iam-check \
  --max-instances=2 \
  --quiet

URL="$(gcloud run services describe "$STORE_NAME" --region="$REGION" --format='value(status.url)')"
echo
echo "Your store: $URL"
echo "Now register it in the directory:"
echo "  curl -X POST $DIRECTORY_URL -H 'Content-Type: application/json' \\"
echo "       -d '{\"student\": \"${STUDENT}\", \"url\": \"${URL}\"}'"
