# LAB-02 — Adaptacyjna Plansza Operacyjna (`P9 → P1` · `A3 ↔ A0`)

**Klasa artefaktu:** Wykonywalna aplikacja referencyjna (*Post-SaaS Ephemeral Governance UI*, Apache-2.0)  
**Zbiór danych:** W 100% syntetyczny, fikcyjny węzeł referencyjny **`Helios Materials & Metrology Consortium (Synthetic Reference Node)`** (`helios-metrology.example.org`, adresy dokumentacyjne RFC 5737 `198.51.100.x`). Brak jakichkolwiek danych rzeczywistych organizacji lub osób trzecich.

## Kluczowe właściwości architektoniczne

1. **Jedno źródło prawdy (`dane/stan_planszy_lab02.json` = `app/index.html#offline-bootstrap-state`):** stan planszy zapisany w pliku JSON i osadzony offline w dokumencie HTML jest generowany deterministycznie i kryptograficznie identyczny.
2. **Serwerowa redakcja trybu `Spotkanie` (`narzedzia/security_guard_lab02.py`):** przełączenie z trybu `Pełny` na `Spotkanie` wycina po stronie serwera wszystkie węzły `FULL_ONLY` / `owner_private` / `nda_restricted=true`, pozostawiając wyłącznie projekcję publiczną (`MEETING_SAFE`). Prywatne wzorce produkcyjne są opcjonalnie ładowane wyłącznie z pliku spoza repozytorium (`SOLARIS_LAB02_EXTERNAL_DENYLIST`).
3. **Zero zależności zewnętrznych i zero CDN:** czysty Python 3 stdlib (serwer HTTP, eksport SVG i Draw.io XML, generator izolowanej instancji) oraz czysty vanilla JavaScript ES2024 bez `.innerHTML`, `eval` czy zdalnych skryptów.
4. **Dwa układy operacyjne (`A3 ↔ A0`):** kompaktowa macierz `P9..P1` dla ekranu `1440×900` (`#a3BoardContainer`) oraz mapa architektoniczna SVG z przepływami zależności dla widoku szerokiego `2560×1440` (`#a0BoardContainer`).

## Szybkie uruchomienie i weryfikacja lokalna

```bash
# 1. Regeneracja syntetycznego stanu i identycznego ładunku offline w HTML:
python3 narzedzia/zbuduj_stan_startowy.py

# 2. Autotest strażnika redakcji (wyłącznie fikcyjne kanarki RFC 5737):
python3 narzedzia/security_guard_lab02.py --self-test

# 3. Uruchomienie lokalnego serwera HTTP (port efemeryczny 127.0.0.1:8796):
python3 narzedzia/uruchom_plansze_lab02.py --host 127.0.0.1 --port 8796

# 4. Utworzenie czystej izolowanej instancji dla nowego podmiotu:
python3 narzedzia/provision_isolated_instance.py --owner "Synthetic Lab Node" --out-dir /tmp/helios_isolated_demo
```
