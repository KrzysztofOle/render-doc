# Macierz pokrycia faktur walutowych FA(3) — `RENDER-DOC-FA3-FX-01`

> **Migawka historyczna (stan z etapu `RENDER-DOC-FA3-FX-01`, 2026-12-30).** Późniejsze zadania rozszerzyły `render-doc dev` m.in. o obsługę OSS (`P_12_XII`, `P_13_5`/`P_14_5`), `BrakID`, marży, akcyzy, stawek historycznych (`22`/`7`/`4`/`3`), `KOR`, `ZAL` i `ROZ`. Aktualny zakres opisuje [README](../README.md).

- **Data ustalenia:** 2026-12-30
- **Podstawa:** wyniki kwalifikacji `VALIDATION-LAB-OFFLINE-QUALIFICATION-02` (65/65 FA(3) PASS), oficjalny schemat `schemat_FA(3)_v1-0E.xsd` oraz `ADR-036` (zachowanie wielu kursów walutowych i dat).
- **Zakres profilu `render-doc` (tryb `dev`):** podstawowa faktura `RodzajFaktury=VAT` w walucie PLN lub walucie obcej ISO 4217 (`TKodWaluty`, w szczególności EUR i USD) z dotychczas obsługiwanymi stawkami VAT (`23`, `8`, `5`, `0 KR`, `0 WDT`, `0 EX`, `zw`).

## 1. Zasady wierności źródłu (ADR-036 i XSD FA(3))

1. `P_14_1W`, `P_14_2W`, `P_14_3W` prezentują źródłowe kwoty podatku VAT w **PLN** dla stawek 23%, 8%, 5% na fakturach w walucie obcej; są zabronione dla `KodWaluty=PLN` i wymagają obecności odpowiadających `P_13_*`/`P_14_*`.
2. `FaWiersz/KursWaluty` prezentuje kurs waluty przypisany do danej pozycji z zachowaniem pełnej skali `Decimal`, kolejności źródłowej oraz duplikatów (bez uśredniania i scalania).
3. `FaWiersz/P_6A` prezentuje datę dokonania/zakończenia dostawy lub wykonania usługi dla pozycji — **nie jest traktowane ani podpisywane jako data kursu walutowego** (FA(3) nie definiuje odrębnego pola daty kursu w `FaWiersz`).
4. `WarunkiTransakcji/KursUmowny` i `WarunkiTransakcji/WalutaUmowna` występują wyłącznie jako para (kurs umowny na fakturze, np. w PLN dla umowy w EUR) i są prezentowane oddzielnie od kursu VAT pozycji.
5. Brakujące wartości (`KursWaluty`, `P_6A`, `P_14_*W`) pozostają puste (`—`), bez podstawiania zera ani wnioskowania brakujących powiązań.
6. Oczekiwana odmowa kalkulatora VAT (`PARTIAL_EXPECTED`, `EXPECTED_REFUSAL`) nie blokuje renderowania, o ile dokument mieści się w obsługiwanym profilu i zachowuje semantykę źródła.

## 2. Macierz scenariuszy walutowych katalogu FA(3) (12 scenariuszy `currencies`)

