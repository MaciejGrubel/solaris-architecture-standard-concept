#!/usr/bin/env bash
# wdroz_cloud_run_job_eu.sh
# Idempotentny skrypt budowy obrazu w chmurze (Cloud Build europe-west4 z regionalnym bucketem UE)
# i rejestracji bezserwerowego Cloud Run Job dla Autonomicznego Agenta QA UI (LAB-03).
# Domyślnie działa w trybie --dry-run (wymaga jawnej flagi --apply po zgodzie HumanOverrideGate).
set -euo pipefail

export CLOUDSDK_CORE_DISABLE_PROMPTS=1

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAB_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

PROJECT_ID="${GOOGLE_CLOUD_PROJECT:-<EU_GCP_PROJECT_ID>}"
REGION="${GOOGLE_CLOUD_LOCATION:-europe-west4}"
ARTIFACT_REPO="${QA_ARTIFACT_REPO:-<ARTIFACT_REGISTRY_REPO>}"
IMAGE_NAME="${QA_IMAGE_NAME:-solaris-qa-agent}"
IMAGE_TAG="${QA_IMAGE_TAG:-v1}"
JOB_NAME="${QA_JOB_NAME:-solaris-qa-agent-eu}"
SA_EMAIL="${QA_SERVICE_ACCOUNT:-<QA_SA_NAME>@${PROJECT_ID}.iam.gserviceaccount.com}"
SA_ID="${SA_EMAIL%%@*}"
GCS_REPORTS="${QA_GCS_REPORT_URI:-gs://<EU_GCS_ARCHIVE_BUCKET>/qa-reports}"
TARGET_URL="${QA_TARGET_URL:-https://<TARGET_WEBAPP_HOST>}"
IMAGE_URI="${REGION}-docker.pkg.dev/${PROJECT_ID}/${ARTIFACT_REPO}/${IMAGE_NAME}:${IMAGE_TAG}"
YAML_PATH="${SCRIPT_DIR}/cloud_run_job_eu.yaml"

BUCKET_STRIPPED="${GCS_REPORTS#gs://}"
BUCKET_NAME="${BUCKET_STRIPPED%%/*}"
BUCKET_ROOT="gs://${BUCKET_NAME}"

APPLY_MODE=false
for arg in "$@"; do
  case "$arg" in
    --apply) APPLY_MODE=true ;;
    --dry-run) APPLY_MODE=false ;;
    *) echo "Nieznany argument: $arg (dozwolone: --dry-run | --apply)"; exit 2 ;;
  esac
done

# Walidacja spójności plików wejściowych
for req_file in "${LAB_ROOT}/Dockerfile" "${LAB_ROOT}/.dockerignore" "${LAB_ROOT}/.gcloudignore" "${YAML_PATH}"; do
  if [ ! -f "$req_file" ]; then
    echo "BŁĄD: brak wymaganego pliku: $req_file" >&2
    exit 1
  fi
done

if [[ ! "$REGION" =~ ^europe- ]]; then
  echo "BŁĄD BEZPIECZEŃSTWA: dozwolony wyłącznie region UE (podano: $REGION)" >&2
  exit 1
fi

echo "=== Plan wdrożenia Cloud Run Job (LAB-03, Vertex AI UE) ==="
echo "  Projekt GCP:       ${PROJECT_ID}"
echo "  Region UE:         ${REGION}"
echo "  Repozytorium AR:   ${ARTIFACT_REPO} (${REGION})"
echo "  Obraz docelowy:    ${IMAGE_URI}"
echo "  Cloud Run Job:     ${JOB_NAME}"
echo "  Konto serwisowe:   ${SA_EMAIL} (roles/aiplatform.user + roles/storage.objectUser na ${BUCKET_ROOT})"
echo "  Eksport raportów:  ${GCS_REPORTS}"
echo "  Tryb wykonania:    $([ "$APPLY_MODE" = true ] && echo 'APPLY (mutacja GCP)' || echo 'DRY-RUN (brak mutacji)')"
echo ""

CMD_API="gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com aiplatform.googleapis.com --project=\"${PROJECT_ID}\""
CMD_AR="gcloud artifacts repositories describe \"${ARTIFACT_REPO}\" --location=\"${REGION}\" --project=\"${PROJECT_ID}\" || gcloud artifacts repositories create \"${ARTIFACT_REPO}\" --repository-format=docker --location=\"${REGION}\" --project=\"${PROJECT_ID}\" --description=\"Solaris EU Core Docker Registry\""
CMD_SA="gcloud iam service-accounts describe \"${SA_EMAIL}\" --project=\"${PROJECT_ID}\" || gcloud iam service-accounts create \"${SA_ID}\" --display-name=\"Solaris LAB-03 Autonomous QA Runner (Least Privilege)\" --project=\"${PROJECT_ID}\""
CMD_IAM_VERTEX="gcloud projects add-iam-policy-binding \"${PROJECT_ID}\" --member=\"serviceAccount:${SA_EMAIL}\" --role=\"roles/aiplatform.user\" --condition=None --quiet"
CMD_IAM_GCS="gcloud storage buckets add-iam-policy-binding \"${BUCKET_ROOT}\" --member=\"serviceAccount:${SA_EMAIL}\" --role=\"roles/storage.objectUser\" --quiet"
CMD_BUILD="gcloud builds submit \"${LAB_ROOT}\" --project=\"${PROJECT_ID}\" --region=\"${REGION}\" --default-buckets-behavior=regional-user-owned-bucket --tag=\"${IMAGE_URI}\""
CMD_REPLACE="gcloud run jobs replace \"${YAML_PATH}\" --project=\"${PROJECT_ID}\" --region=\"${REGION}\""
CMD_DESCRIBE="gcloud run jobs describe \"${JOB_NAME}\" --project=\"${PROJECT_ID}\" --region=\"${REGION}\" --format=\"yaml(metadata.name,spec.template.spec.template.spec.serviceAccountName,spec.template.spec.template.spec.containers[0].image)\""
CMD_EXEC="gcloud run jobs execute \"${JOB_NAME}\" --project=\"${PROJECT_ID}\" --region=\"${REGION}\" --update-env-vars=\"QA_TARGET_URL=${TARGET_URL}\" --wait"

