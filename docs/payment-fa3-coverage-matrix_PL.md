# Macierz pokrycia płatności FA(3) w render-doc (`RENDER-DOC-FA3-PAYMENT-01`)

> **Migawka historyczna (stan z etapu `RENDER-DOC-FA3-PAYMENT-01`, 2026-12-30).** Późniejsze zadania rozszerzyły `render-doc dev` o obsługę `KOR`, `ZAL`, `ROZ`, OSS, marży, akcyzy i stawek historycznych. `Skonto`, `LinkDoPlatnosci` i `IPKSeF` nadal pozostają odrzucane. Aktualny zakres opisuje [README](../README.md).

Dokument określa mapowanie struktury `Fa/Platnosc` ze schematu XSD FA(3) (`v1-0E`, `schemat_FA(3)_v1-0E.xsd`) na model i prezentację `render-doc` (tryb `dev`), wraz z istniejącymi scenariuszami z katalogu 65 definicji oraz świadomymi ograniczeniami.

## 1. Macierz elementów XSD `Fa/Platnosc`

| Element XSD | Krotność / typ | Obsługiwane warianty (`dev`) | Oczekiwane zachowanie | Świadome ograniczenia |
|---|---|---|---|---|
| `Platnosc` | `0..1` | Brak sekcji, pusta sekcja lub sekcja z dowolnym obsługiwanym podzbiorem pól w kolejności FA(3) | Brak sekcji/pusta sekcja → brak bloku płatności (nie generuje pustych sekcji); powtórzone `Platnosc` lub zła kolejność → `UnsupportedDocumentError` | — |
| `Zaplacono` + `DataZaplaty` | `1..1` + `1..1` (`choice` ze stanem częściowym) | `Zaplacono=1` + `DataZaplaty` (`YYYY-MM-DD`) | Prezentowane jako informacja o dokonanej zapłacie z datą; nie można łączyć z płatnościami częściowymi ani podawać bez pary | Inne wartości niż `1` lub zła data → `UnsupportedDocumentError` |
| `ZnacznikZaplatyCzesciowej` + `ZaplataCzesciowa` | `1..1` (`1`/`2`) + `1..100` | `1` (zapłacono w części), `2` (zapłacono w całości w częściach); 1..100 wpisów `ZaplataCzesciowa` z `KwotaZaplatyCzesciowej`, `DataZaplatyCzesciowej` oraz opcjonalną formą (`FormaPlatnosci` albo `PlatnoscInna=1` + `OpisPlatnosci`) | Zachowuje kolejność źródłową, duplikaty i dokładną skalę `Decimal`; nie wylicza pozostałego salda ani nie utożsamia z zaliczką | `>100` wpisów, brak `ZaplataCzesciowa`, brak `ZnacznikZaplatyCzesciowej` lub mieszanie z `Zaplacono` → `UnsupportedDocumentError` |
| `TerminPlatnosci` | `0..100` | Brak terminu, pojedynczy termin, wiele terminów; `Termin` (`YYYY-MM-DD`), `TerminOpis` (`Ilosc` + `Jednostka` + `ZdarzeniePoczatkowe`) lub oba razem | Zachowuje kolejność i duplikaty; nie podstawia `P_1`/`P_6` i nie wylicza daty z `TerminOpis` | `>100` terminów, niepełny `TerminOpis`, nieliczbowa `Ilosc` → `UnsupportedDocumentError` |
| `FormaPlatnosci` | `0..1` (`choice` z `PlatnoscInna`) | Kody `1`–`7` (Gotówka, Karta, Bon, Czek, Kredyt, Przelew, Płatność mobilna) | Niezależna od terminu i rachunku; brak rachunku lub sam rachunek nie implikuje formy | Kody spoza `1`–`7`, łączenie z `PlatnoscInna` → `UnsupportedDocumentError` |
| `PlatnoscInna` + `OpisPlatnosci` | `1..1` + `1..1` (`choice` z `FormaPlatnosci`) | `PlatnoscInna=1` + niepusty `OpisPlatnosci` | Prezentowane jako inna forma płatności z dokładnym opisem ze źródła | Brak pary, `PlatnoscInna != 1`, pusty opis → `UnsupportedDocumentError` |
| `RachunekBankowy` | `0..100` (`TRachunekBankowy`) | Brak, pojedynczy, wiele rachunków; `NrRB` (wymagane), opcjonalne `SWIFT`, `RachunekWlasnyBanku` (`1`/`2`/`3`), `NazwaBanku`, `OpisRachunku` | Szczegóły przypisane jednoznacznie do właściwego rachunku; zachowana kolejność i duplikaty | `>100` rachunków, brak `NrRB`, zła kolejność pól, `RachunekWlasnyBanku` spoza `1`–`3` → `UnsupportedDocumentError` |
| `RachunekBankowyFaktora` | `0..20` (`TRachunekBankowy`) | Te same pola co `RachunekBankowy`, prezentowane w osobnej grupie rachunków faktora | Jednoznacznie odróżnione od rachunków sprzedawcy | `>20` rachunków faktora → `UnsupportedDocumentError` |
| `Skonto` | `0..1` | Poza zakresem `RENDER-DOC-FA3-PAYMENT-01` | Kontrolowana odmowa `UnsupportedDocumentError` | Osobne rozszerzenie modelu |
| `LinkDoPlatnosci`, `IPKSeF` | `0..1` | Poza zakresem `RENDER-DOC-FA3-PAYMENT-01` | Kontrolowana odmowa `UnsupportedDocumentError` | Osobne rozszerzenie modelu |

## 2. Istniejące scenariusze płatności w katalogu 65 definicji

| Scenariusz | Wariant `Platnosc` w katalogu | `dev` | `pinned` 0.5.0 | Uwagi |
|---|---|---|---|---|
| `FA3-PAY-005.lab-payment-cash` | `FormaPlatnosci=1` (Gotówka) + `TerminPlatnosci` (+14 dni) | `PASS` | `PASS` | Istniejący przypadek kategorii `PAY` |
| `FA3-XSD-010.lab-no-bom-lf` | `FormaPlatnosci=6` (Przelew) + `TerminPlatnosci` (+30 dni) | `PASS` | `PASS` | Inny termin (+30 dni), bez BOM |
| `FA3-VAT-001` / pozostałe VAT i FX | `FormaPlatnosci=6` + `TerminPlatnosci` (+14 dni) | `PASS` | `PASS` (PLN) / `UNSUPPORTED_EXPECTED` (FX/MPP) | Brak regresji |
| `FA3-COR-002.SC011` | `payment: null` (brak `Platnosc`), `RodzajFaktury=KOR` | `UNSUPPORTED_EXPECTED` | `UNSUPPORTED_EXPECTED` | Odrzucane z powodu `RodzajFaktury=KOR` (poza zakresem) |
| Warianty nieobecne w katalogu 65 (wiele terminów, `TerminOpis`, wiele rachunków, `SWIFT`/`NazwaBanku`/`OpisRachunku`/`RachunekWlasnyBanku`, `RachunekBankowyFaktora`, `Zaplacono`, `ZaplataCzesciowa`, `PlatnoscInna`) | Pokryte lokalnymi syntetycznymi fixture'ami w `tests/test_payment_parser.py` i `tests/test_payment_templates.py` (bez rozbudowy katalogu 65 scenariuszy) | `PASS` | `UNSUPPORTED_EXPECTED` | Pełna kwalifikacja jednostkowa + XML–HTML + Playwright |
