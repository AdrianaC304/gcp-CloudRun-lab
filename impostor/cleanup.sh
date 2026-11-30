#!/usr/bin/env bash
# Deletes the game: the stores in the student project and the directory in the teacher project.
set -uo pipefail
source "$(dirname "$0")/env.sh"

read -r -p "This deletes the game in ${STUDENT_PROJECT} and ${TEACHER_PROJECT}. Continue? (y/N) " ok
[[ "$ok" == "y" ]] || exit 0

use_project "$STUDENT_PROJECT"
for svc in $(gcloud run services list --region="$REGION" --filter="metadata.name~^store-" --format='value(metadata.name)'); do
  gcloud run services delete "$svc" --region="$REGION" --quiet
done
gcloud iam service-accounts delete "$STORE_SA" --quiet

use_project "$TEACHER_PROJECT"
gcloud run services delete "$DIRECTORY_NAME" --region="$REGION" --quiet
gcloud firestore bulk-delete --collection-ids=stores --quiet
gcloud iam service-accounts delete "$DIR_SA" --quiet
echo "Game clean-up finished."
