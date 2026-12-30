# Macierz pokrycia cen i wartości netto oraz brutto FA(3) (`RENDER-DOC-FA3-GROSS-NET-01`)

Dokument określa obsługiwane kombinacje pól `FaWiersz` (`P_8A`, `P_8B`, `P_9A`, `P_9B`, `P_10`, `P_11`, `P_11A`, `P_11Vat`, `P_12`) ze schematu XSD FA(3) (`v1-0E`) w `render-doc` (tryb `dev`), z zachowaniem pełnej wierności źródłu (bez przeliczania netto↔brutto, bez ponownego odejmowania `P_10` i bez zastępowania braków zerem).

## 1. Macierz kombinacji cen i wartości pozycji (`FaWiersz`)

| Kombinacja pól źródłowych | `unit_net` (`P_9A`) | `unit_gross` (`P_9B`) | `net` (`P_11`) | `gross` (`P_11A`) | `P_10` (rabat) | `P_11Vat` (VAT poz.) | Status (`dev`) | Zachowanie renderera |
|---|---|---|---|---|---|---|---|---|
| Pozycja netto (standardowa) | obecne | brak | obecne | brak | opcjonalne | opcjonalne (23/8/5) | **PASS** | Wyłącznie kolumny netto (bez pustych kolumn brutto); zachowany dotychczasowy układ |
| Pozycja brutto (`art. 106e ust. 7-8`) | brak | obecne | brak | obecne | opcjonalne | opcjonalne (23/8/5) | **PASS** | Wyłącznie kolumny brutto (`Cena brutto`, `Wartość brutto`), bez wyliczania netto |
| Pozycja z obiema cenami i wartościami | obecne | obecne | obecne | obecne | opcjonalne | opcjonalne (23/8/5) | **PASS** | Prezentuje niezależnie wszystkie obecne kolumny: `Cena netto`, `Cena brutto`, `Wartość netto`, `Wartość brutto` |
| Dokument mieszany (poz. 1 netto, poz. 2 brutto) | w poz. 1 | w poz. 2 | w poz. 1 | w poz. 2 | opcjonalne | opcjonalne (23/8/5) | **PASS** | Pokazuje kolumny netto i brutto; brakująca wartość w danej pozycji oznaczana jako `—` (nigdy `0,00`) |
| Mieszane cena/wartość w jednej pozycji (np. `P_9A` + `P_11A`) | obecne | brak | brak | obecne | opcjonalne | opcjonalne | **PASS** | Prezentuje dokładne pola ze źródła bez wyliczania brakującego pola |
| Jawne wartości zerowe (`0.00`, `0.0000`) | `0.00` | `0.00` | `0.00` | `0.00` | `0.00` | `0.00` | **PASS** | Renderowane z zachowaniem skali `Decimal`, odróżniane od braku (`—`) |
| Brak obu cen (`P_9A` i `P_9B`) lub obu wartości (`P_11` i `P_11A`) | brak | brak | brak | brak | — | — | **ODRZUCONE** | `UnsupportedDocumentError` |
| Powtórzone singletony / puste / nieliczbowe | — | — | — | — | — | — | **ODRZUCONE** | `UnsupportedDocumentError` |
| `P_11Vat` dla stawki poza `23`/`8`/`5` | — | — | — | — | — | obecne | **ODRZUCONE** | `UnsupportedDocumentError` (dotychczasowy kontrakt) |

## 2. Istniejące scenariusze w katalogu 65 definicji (`CALC`)

| Scenariusz | Pola w `FaWiersz` | `dev` | `pinned` 0.5.0 | Uwagi |
|---|---|---|---|---|
| `FA3-CALC-001.lab-gross-based` | `P_9B`, `P_11A`, `P_11Vat` (23%) | **PASS** | `UNSUPPORTED_EXPECTED` | Nowe pokrycie (`+3`) |
| `FA3-CALC-002.calc-gross-discount` | `P_9B`, `P_11A`, `P_10` (8% i 5%) | **PASS** | `UNSUPPORTED_EXPECTED` | Nowe pokrycie (`+3`) |
| `FA3-CALC-003.calc-net-and-gross` | Poz. 1 i 3: `P_9A`+`P_11`; poz. 2: `P_9B`+`P_11A` (23%, różnica groszowa) | **PASS** | `UNSUPPORTED_EXPECTED` | Nowe pokrycie (`+3`) |
| `FA3-CALC-004.SC005` | `P_9A`, `P_10`, `P_11` | **PASS** | **PASS** | Brak regresji |
| `FA3-CALC-004.lab-discount-line` | `P_9A`, `P_10`, `P_11` | **PASS** | **PASS** | Brak regresji |
| `FA3-CALC-005.SC006` | `P_9A` (3 miejsca po przecinku), `P_11`, zaokrąglenia | **PASS** | **PASS** | Brak regresji |
| `FA3-CALC-006.calc-vat-per-line` | `P_9A`, `P_11`, `P_11Vat` | **PASS** | **PASS** | Brak regresji |
| `FA3-CALC-007.calc-fractional` | Ilości ułamkowe `P_8B`, precyzja `P_9A` | **PASS** | **PASS** | Brak regresji |
| `FA3-CALC-008.calc-excise` | `KwotaAkcyzy`, `ZwrotAkcyzy=1` | **PASS** | `UNSUPPORTED_EXPECTED` | Obsłużone od `RENDER-DOC-FA3-EXCISE-01` (bez doliczania do podstawy/VAT/`P_15`) |
