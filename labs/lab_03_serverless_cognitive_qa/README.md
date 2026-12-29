# Paczka Wdrożeniowa: Autonomiczny Agent QA UI (`open_standard_node`)

Bezserwerowy, trójwarstwowy zestaw testowy (CPU-only Cloud Run Job + Vertex AI UE `europe-west4`, skala do `$0` poza czasem testu, zero GPU, kod pakietu na licencji `Apache-2.0`; zewnętrzne silniki open-source bez SaaS):
- **L1 (`Playwright`):** deterministyczny audyt sieci, błędów konsoli, geometrii i redakcji RBAC.
- **L2 (`Midscene.js`):** wizualna weryfikacja układu na Gemini (`google/gemini-4-hydrogen`).
- **L3 (`Browser-Use`):** autonomiczna symulacja użytkownika końcowego.

## Wdrożenie w chmurze UE (po podmianie placeholderów `<...>`)

```bash
# 1. Podgląd bez mutacji:
bash cloud_ue/wdroz_cloud_run_job_eu.sh --dry-run

# 2. Budowa w Cloud Build (europe-west4) i rejestracja Cloud Run Job:
bash cloud_ue/wdroz_cloud_run_job_eu.sh --apply
```
