# render-doc 0.6.0 — kandydat lokalny zakwalifikowany do decyzji o wydaniu (2026-12-30)

Zadania: `RENDER-DOC-RELEASE-06-01`, `RENDER-DOC-WHEEL-QUALIFICATION-01`, `RENDER-DOC-RELEASE-06-02`.
**Bez tagu Git, bez GitHub Release i bez publikacji pakietu do rejestru.**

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

| Etap | Status | Dowód / uwaga |
|---|---|---|
| Przygotowanie pakietu `0.6.0` | **PASS** | Commit `dae1b107f37f58df735da2965f11fe5ca2346064`; `606 PASS / 1 SKIP` (test QR z `cv2`); domyślny Ruff `0.17.8`: `All checks passed!`; build `wheel` (`54372` B, SHA-256 `a1584643d88f445b8177aaa0fdbb09f2e5cb08a1876a938eadac0de0164db4ac`) i `sdist` (`112951` B, SHA-256 `d152320bdaf8e669a3ef7b1769ac11acaaee485ce9c9b52ec85f4f04bc7adf0f`). |
| Kwalifikacja kodu `dev 0.6.0` | **PASS** | Kampania MCP `RENDERER-REGRESS-20261230-210356-D33ADF` (macierz `2026-12-30.7`, `444` prób): slot `dev` (`dae1b10`) **74/74 per szablon (`222/222 PASS`, `339/339` semantyki, `0` regresji)**; `pinned 0.5.0` bez zmian (`117/222 PASS`, 6 wcześniejszych `UNSUPPORTED_UNEXPECTED`). |
| Kwalifikacja zainstalowanego wheel `0.6.0` | **QUALIFIED** | `RENDER-DOC-WHEEL-QUALIFICATION-01`: czyste izolowane venv (`render_doc.__version__ == "0.6.0"`, `importlib.metadata.version == "0.6.0"`, import z `site-packages` bez checkoutu, SHA-256 zgodny). Kampania `RENDERER-REGRESS-20261230-223438-2F1E13` (baseline `205558-51B302`, izolowany `KSEF_VALIDATION_LAB_DATA_DIR`, istniejące CLI `--sync` i adapter — nie żywy MCP HTTP `8794`): slot `dev` (wheel `0.6.0`) **74/74 `default`, 74/74 `classic`, 74/74 `ksef`, `222/222 PASS`, `0` `FAIL`, `0` `UNSUPPORTED_UNEXPECTED`, `0` regresji**; kontrole semantyczne łącznie **`339/339 PASS`** (`222/222` wheel + `117/117` pinned). Cała kampania ma status `FAIL` wyłącznie przez 6 wcześniejszych `UNSUPPORTED_UNEXPECTED` w niezmienionym `pinned 0.5.0`. |
| Formalne wydanie (`tag` / `Release` / `PyPI`) | **PENDING (nieopublikowane)** | Brak tagu `v0.6.0`, brak GitHub Release, brak publikacji na PyPI / w zewnętrznym rejestrze; oczekuje na formalną decyzję właściciela. |

Ograniczenia:
- Validation Lab nadal obsługuje wyłącznie tryby `dev` i `pinned` (brak trzeciego trybu `candidate` dla równoległego uruchomienia 3 wersji bez zmiany architektury).
- Wersja `pinned 0.5.0` w środowisku integracyjnym pozostaje niezmieniona do osobnej decyzji właściciela.
- `report.json` nie zapisuje per-próba `render_doc_module_path` ani `python_executable`; ścieżki importu wheel potwierdzono bezpośrednim wywołaniem adaptera w tym samym izolowanym środowisku.
- Pakiet nie został opublikowany.