if [ "$APPLY_MODE" = false ]; then
  echo "[DRY-RUN] Idempotentna sekwencja poleceń po zatwierdzeniu (HumanOverrideGate):"
  echo "  0) Pre-check sesji OAuth: gcloud auth print-access-token --project=\"${PROJECT_ID}\""
  echo "  1) ${CMD_API}"
  echo "  2) ${CMD_AR}"
  echo "  3) ${CMD_SA}"
  echo "     ${CMD_IAM_VERTEX}"
  echo "     ${CMD_IAM_GCS}"
  echo "  4) ${CMD_BUILD}"
  echo "  5) ${CMD_REPLACE}"
  echo "  6) ${CMD_DESCRIBE}"
  echo "  7) (opcjonalnie po rejestracji) ${CMD_EXEC}"
  echo ""
  echo "[DRY-RUN] OK — zero zmian w GCP."
  exit 0
fi

# Krok 0: Pre-check sesji OAuth (bez interaktywnego wieszania na prompcie hasła)
if ! gcloud auth print-access-token --project="$PROJECT_ID" >/dev/null 2>&1; then
  echo "BLOKADA OAUTH: Sesja Google Workspace dla gcloud wygasła (Reauthentication required). Odśwież sesję poleceniem: gcloud auth login && gcloud auth application-default login" >&2
  exit 3
fi

echo "[APPLY] 1/6 Włączanie wymaganych API (${PROJECT_ID})..."
gcloud services enable \
  run.googleapis.com \
  cloudbuild.googleapis.com \
  artifactregistry.googleapis.com \
  aiplatform.googleapis.com \
  --project="$PROJECT_ID"

echo "[APPLY] 2/6 Sprawdzanie / tworzenie repozytorium Artifact Registry (${ARTIFACT_REPO}, ${REGION})..."
if ! gcloud artifacts repositories describe "$ARTIFACT_REPO" --location="$REGION" --project="$PROJECT_ID" >/dev/null 2>&1; then
  gcloud artifacts repositories create "$ARTIFACT_REPO" \
    --repository-format=docker \
    --location="$REGION" \
    --project="$PROJECT_ID" \
    --description="Solaris EU Core Docker Registry"
fi

echo "[APPLY] 3/6 Sprawdzanie / tworzenie konta najmniejszych uprawnień (${SA_EMAIL})..."
if ! gcloud iam service-accounts describe "$SA_EMAIL" --project="$PROJECT_ID" >/dev/null 2>&1; then
  gcloud iam service-accounts create "$SA_ID" \
    --display-name="Solaris LAB-03 Autonomous QA Runner (Least Privilege)" \
    --project="$PROJECT_ID"
fi
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/aiplatform.user" \
  --condition=None \
  --quiet
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/logging.logWriter" \
  --condition=None \
  --quiet
gcloud storage buckets add-iam-policy-binding "$BUCKET_ROOT" \
  --member="serviceAccount:${SA_EMAIL}" \
  --role="roles/storage.objectUser" \
  --quiet || true

echo "[APPLY] 4/6 Budowanie obrazu w Cloud Build (${REGION}, regional-user-owned-bucket)..."
gcloud builds submit "$LAB_ROOT" \
  --project="$PROJECT_ID" \
  --region="$REGION" \
  --default-buckets-behavior=regional-user-owned-bucket \
  --tag="$IMAGE_URI"

echo "[APPLY] 5/6 Rejestracja Cloud Run Job (${JOB_NAME})..."
gcloud run jobs replace "$YAML_PATH" \
  --project="$PROJECT_ID" \
  --region="$REGION"

echo "[APPLY] 6/6 Weryfikacja odczytowa zarejestrowanego Cloud Run Job..."
gcloud run jobs describe "$JOB_NAME" \
  --project="$PROJECT_ID" \
  --region="$REGION" \
  --format="yaml(metadata.name,spec.template.spec.template.spec.serviceAccountName,spec.template.spec.template.spec.containers[0].image)"

echo "[APPLY] Gotowe. Aby uruchomić pojedynczy przebieg QA (skala do \$0 po zakończeniu):"
echo "  ${CMD_EXEC}"