| Scenariusz | Waluta | Rodzaje kursów i dat | Wymagane pola źródłowe FX / dat | Wynik kalkulatora offline | Oczekiwany rezultat `render-doc` (dev) | Ograniczenia niezwiązane z walutą |
|---|---|---|---|---|---|---|
| `FA3-FX-001.fx-eur-single` | EUR | Pojedynczy `KursWaluty` na 1 pozycji (`4.2500`), brak `P_6A` | `KodWaluty=EUR`, `FaWiersz/KursWaluty`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-002.lab-foreign-currency-eur` | EUR | Brak `KursWaluty` i brak `P_6A` (wyłącznie `P_14_1W` w podsumowaniu) | `KodWaluty=EUR`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `PARTIAL_EXPECTED` | **PASS** | brak |
| `FA3-FX-003.fx-eur-multi-rate` | EUR | 3 różne kursy (`4.33`, `4.40`, `4.50`) i 3 różne daty `P_6A` (`2026-12-29`, `2026-12-22`, `2026-12-11`) — wzorzec ADR-036 (`P_14_1W=322.69`) | `KodWaluty=EUR`, 3× `FaWiersz/(KursWaluty, P_6A)`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-004.fx-eur-line-dates` | EUR | 3 różne kursy (`4.21`, `4.30`, `4.36`) i 3 nieposortowane daty `P_6A` (`2026-12-18`, `2026-12-04`, `2026-12-11`) | `KodWaluty=EUR`, 3× `FaWiersz/(KursWaluty, P_6A)`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-005.fx-eur-duplicates` | EUR | 4 pozycje z powtarzającymi się parami `(KursWaluty, P_6A)`: `(4.40, 2026-12-20)`, `(4.30, 2026-12-10)` ×2 | `KodWaluty=EUR`, 4× `FaWiersz/(KursWaluty, P_6A)`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-006.fx-eur-incomplete` | EUR | Niepełne powiązania: poz. 1 kurs+`P_6A`, poz. 2 tylko kurs (`4.40`), poz. 3 tylko `P_6A` (`2026-12-04`) | `KodWaluty=EUR`, opcjonalne `KursWaluty` i `P_6A`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `EXPECTED_REFUSAL` | **PASS** | brak |
| `FA3-FX-007.fx-usd-multi-vat` | USD | 3 różne kursy (`3.90`, `3.95`, `4.05`) w stawkach 23%, 8%, 5%, brak `P_6A` | `KodWaluty=USD`, `KursWaluty`, `P_13_1..3`, `P_14_1..3`, `P_14_1W..3W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-008.fx-eur-untaxed` | EUR | 2 pozycje (`0 KR`, `zw`) z `KursWaluty=4.30`, brak `P_14_*W`, aktywne zwolnienie `P_19=1` | `KodWaluty=EUR`, `KursWaluty`, `P_13_6_1`, `P_13_7`, `P_15`, `Adnotacje/Zwolnienie` | `MATCH` | **PASS** | brak |
| `FA3-FX-009.fx-eur-rate-scale` | EUR | 2 kursy ze skalą 6 miejsc po przecinku (`4.250000`, `4.123456`), brak `P_6A` | `KodWaluty=EUR`, `KursWaluty` (Decimal scale), `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-010.fx-contractual-rate` | PLN | Kurs umowny w warunkach transakcji (`KursUmowny=4.300000`, `WalutaUmowna=EUR`), brak `KursWaluty` i `P_14_*W` | `KodWaluty=PLN`, `WarunkiTransakcji/(KursUmowny, WalutaUmowna)`, `P_13_1`, `P_14_1`, `P_15` | `MATCH` | **PASS** | brak |
| `FA3-FX-011.fx-eur-rounding-order` | EUR | 2 kursy (`4.33`, `4.34`), wrażliwy przypadek kolejności zaokrągleń (`P_14_1W=1.99`) | `KodWaluty=EUR`, `KursWaluty`, `P_13_1`, `P_14_1`, `P_14_1W`, `P_15` | `EXPECTED_REFUSAL` | **PASS** | brak |
| `FA3-FX-012.fx-eur-oss` | EUR | 1 pozycja z `KursWaluty=4.30`, procedura OSS | `KodWaluty=EUR`, `KursWaluty`, `P_13_5`, `P_14_5`, `P_12_XII`, `Podmiot2/BrakID` | `MATCH` | **UNSUPPORTED_EXPECTED** | Poza profilem: procedura OSS (`P_13_5`, `P_14_5`, `P_12_XII`) oraz nabywca bez NIP (`BrakID`) |

### Podsumowanie oczekiwań FX
- **Nowo obsługiwane scenariusze walutowe (dev):** **11 / 12** (`FA3-FX-001` .. `FA3-FX-011`), w tym **10** w walutach obcych (9 EUR + 1 USD) oraz **1** PLN z kursem umownym EUR (`FA3-FX-010`).
- **Świadomie nieobsługiwane:** **1 / 12** (`FA3-FX-012.fx-eur-oss` — OSS + `BrakID`).
- **Powiązany scenariusz PLN z `P_6A`:** `FA3-MIX-007.mix-22-23` używa `P_6A`, ale pozostaje **UNSUPPORTED_EXPECTED** ze względu na nieobsługiwaną historyczną stawkę VAT `22%`.
