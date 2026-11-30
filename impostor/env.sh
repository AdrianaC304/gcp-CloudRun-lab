#!/usr/bin/env bash
# Shared variables for the game.

export TEACHER_PROJECT="${TEACHER_PROJECT:-serverless-477916}"
export STUDENT_PROJECT="${STUDENT_PROJECT:-turing-runway-456309-b1}"
export REGION="europe-west1"
export DIRECTORY_NAME="store-directory"

use_project () {
  export PROJECT_ID="$1"
  export CLOUDSDK_CORE_PROJECT="$1"
  export PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
  export DIR_SA="fn-store-directory@${PROJECT_ID}.iam.gserviceaccount.com"
  export STORE_SA="run-store@${PROJECT_ID}.iam.gserviceaccount.com"
  echo "Project: $PROJECT_ID · region: $REGION"
}

grant_project () {
  for attempt in 1 2 3 4 5 6; do
    if gcloud projects add-iam-policy-binding "$PROJECT_ID" --member="$1" --role="$2" \
         --condition=None --quiet >/dev/null 2>&1; then
      echo "   $2 -> $1"
      return 0
    fi
    echo "   ($1 not ready yet, retrying in 20s... $attempt/6)"
    sleep 20
  done
  echo "   ERROR: could not grant $2 to $1"
  return 1
}

directory_url () {
  gcloud run services describe "$DIRECTORY_NAME" --project="$TEACHER_PROJECT" \
    --region="$REGION" --format='value(status.url)'
}
