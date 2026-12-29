# Opracowanie Metodologiczne `LAB-02`: Efemeryczna Plansza Decyzyjna jako Projekcja Grafu Wiedzy (`v1.2.1`)

**Autor koncepcji:** **Maciej Grubel** (*Itamar Research Group*)  
**Dane przykładowe:** W 100% syntetyczne (*Helios Materials & Metrology Consortium*, `helios-metrology.example.org`)  
**Klasa materiału:** Dokumentacja referencyjna narzędzia wykonywalnego (`Apache-2.0` / `REUSE.toml`)

## 1. Teza badawcza i model ekonomiczny (Coase, 1937)
Tradycyjne narzędzia zarządzania projektami i ładem instytucjonalnym utrwalają logikę statycznych tabel abonamentowych (SaaS/ERP). W architekturze **Solaris (`P9 → P1`)** trwałym aktywem organizacji nie jest kod formularza, lecz zweryfikowany graf wiedzy domenowej (`VerifiedDomainGraph`). Warstwa prezentacyjna (`LAB-02`) staje się lekką, wymienną projekcją stanu tego grafu na dwóch komplementarnych formatach:
- **Macierz `A3` (`1440×900`):** jednoczesny podgląd wszystkich dziewięciu poziomów skali (`P9` do `P1`) w czterech kolumnach domenowych, umożliwiający szybkie rozstrzyganie decyzji oraz filtrowanie warstw (`Zadania`, `Architektura`, `Wszystkie`, `Sprzeczności`, `Tory Fali 1`).
- **Mapa `A0` (`2560×1440`):** pełny diagram relacyjny SVG z bezpośrednimi ścieżkami przyczynowymi i eksportem dwukierunkowym do `draw.io` XML oraz wydruku wektorowego.

## 2. Separacja jawności po stronie serwera (`MeetingRedactionGuard`)
Ukrywanie poufnych kolumn wyłącznie po stronie przeglądarki (CSS) nie chroni przed odczytem surowego stanu w sieci lub narzędziach deweloperskich. W `LAB-02` każdy odczyt `GET /api/state?mode=meeting` przechodzi przez deterministyczny filtr `sanitize_state_for_meeting`:
1. Odrzuca fizycznie każdy węzeł niespełniający warunków `visibility_zone == "MEETING_SAFE"`, `project_col != "owner_private"`, `rbac_min_tier <= 2` i `nda_restricted == false`.
2. Zastępuje pola robocze publicznymi odpowiednikami (`meeting_title_pl`, `meeting_context_extended`) oraz zeruje prywatne pola notatek decyzyjnych (`human_decision.note`, `decided_by`).
3. Czyści wiszące krawędzie, ścieżki weryfikacyjne, sprzeczności i adnotacje odwołujące się do usuniętych węzłów.
4. Wykonuje kontrolny skan listą blokowanych wzorców (`assert_no_denylist_leaks`) przed wysłaniem odpowiedzi HTTP z nagłówkiem `Cache-Control: no-store`.

## 3. Potwierdzenia decyzji i oddzielenie środowiska walidacyjnego
Wszystkie operacje zapisu używają optymistycznej kontroli współbieżności (`base_revision`, kod `409 REVISION_CONFLICT` przy niezgodności wersji), zapisu atomowego oraz generują kryptograficzne potwierdzenie decyzji (`SHA-256`) bez automatycznej promocji reguł do produkcyjnego grafu rdzeniowego (`Proposition T3`).

## 4. Czysta przebudowa syntetyczna w `v1.2.1`
W ramach przeglądu `LAB-07` cały katalog `LAB-02` został odtworzony od zera wyłącznie na syntetycznych rekordach konsorcjum `Helios Materials & Metrology Consortium` oraz dokumentacyjnych adresach RFC 5737 (`198.51.100.x`), bez przechowywania jakichkolwiek prawdziwych danych, ścieżek stacji roboczej lub prywatnych wzorców filtrujących w kodzie publicznym.
