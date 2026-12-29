# KARTA LABORATORIUM: LAB-02 — Adaptacyjna Plansza Operacyjna (`P9 → P1`)

- **Identyfikator:** `LAB-02` (`v1.2.1`, czysta przebudowa syntetyczna w ramach `LAB-07`)
- **Podmiot referencyjny:** `Helios Materials & Metrology Consortium` *(fikcyjny węzeł badawczy — 100% danych syntetycznych)*
- **Strefa walidacji:** Środowisko Walidacyjne (`StagingGraph`, `approved_by_hitl = false`)
- **Licencja kodu:** `Apache-2.0` (`LICENSES/Apache-2.0.txt`)

## Cel eksperymentu
Wykonanie i weryfikacja lekkiego, odtwarzalnego interfejsu decyzyjnego rzutowanego bezpośrednio ze struktury grafu wiedzy na dziewięciu poziomach skali (`P9 → P1`), bez uzależnienia od zewnętrznych platform SaaS, bibliotek CDN lub zamkniętych środowisk uruchomieniowych.

## Kontrakt bezpieczeństwa i redakcji
- **Kod publiczny (`security_guard_lab02.py`):** zawiera wyłącznie fikcyjne znaczniki kanarkowe zgodne z RFC 5737 (`198.51.100.x`, `SYNTHETIC-NDA-\d+`, `canary-vault.example.invalid`, `ENKLAWA-SYNTETYCZNA-TAJNA`).
- **Zewnętrzna konfiguracja prywatna:** użytkownik wdrażający narzędzie na własnych danych podaje ścieżkę do prywatnego pliku wzorców przez zmienną środowiskową `SOLARIS_LAB02_EXTERNAL_DENYLIST` poza repozytorium.
- **Integralność i powtarzalność:** wszystkie pliki pakietu są spięte manifestem `MANIFEST_SHA256.json`, a certyfikat odbiorczy (`G0–G5`) wystawiany jest w `AppProductionPipelineGate`.

## Kryterium zaliczenia
1. Identystyczny JSON w `dane/stan_planszy_lab02.json` oraz w bloku `<script id="offline-bootstrap-state">` pliku `app/index.html`.
2. Zero wycieków znaczników kanarkowych (`198.51.100.77`, `SYNTHETIC-NDA-01`, `canary-vault.example.invalid`) w odpowiedzi `GET /api/state?mode=meeting` i w drzewie DOM po kliknięciu `#btnModeMeeting`.
3. Zero błędów konsoli JS, zero żądań zewnętrznych, brak ucięć tekstu i wielokropków w widoku wizualnym `L2` oraz przejście `G0–G5`.
