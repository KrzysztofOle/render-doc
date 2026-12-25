# render-doc 0.5.0 — kandydat lokalny (2026-12-25)

Zadanie: `MVP-DKF-WRITER-RENDER-DOC-EXPANSION-01`. Bez tagu, Release i publikacji pakietu.

## Obsługiwane pola FA(3)

| Pole FA(3) | Warianty przyjmowane | Prezentacja |
|---|---|---|
| `Fa/FaWiersz/P_10` | jedna liczba na wiersz | kolumna „Rabat / obniżka” tylko, gdy występuje; bez przeliczania i bez ponownego odejmowania od `P_11` |
| `Fa/FaWiersz/Indeks`, `GTIN`, `PKWiU` | niepusta pojedyncza wartość | pod nazwą pozycji, każda z własną etykietą |
| `Podmiot1/2/DaneKontaktowe` | do 3 wpisów, `Email` i/lub `Telefon` | w karcie tego podmiotu, w kolejności źródła |
| `Podmiot1/2/AdresKoresp` | `KodKraju`, `AdresL1`, `AdresL2` | w karcie tego podmiotu |
| `Fa/P_1M` | jedna wartość | „Miejsce wystawienia” |
| `Fa/WZ` | do 1000 wartości | „Dokumenty WZ”, kolejność źródła |
| `Fa/WarunkiTransakcji/Umowy`, `Zamowienia` | do 100; numer i/lub data | „Umowy”, „Zamówienia” |
| `Stopka/Informacje/StopkaFaktury` | do 3 | sekcja „Stopka faktury” |
| `Fa/DodatkowyOpis/NrWiersza` | numer istniejącej pozycji | „Klucz (pozycja N)” |
| `Fa/FaWiersz/P_11Vat` | stawki 23/8/5 (od `8193bd3`, teraz w wersji) | kolumna „Kwota VAT” |

Nadal odrzucane, także jako element obok obsługiwanych: `CN`, `Stopka/Rejestry`, pozostałe dzieci
`WarunkiTransakcji` (partie, warunki dostawy, transport, kurs, pośrednik), `GLN` w adresie,
`P_9B`/`P_11A` (ceny brutto), `Podmiot3`, korekty, zaliczki, waluty inne niż PLN.

## Kontrakt i szablony

- Publiczne API i sygnatura `render_fa3_html` bez zmian; zmienia się zakres przyjmowanych dokumentów.
- Wszystkie trzy szablony (`default`, `classic`, `ksef`) prezentują nowe pola.
- Dla dokumentu bez tych pól HTML różni się od 0.4.0 wyłącznie numerem wersji w stopce
  technicznej (sprawdzone na pięciu przykładach × trzy szablony).
- Wartości są escapowane; adresy e-mail nie stają się odnośnikami.

## Kwalifikacja offline

- `pytest`: 246 PASS, 1 SKIP. Nowe: `tests/test_fa3_optional_fields.py`; kontrola źródło↔HTML
  rozszerzona o nowe pola i przykład `06`.
- Łączny dokument testowy przechodzi XSD FA(3) 1-0E.
- Zrzuty Edge headless trzech szablonów, w tym długie kwoty i 50-znakowy indeks: czytelne.
- Ruff: jedno wcześniejsze `ISC004` w `tests/test_renderer.py`; pokrycie nie było mierzone.


## Kwalifikacja w integracji (KSeF Optima Connector, LAP_KOL, LAB, 2026-12-25)

- Cztery syntetyczne faktury KSeF DEMO przeszły przez usługę do `DKF_Html`; natywny podgląd Optimy
  2027.0.1.7393 (bez licencji) pokazuje nowe pola w szablonie `ksef`, ze zrzutami ekranu.
- Szablony `default` i `classic` sprawdzone tylko offline.
- Względem wcześniej przypiętego `9f0c831` wynik zawiera dodatkowo cztery reguły CSS
  `.line-vat-items` z obsługi `P_11Vat`; bez `P_11Vat` nie zmieniają wyglądu.
