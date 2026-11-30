#!/usr/bin/env bash
# TEACHER: prepares the teacher project for the game. Safe to run twice.
set -euo pipefail
source "$(dirname "$0")/env.sh"
use_project "$TEACHER_PROJECT"

echo "== 1. Enabling APIs"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com firestore.googleapis.com

echo "== 2. Firestore database"
gcloud firestore databases create --location="$REGION" --type=firestore-native 2>/dev/null \
  || echo "   (already exists)"

echo "== 3. Service account"
gcloud iam service-accounts create fn-store-directory --display-name="impostor: directory" 2>/dev/null \
  || echo "   (fn-store-directory already exists)"
sleep 10

echo "== 4. IAM roles"
grant_project "serviceAccount:${DIR_SA}" roles/datastore.user
grant_project "serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" roles/cloudbuild.builds.builder

echo
echo "Setup done. Next step: bash impostor/deploy_directory.sh"
