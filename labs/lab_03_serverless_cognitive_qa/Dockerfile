# Autonomiczny Agent QA UI — LAB-03 (CPU-only, zero GPU, bez zależności od lokalnego węzła)
# Domyślny silnik: Google Cloud Vertex AI UE (europe-west4, google/gemini-4-hydrogen)
# Uruchomienie: Cloud Run Job (skala do $0 poza czasem trwania testu)

FROM mcr.microsoft.com/playwright:v1.66.1-noble

COPY --from=ghcr.io/astral-sh/uv:0.14.0 /uv /usr/local/bin/uv

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1 \
    PLAYWRIGHT_CHROMIUM_SANDBOX=0 \
    ANONYMIZED_TELEMETRY=false \
    BROWSER_USE_CLOUD_SYNC=false \
    DO_NOT_TRACK=1 \
    POSTHOG_DISABLED=true \
    MIDSCENE_NO_UPDATE_CHECK=1 \
    QA_PROVIDER=vertex-eu \
    GOOGLE_CLOUD_LOCATION=europe-west4 \
    QA_VERTEX_MODEL=google/gemini-4-hydrogen \
    MIDSCENE_MODEL_FAMILY=gemini \
    VERTEX_EU_ZERO_RETENTION=1 \
    QA_OUT_DIR=/tmp/solaris_qa_out

WORKDIR /app

# 1. Warstwa Node.js (L2: Midscene.js) — korzysta z preinstalowanych przeglądarek w /ms-playwright
RUN mkdir -p /app/node_runner && \
    printf '{\n  "name": "solaris-qa-midscene-runner",\n  "private": true,\n  "type": "module"\n}\n' > /app/node_runner/package.json && \
    cd /app/node_runner && \
    npm install --no-audit --no-fund @midscene/web@1.21.3 playwright@1.66.1 @playwright/test@1.66.1 && \
    npm cache clean --force

# 2. Warstwa Python (L1: Playwright + L3: Browser-Use 1.0.12 + ADC Google Auth)
# UV_PYTHON_INSTALL_DIR=/opt/uv-python zapewnia dostęp do interpretera dla użytkownika nieuprzywilejowanego pwuser
ENV UV_PYTHON_INSTALL_DIR=/opt/uv-python
RUN uv venv --python 3.12 /app/.venv && \
    uv pip install --python /app/.venv/bin/python3 --no-cache \
      "browser-use==1.0.12" \
      "playwright==1.66.1" \
      "google-auth" \
      "httpx" \
      "pydantic" \
      "requests" && \
    chmod -R a+rX /opt/uv-python /app/.venv

# 3. Kod narzędzi i deklaratywnych scenariuszy (zero sekretów w obrazie)
COPY narzedzia/ /app/narzedzia/
COPY scenariusze/ /app/scenariusze/

# 4. Użytkownik nieuprzywilejowany
RUN mkdir -p /tmp/solaris_qa_out && \
    chown -R pwuser:pwuser /app /tmp/solaris_qa_out

USER pwuser

ENTRYPOINT ["/app/.venv/bin/python3", "/app/narzedzia/solaris_qa_orchestrator.py"]
CMD []
