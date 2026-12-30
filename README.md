# render-doc

## Projektowa baza wiedzy — Codex Knowledge

[ai-knowledge-base](https://github.com/KrzysztofOle/ai-knowledge-base) jest docelowym repozytorium kodu i dokumentacji projektowej Codex Knowledge; [CURRENT_WORK.md](https://github.com/KrzysztofOle/ai-knowledge-base/blob/main/CURRENT_WORK.md) opisuje stan migracji. Centralny Core/MCP jest wdrożony na T630 w syntetycznym LAB z nowego repo (37b9638, LIVE PASS 2026-12-04). ai-project-templates zachowuje centralne szablony i historyczny kod; odrębny pilot NiceGUI i pozostałe lokalne instalacje nie są objęte tym przełączeniem. Real store NO-GO. Nie zmieniaj konfiguracji MCP, routingu, pakietu `codex_knowledge`, bindingów, identyfikatorów magazynów ani grantów na podstawie zmiany odnośnika. To odnośnik dla pracy agentów, nie nowa zależność wykonawcza render-doc ani zgoda na udostępnianie dokumentów.

Samodzielny pakiet Python do lokalnego renderowania ograniczonego profilu
podstawowej faktury KSeF FA(3) do kompletnego HTML. Renderowanie działa
offline i nie wymaga KSeF_2 ani Comarch ERP Optima.

## Kandydat 0.6.0

Rozszerza profil FA(3) o faktury walutowe (`EUR`/`USD`/ISO 4217, `P_14_*W`, `KursWaluty`,
`P_6A`, `KursUmowny`), MPP (`P_18A`) i załącznik nr 15 (`P_12_Zal_15`), złożone płatności,
ceny i wartości brutto (`P_9B`/`P_11A`), identyfikatory kontrahentów UE/pozaunijnych,
faktury korygujące (`KOR`), zaliczkowe i rozliczeniowe (`ZAL`/`ROZ` z fail-closed dla
12 nieparsowanych pól `ZamowienieWiersz`), stawki historyczne i specjalne (`22`/`7`/`4`/`3`,
`oo`, `np I`, `np II`, `P_18=1`), procedury OSS i marży oraz akcyzę (`KwotaAkcyzy`,
`ZwrotAkcyzy=1`). Publiczne API bez zmian. Pakiet wheel `0.6.0` (SHA-256 `a1584643…`)
przeszedł izolowaną kwalifikację (`222/222 PASS`, `0` regresji; bez tagu, GitHub Release
i publikacji PyPI). [Opis wydania 0.6.0](docs/release-0.6.0_PL.md).

## Kandydat 0.5.0

Dodaje prezentację `P_10`, `Indeks`/`GTIN`/`PKWiU`, kontaktów i adresu korespondencyjnego stron,
`P_1M`, `WZ`, umów i zamówień, `Stopka/Informacje` oraz `DodatkowyOpis` przypisany do pozycji.
Publiczne API bez zmian. [Macierz pól i kwalifikacja](docs/release-0.5.0_PL.md).

## Kandydat 0.4.0

Rozszerza `render_fa3_html` o prezentację aktywnego zwolnienia z podstawą
`P_19A`, `P_19B` albo `P_19C`. Tabela VAT szablonu `ksef` pokazuje brutto
równe netto w grupach 0% i `zw`. Szablony, parametry API, rodzaje błędów
i licencja Apache-2.0 pozostają zgodne z 0.2.0.
Kandydat jest przeznaczony do lokalnej kwalifikacji. Jego HTML nadal wymaga
osobnej kwalifikacji, jeśli ma zostać użyty jako `DKF_Html` Optimy.

## Obsługiwany zakres

Obsługiwany profil obejmuje dokument z nagłówkiem FA(3), podstawową fakturę
`RodzajFaktury=VAT`, fakturę korygującą `RodzajFaktury=KOR`, zaliczkową `RodzajFaktury=ZAL` oraz rozliczeniową `RodzajFaktury=ROZ`, walutę PLN oraz waluty obce ISO 4217 (`TKodWaluty`,
w szczególności EUR i USD) oraz wiele pozycji ze stawkami VAT 23%, 22%, 8%, 7%, 5%, 4%, 3%,
0%, `zw` (sprzedaż zwolniona), `np I` (poza terytorium kraju), `np II` (art. 100 ust. 1 pkt 4),
`oo` (odwrotne obciążenie) oraz procedurę OSS (`P_12_XII`, `P_13_5` i opcjonalne `P_14_5`
w walucie źródłowej bez przeliczania). Warianty 0% są rozróżniane jako `0 KR` (sprzedaż
krajowa), `0 WDT` (wewnątrzwspólnotowa dostawa towarów) i `0 EX` (eksport). Wyświetla numer
`P_2`, datę wystawienia `P_1`, nazwę oraz identyfikatory podatkowe stron z `Podmiot1`
i `Podmiot2`:
- `Podmiot1`: `NIP` oraz opcjonalny `PrefiksPodatnika` (kody UE `TKodyKrajowUE`,
  prezentowany jako „Prefiks VAT UE: …” wyłącznie gdy występuje w źródle, bez
  dopisywania go do `NIP`);
- `Podmiot2`: polski `NIP`, unijny identyfikator VAT UE (`KodUE` + `NrVatUE`,
  prezentowany jako „VAT UE: {KodUE} {NrVatUE}”), zagraniczny identyfikator
  podatkowy (`NrID` z opcjonalnym `KodKraju`, prezentowany jako „ID podatkowe
  ({KodKraju}): {NrID}” lub „ID podatkowe: {NrID}” bez zgadywania kraju) albo
  znacznik braku identyfikatora (`BrakID=1`, prezentowany jako „Brak identyfikatora
  podatkowego”), przy czym `Nazwa` jest opcjonalna zgodnie z FA(3) XSD;
wszystkie identyfikatory źródłowe są zachowywane bez nieuzasadnionej normalizacji.
W `Podmiot2` wymagane są `JST=2` i `GV=2` (faktura nie dotyczy
jednostki podrzędnej JST ani członka grupy VAT); `1` i inne wartości są
odrzucane, podobnie jak każdy element `Podmiot3`,
opcjonalne pojedyncze linie adresu, opis pozycji `P_7`, ilość `P_8B`, jednostkę
`P_8A`, cenę jednostkową netto `P_9A` i/lub brutto `P_9B`, wartość netto pozycji
`P_11` i/lub brutto `P_11A` (z niezależną prezentacją obu wariantów oraz dokumentów
mieszanych, bez automatycznego przeliczania netto↔brutto i bez zerowania braków;
zobacz [macierz pokrycia netto/brutto](docs/gross-net-fa3-coverage-matrix_PL.md)),
źródłowy numer `NrWierszaFa`, stawkę `P_12`, opcjonalną datę dostawy/usługi pozycji `P_6A`
(wyłącznie jako data dostawy, bez utożsamiania z datą kursu) oraz opcjonalny kurs
waluty pozycji `KursWaluty` z zachowaniem pełnej skali `Decimal`, kolejności źródłowej,
duplikatów i braków (`—`). Kandydat po 0.4.0 pokazuje także opcjonalne
`P_11Vat` jako osobną kwotę VAT pozycji dla stawek 23/8/5 we wszystkich
trzech szablonach; brak pola pozostaje pustą informacją (—), bez wyliczania.
Kwoty grup i P_15 pochodzą ze źródła. Nie jest to walidacja arytmetyczna ani
kwalifikacja DKF. Testy kandydata należy uruchomić przed wydaniem/adopcją.
Podsumowanie pokazuje netto i VAT w walucie faktury z grup wspólnych FA(3)
`P_13_1`/`P_14_1` (23%/22%), `P_13_2`/`P_14_2` (8%/7%), `P_13_3`/`P_14_3` (5%) i `P_13_4`/`P_14_4` (4%/3%),
a także `P_13_5` / opcjonalne `P_14_5` (OSS) oraz — dla
faktur w walucie obcej — źródłowe kwoty VAT w PLN z opcjonalnych pól `P_14_1W`,
`P_14_2W`, `P_14_3W`, `P_14_4W` (zabronionych dla PLN, nigdy nieprzeliczanych i nieuzupełnianych
zerem). Dla wariantów 0%, `zw`, `np I`, `np II`, `oo` i procedury marży pokazuje wartości z
`P_13_6_1..3`, `P_13_7`, `P_13_8`, `P_13_9`, `P_13_10`, `P_13_11`. FA(3) nie definiuje dla tych
kategorii sumarycznych pól VAT. Należność ogółem jest prezentowana z `P_15`
bez przeliczania. W pozycjach obsługiwana jest opcjonalna kwota akcyzy `FaWiersz/KwotaAkcyzy`
oraz znacznik `Fa/ZwrotAkcyzy=1` (bez podwójnego doliczania i bez przeliczania waluty).
W `WarunkiTransakcji` obsługuje także parę `KursUmowny` i
`WalutaUmowna` jako osobny wiersz kursu umownego. Szczegóły historycznego etapu FX:
[macierz pokrycia FX](docs/fx-fa3-coverage-matrix_PL.md).

To ograniczony profil, a nie walidator XSD ani pełna obsługa FA(3). Renderer
prezentuje opcjonalne `P_6` jako osobną datę dostawy lub wykonania usługi,
zachowując je także wtedy, gdy jest równe `P_1`. W sekcji `Adnotacje` obsługuje
mechanizm podzielonej płatności (`P_18A=1` wyświetlane jako „Mechanizm podzielonej
płatności”, `P_18A=2` nieaktywne) oraz na poziomie pozycji opcjonalny znacznik
załącznika nr 15 (`FaWiersz/P_12_Zal_15=1`, prezentowany jako „Załącznik nr 15”
wyłącznie przy oznaczonych pozycjach — niezależnie od `P_18A`, bez automatycznego
wyprowadzania obowiązku MPP z kwoty ani z kategorii towaru). W `Adnotacje` obsługiwane
są ponadto odwrotne obciążenie (`P_18=1`), procedura marży (`PMarzy` z podtypami
`P_PMarzy_2`, `P_PMarzy_3_1`, `P_PMarzy_3_2`, `P_PMarzy_3_3`) oraz zwolnienie (`P_19=1` z
podstawą `P_19A`, `P_19B` lub `P_19C`). Pozostałe oznaczenia `Adnotacje`
(`P_16`, `P_17`, `P_23`, `NoweSrodkiTransportu/P_22N`) pozostają ściśle weryfikowane
jako nieaktywne. Dla `P_19=1` i pozycji
`zw` wyświetla dokładny tekst oraz rodzaj jednej podstawy prawnej `P_19A`,
`P_19B` lub `P_19C`. Odrzuca pustą podstawę, kilka podstaw i sprzeczny
znacznik `P_19N`. Dotychczasowy podgląd źródeł z `P_19N=1` pozostaje dostępny.
Renderer prezentuje wpisy `DodatkowyOpis`
złożone z `Klucz` i `Wartosc`, opcjonalnie z `NrWiersza` wskazującym istniejącą pozycję.
W `Platnosc` obsługuje pełny zadeklarowany profil płatności FA(3) w kolejności XSD:
informację o dokonanej zapłacie (`Zaplacono=1` + `DataZaplaty`), oznaczenie i listę
płatności częściowych (`ZnacznikZaplatyCzesciowej` 1/2 + `ZaplataCzesciowa` 1..100
z kwotą, datą i opcjonalną formą płatności — bez utożsamiania z zaliczką i bez
wyliczania pozostałego salda), wiele terminów płatności (`TerminPlatnosci` 0..100
z opcjonalnym `Termin` i/lub `TerminOpis`: `Ilosc`/`Jednostka`/`ZdarzeniePoczatkowe`,
bez podstawiania daty wystawienia i bez wyliczania daty z opisu), formy płatności
`FormaPlatnosci` (kody `1`–`7`) albo opisową formę `PlatnoscInna=1` + `OpisPlatnosci`,
wiele rachunków bankowych sprzedawcy (`RachunekBankowy` 0..100) oraz rachunki faktora
(`RachunekBankowyFaktora` 0..20) z pełnymi szczegółami `TRachunekBankowy` (`NrRB`,
`SWIFT`, `RachunekWlasnyBanku`, `NazwaBanku`, `OpisRachunku`). Zachowuje kolejność
źródłową, duplikaty oraz zwarty wygląd dla zwykłych faktur z pojedynczym terminem i
rachunkiem. `Skonto`, `LinkDoPlatnosci` i `IPKSeF` pozostają poza zakresem i są
odrzucane (`UnsupportedDocumentError`). Macierz pokrycia:
[macierz pokrycia płatności FA(3)](docs/payment-fa3-coverage-matrix_PL.md).
Dla faktur korygujących (`RodzajFaktury=KOR`) obsługiwana jest sekcja
`Dane faktury korygowanej`: opcjonalne `PrzyczynaKorekty`, `TypKorekty` (`1`–`3`),
`OkresFaKorygowanej`, `NrFaKorygowany`, jedna lub wiele referencji
`DaneFaKorygowanej` (`DataWystFaKorygowanej`, `NrFaKorygowanej` oraz `NrKSeF=1` +
`NrKSeFFaKorygowanej` albo `NrKSeFN=1` jako „Poza KSeF”) oraz znacznik pozycji
`FaWiersz/StanPrzed=1` prezentowany z kolumną `Stan` („Przed korektą” / „Po korekcie”),
bez ukrywania lub przeliczania wierszy i z zachowaniem ujemnych kwot źródłowych.
Elementy korekty są odrzucane na zwykłych fakturach `VAT`.
Dla faktur zaliczkowych (`RodzajFaktury=ZAL`) i rozliczeniowych (`RodzajFaktury=ROZ`)
obsługiwane są elementy `ZaliczkaCzesciowa` (`P_6Z`, `P_15Z`, opcjonalny `KursWalutyZW`),
`FakturaZaliczkowa` (`NrKSeFFaZaliczkowej` albo `NrKSeFZN=1` + `NrFaZaliczkowej`),
`Zamowienie` (`WartoscZamowienia` i `ZamowienieWiersz` — obsługiwane pola:
`NrWierszaZam`, `P_7Z`, `P_8AZ`, `P_8BZ`, `P_9AZ`, `P_11NettoZ`, `P_11VatZ`, `P_12Z`;
nieobsługiwane pola `*Z`, w tym `UU_IDZ`, `IndeksZ`, `GTINZ`, `PKWiUZ`, `CNZ`, `PKOBZ`,
`P_12Z_XII`, `P_12Z_Zal_15`, `GTUZ`, `ProceduraZ`, `KwotaAkcyzyZ`, `StanPrzedZ`, są
jawnie odrzucane błędem `UnsupportedDocumentError`, w tym dla `ZAL`/`ROZ` bez `FaWiersz`)
oraz `Rozliczenie` (`Obciazenia`, `SumaObciazen`, `Odliczenia`, `SumaOdliczen`,
`DoZaplaty` albo `DoRozliczenia`), bez samodzielnego wyliczania brakujących kwot i bez
dublowania zaliczek jako nowej sprzedaży w `P_15`. Elementy zaliczek/rozliczenia są
odrzucane na fakturach `VAT` i `KOR`.
Odrzuca niepoprawne kody walut, nieobsługiwane stawki i warianty 0%, pozostałe rodzaje faktury (`UPR`, `KOR_ZAL`, `KOR_ROZ`),
nieprawidłowe kombinacje identyfikatorów nabywcy, dodatkowe pola i warianty, które
mogłyby zmienić znaczenie prezentacji. Nie obsługuje faktur uproszczonych, `Podmiot1K`/`Podmiot2K`,
`Podmiot3`, `PodmiotUpowazniony`, `Zalacznik`, `OkresFa`, `Skonto`, `LinkDoPlatnosci`, `IPKSeF`, `Stopka/Rejestry`
ani kategorii VAT poza wskazanymi powyżej. Pola dodane w 0.5.0 opisuje
[macierz](docs/release-0.5.0_PL.md). Pozostałe struktury KSeF i warianty danych dodatkowych są odrzucane.
HTML jest samowystarczalny, używa osadzonego CSS, nie zawiera JavaScriptu ani zasobów
zewnętrznych. Nie deklarujemy zgodności z generatorem MF ani z polem
`CDN.DokumentyKSeF.DKF_Html` Optimy.

## Instalacja

W Pythonie 3.10 lub nowszym, w katalogu repozytorium:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

Pakiet wymaga `lxml >=5.0,<7` (BSD-3-Clause) oraz `qrcode[pil] >=8,<9`
(BSD-3-Clause, z biblioteką obrazów Pillow — HPND; generowanie PNG QR
jest lokalne, bez zewnętrznej usługi). libxml2 i libxslt są na licencji
MIT. Szczegóły licencji dołączonych bibliotek mogą zależeć od dystrybucji
`lxml`; oficjalne koła binarne mogą też zawierać m.in. zlib i iconv. Zobacz
[wykaz licencji lxml](https://github.com/lxml/lxml/blob/master/LICENSES.txt).
Do uruchomienia z wcześniej zainstalowanym `lxml` można
zainstalować checkout bez pobierania zależności przez `python -m pip install
--no-deps -e .`.

## API

```python
from pathlib import Path

from render_doc import render_fa3_html

html = render_fa3_html(Path("faktura.xml").read_bytes())
Path("faktura.html").write_text(html, encoding="utf-8")
```

Opcjonalnie numer KSeF można przekazać jako metadane od wywołującego. Poniższy
przykład używa wyłącznie syntetycznego numeru testowego, nie rzeczywistego numeru
KSeF:

```python
from render_doc import render_fa3_html

html = render_fa3_html(
    xml_bytes,
    ksef_number="5860000000-20261014-TEST",  # wartość syntetyczna
)
```

Bez parametru `ksef_number` renderer zachowuje dotychczasowe zachowanie i wynik.
Numer pochodzi od wywołującego; renderer nie odczytuje go z XML ani nie
komunikuje się z KSeF.

Wygląd można jawnie wybrać przez `template="classic"` albo `template="ksef"`.
`default` jest wartością domyślną, `classic` to zwarty układ księgowy, a `ksef`
to osobny, zbliżony do MF układ wydruku A4 (nagłówek KSeF, tabele pozycji i VAT,
płatności, dane kontrahentów). Każdy podgląd zawiera pod treścią faktury
techniczną stopkę z wersją pakietu `render-doc`, faktycznie użytym szablonem i
strukturą wejściową `KSeF FA(3)`. Stopka jest widoczna w HTML i na wydruku,
nie należy do faktury i nie zmienia parsera, walidacji ani obliczeń.
Kolumna brutto według stawki jest informacyjną sumą netto i VAT z XML
(dla stawki 0%, `zw`, `np`, `oo` i marży równa wartości z XML; dla OSS bez opcjonalnego `P_14_5` pokazuje `—`); należność ogółem pochodzi z `P_15`.
Wszystkie trzy szablony używają tej samej etykiety `Kwota należności ogółem` dla `P_15` (oddzielnie od `Rozliczenie/DoZaplaty` i `DoRozliczenia`).
Zamierzone różnice formatowania między szablonami: `default` używa kropki dziesiętnej i dat ISO (`YYYY-MM-DD`), `classic` formatu PL (`1 000,00`) i dat ISO, a `ksef` formatu PL, dat `DD.MM.YYYY` oraz zawsze jawnie pokazuje walutę (także dla PLN).
Szablon `ksef` może wygenerować lokalnie QR **KOD I** i klikalny URL,
ale wyłącznie po jawnym przekazaniu metadanych przyjętej faktury:
`KsefVerification(environment="TEST"|"DEMO"|"PROD", ksef_number=...)`.
Bez tych metadanych nie emituje żadnego QR ani pozornego potwierdzenia.
KOD II (certyfikat i klucz prywatny) nie jest implementowany.

Przykład publicznego API (XML musi zawierać **niezmienione bajty otrzymane z
KSeF**, a numer musi pochodzić z potwierdzonego odbioru — nie z XML):

```python
from pathlib import Path
from render_doc import KsefVerification, render_fa3_html

original_xml = Path("oryginalna-faktura-fa3.xml").read_bytes()
verification = KsefVerification(
    environment="DEMO",
    ksef_number="0000000000-20261109-SYNTHETIC",  # tylko przykład!
)
html = render_fa3_html(original_xml, template="ksef", verification=verification)
Path("podglad-z-qr.html").write_text(html, encoding="utf-8")
```

Adres w QR ma postać `https://qr-<środowisko>.ksef.mf.gov.pl/invoice/NIP/DD-MM-RRRR/SHA256_BASE64URL`;
dla PROD bazą jest `https://qr.ksef.mf.gov.pl`, a hash jest liczony z
**dokładnych bajtów wejściowego XML**, bez ponownej serializacji. QR jest osadzony
w HTML jako PNG `data:image/png;base64`, bez JavaScript i pobierania obrazów.
Dopuszczalny link HTTPS otwiera się tylko po kliknięciu lub zeskanowaniu.
**Wygenerowanie QR nie oznacza, że KSeF potwierdził dokument.**
Bez `KsefVerification` także `template="ksef"` zachowuje wariant bez QR.
`default` i `classic` nie mogą otrzymać `verification`. Informacja techniczna
o szablonie jest wyświetlana również wtedy, gdy podgląd `ksef` nie zawiera QR.

Nie deklaruje zgodności 1:1 z PDF MF lub `DKF_Html` Optimy.

Publiczne API przyjmuje bytes. `InvalidXmlError` oznacza błąd parsowania lub
odrzucony DTD, a `UnsupportedDocumentError` — dokument poza obsługiwanym
profilem. Oba wyjątki oraz bazowy `RenderDocError` są dostępne z `render_doc`.
Parser nie pobiera zewnętrznych encji ani zasobów sieciowych.

## CLI

```sh
render-doc faktura.xml --output faktura.html --template classic
```

Opcja `--template` przyjmuje `default`, `classic` lub `ksef` i domyślnie
wybiera dotychczasowy wygląd `default`. Dla układu MF-podobnego użyj:

```sh
render-doc faktura.xml --output faktura-ksef.html --template ksef
```

W celu wygenerowania KOD I wymagane są **obie** dodatkowe opcje:
```sh
render-doc oryginalna-faktura-fa3.xml --output faktura-z-qr.html \
  --template ksef --qr-environment DEMO \
  --ksef-number 0000000000-20261109-SYNTHETIC
```
Przykładowy numer jest sztuczny; wygenerowany link nie będzie dowodem istnienia
faktury. CLI odrzuca niepełne metadane QR.
CLI odczytuje wyłącznie wskazany lokalny XML i zapisuje HTML jako UTF-8.

Zestaw sześciu syntetycznych przykładów FA(3) z XML i HTML znajduje się w
[`docs/examples/classic/index.html`](docs/examples/classic/index.html).

## Testy

Testy repozytorium używają syntetycznego dokumentu i nie potrzebują sieci ani
prawdziwych faktur:

```sh
python -m pytest -q
```

Test `tests/test_source_html_consistency.py` niezależnie odczytuje oczekiwane
wartości z oryginalnych XML sześciu przykładów i porównuje je z właściwymi
sekcjami szablonu `ksef`: stronami, każdą pozycją, podsumowaniem stawek,
płatnościami/rachunkami i dodatkowymi opisami. Dodatkowo adaptuje istniejący
jednopozycyjny XML w pamięci do wariantu 5% i `zw`; nie dodaje nowych fixture’ów.
Sprawdza `P_12`, wszystkie pola pozycji, podstawę i kwotę VAT z `P_13_3`/
`P_14_3`, sprzedaż zwolnioną z `P_13_7`, `P_15` oraz właściwe wiersze
podsumowania bez fikcyjnego VAT dla `zw`. Testy mutacyjne wykrywają zmianę obu
kwot, zmianę wartości sprzedaży zwolnionej, zamianę kompletnych danych stron,
zmiany NIP-u i pozycji, brak rachunku oraz typ spoza obsługiwanego profilu.
Jest to porównanie wybranych pól z właściwymi sekcjami HTML, a nie pełna
walidacja FA(3). Uruchom celowaną kontrolę poleceniem:

```sh
python -m pytest -q tests/test_source_html_consistency.py
```

PASS dotyczy sześciu wersjonowanych syntetycznych fixture'ów i wskazanych
asercji; nie jest walidacją XSD ani dowodem kompletności dla wszystkich
faktur FA(3). Nieobsługiwane typy (`UPR`, `KOR_ZAL`, `KOR_ROZ`) oraz pozostałe
nieobsługiwane struktury (w tym 12 nieparsowanych pól `ZamowienieWiersz`) są
jawnie odrzucane (`UnsupportedDocumentError`). Kontrola treści HTML nie kwalifikuje pola `DKF_Html` w Optimie.

Pojedynczą lokalną parę można sprawdzić prywatnym narzędziem QA z katalogu
repozytorium (PowerShell i inne powłoki używają tej samej składni):

```sh
python tests/test_source_html_consistency.py --xml faktura.xml --html faktura.html
```

`PASS SOURCE_FIELDS_MATCH` oznacza zgodność pól objętych asercjami i
obsługiwany profil render-doc. `FAIL` oznacza błąd odczytu/XML albo
niezgodność HTML; `UNSUPPORTED` oznacza profil lub wariant odrzucony przez
renderer. Kody przyczyn są krótkie i nie zawierają danych z dokumentu.
Narzędzie czyta oba pliki lokalnie, nie zapisuje raportów ani kopii, nie łączy
się z usługami i nie ujawnia wartości faktury w komunikatach. Jest to prywatny
mechanizm QA w testach, nie publiczne API ani komenda pakietu. Kontrola nie
waliduje XSD, QR, autentyczności dokumentu ani kompletności całej FA(3); używaj
wyłącznie dokumentów, do których masz prawo dostępu.

## Źródła i licencje

Mapowanie pól oparto na [oficjalnej broszurze FA(3) Ministerstwa Finansów](https://ksef.podatki.gov.pl/media/jknpcymf/broszura-informacyjna-dotyczaca-struktury-logicznej-fa-3-04032026.pdf).
Oficjalna strona [wzoru FA(3) w CRWDE](https://crd.gov.pl/wzor/2025/06/25/13775/)
udostępnia także odnośnik do `styl.xsl`; jego zawartości, licencji i zachowania
nie zweryfikowano, więc renderer nie używa ani nie kopiuje tego pliku. Projekt
jest na licencji Apache 2.0; zależności runtime to `lxml` oraz
`qrcode[pil]` wraz z Pillow do generowania PNG.
