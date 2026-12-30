# render-doc 0.6.0 — kandydat lokalny (2026-12-30)

Zadanie: `RENDER-DOC-RELEASE-06-01`. Bez tagu, GitHub Release i publikacji pakietu do rejestru.

## Zakres zmian względem 0.5.0

Publiczne API (`render_fa3_html`, `KsefVerification`, `RenderDocError`, `InvalidXmlError`,
`UnsupportedDocumentError`) i sygnatury pozostają bez zmian.

Nowe możliwości FA(3) włączone w 0.6.0 (we wszystkich 3 szablonach `default`, `classic`, `ksef`):

| Obszar | Zadanie źródłowe | Zakres |
|---|---|---|
| Waluty obce (FX) | `RENDER-DOC-FA3-FX-01` | `TKodWaluty` (m.in. EUR, USD), `P_14_*W`, `KursWaluty`, `P_6A`, `KursUmowny`/`WalutaUmowna` |
| MPP i Załącznik nr 15 | `RENDER-DOC-FA3-MPP-01` | `Adnotacje/P_18A=1`, `FaWiersz/P_12_Zal_15=1` |
| Złożone płatności | `RENDER-DOC-FA3-PAYMENT-01` | `Zaplacono`, `ZaplataCzesciowa`, wiele `TerminPlatnosci`/`TerminOpis`, `PlatnoscInna`/`OpisPlatnosci`, rachunki sprzedawcy i faktora |
| Ceny i wartości brutto | `RENDER-DOC-FA3-GROSS-NET-01` | `P_9B`, `P_11A` niezależnie od `P_9A`/`P_11` (w tym dokumenty mieszane) |
| Kontrahenci UE i pozaunijni | `RENDER-DOC-FA3-FOREIGN-PARTIES-01` | `Podmiot1/PrefiksPodatnika`, `Podmiot2` (`KodUE`/`NrVatUE`, `KodKraju`/`NrID`, `BrakID=1`, opcjonalna `Nazwa`) |
| Korekty `KOR` | `RENDER-DOC-FA3-CORRECTIONS-01` | `DaneFaKorygowanej`, `PrzyczynaKorekty`, `TypKorekty`, `OkresFaKorygowanej`, `NrFaKorygowany`, `StanPrzed=1` |
| Zaliczki i rozliczenia `ZAL`/`ROZ` | `RENDER-DOC-FA3-ADVANCES-01` | `ZaliczkaCzesciowa`, `FakturaZaliczkowa`, `Zamowienie`/`ZamowienieWiersz` (fail-closed dla 12 nieparsowanych pól `*Z`), `Rozliczenie` |
| Stawki historyczne i specjalne | `RENDER-DOC-FA3-TAX-RATES-01` | `22`, `7`, `4`, `3`, `oo`, `np I`, `np II`, `Adnotacje/P_18=1` |
| OSS i marża | `RENDER-DOC-FA3-OSS-MARGIN-01` | `P_12_XII`, `P_13_5`/opcjonalne `P_14_5`, `PMarzy` i `P_13_11` |
| Akcyza | `RENDER-DOC-FA3-EXCISE-01` | `FaWiersz/KwotaAkcyzy`, `Fa/ZwrotAkcyzy=1` |
| Naprawy audytu P1 | `RENDER-DOC-FA3-QUALITY-FIX-01` | fail-closed `ZamowienieWiersz`, jednolita etykieta `Kwota należności ogółem` dla `P_15` w `classic`, OSS `Brutto* = —` |

Szczegółowe macierze: [`fx-fa3-coverage-matrix_PL.md`](fx-fa3-coverage-matrix_PL.md),
[`payment-fa3-coverage-matrix_PL.md`](payment-fa3-coverage-matrix_PL.md),
[`gross-net-fa3-coverage-matrix_PL.md`](gross-net-fa3-coverage-matrix_PL.md).

## Zależności i wymagania

- Python `>=3.10`
- `lxml>=5.0,<7`
- `qrcode[pil]>=8,<9`
- Licencja: `Apache-2.0`

## Status kwalifikacji i ograniczenia

- Testy jednostkowe i integracyjne offline: `606 PASS, 1 SKIP` (test QR z `cv2`).
- Ruff (domyślny zestaw reguł Ruff 0.17.8): `0` błędów (`All checks passed!`).
- Validation Lab nadal obsługuje wyłącznie tryby `dev` i `pinned` (brak trzeciego trybu `candidate` dla równoległego uruchomienia 3 wersji bez zmiany architektury).
- Wersja `pinned 0.5.0` w środowisku integracyjnym pozostaje niezmieniona do osobnej decyzji właściciela.
- Bez tagu Git, bez GitHub Release i bez publikacji na PyPI.
