#!/usr/bin/env bash
# TEACHER: deploys the central directory (Cloud Run function, HTTP trigger).
set -euo pipefail
source "$(dirname "$0")/env.sh"
use_project "$TEACHER_PROJECT"

TOKEN_FILE="$(dirname "$0")/.teacher_token"
[[ -f "$TOKEN_FILE" ]] || openssl rand -hex 8 > "$TOKEN_FILE"
TEACHER_TOKEN="$(cat "$TOKEN_FILE")"

gcloud run deploy "$DIRECTORY_NAME" \
  --source="$(dirname "$0")/directory" \
  --function=directory \
  --base-image=python312 \
  --region="$REGION" \
  --service-account="$DIR_SA" \
  --set-env-vars="TEACHER_TOKEN=${TEACHER_TOKEN}" \
  --no-invoker-iam-check \
  --max-instances=3 \
  --quiet

URL="$(directory_url)"
echo
echo "Directory URL (share it with the students): $URL"
echo "Official catalog:                           $URL/catalog"
echo "Teacher audit (keep the token secret):"
echo "  curl -s -H 'X-Teacher-Token: ${TEACHER_TOKEN}' $URL/audit | python3 -m json.tool"
