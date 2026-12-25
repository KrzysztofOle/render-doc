"""Tests for optional FA(3) lines, contacts, references and footers.

Tests (EN):
- Cover each optional field, their combination, absence and refused shapes.

Testy (PL):
- Obejmują każde pole opcjonalne, ich kombinację, brak i odrzucane kształty.

File: tests/test_fa3_optional_fields.py
"""

from __future__ import annotations

from html.parser import HTMLParser

import pytest
from test_source_html_consistency import assert_supported_source_matches_ksef_html

from render_doc import UnsupportedDocumentError, render_fa3_html

TEMPLATES = ("default", "classic", "ksef")


def _line(number: int, extra_before_net: str = "", identifiers: str = "", *,
          quantity: str = "1", price: str = "100.00", net: str = "100.00",
          line_vat: str = "") -> str:
    vat = f"<P_11Vat>{line_vat}</P_11Vat>" if line_vat else ""
    return (
        f"<FaWiersz><NrWierszaFa>{number}</NrWierszaFa><P_7>Pozycja {number}</P_7>"
        f"{identifiers}<P_8A>szt.</P_8A><P_8B>{quantity}</P_8B><P_9A>{price}</P_9A>"
        f"{extra_before_net}<P_11>{net}</P_11>{vat}<P_12>23</P_12></FaWiersz>"
    )


def _invoice(
    *,
    seller: str = "",
    buyer: str = "",
    header: str = "",
    warehouse: str = "",
    lines: str = "",
    description: str = "",
    terms: str = "",
    footer: str = "",
    totals: tuple[str, str, str] = ("100.00", "23.00", "123.00"),
) -> bytes:
    net, vat, gross = totals
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/">
<Naglowek><KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
<WariantFormularza>3</WariantFormularza><DataWytworzeniaFa>2026-12-25T10:00:00Z</DataWytworzeniaFa></Naglowek>
<Podmiot1><DaneIdentyfikacyjne><NIP>1111111111</NIP><Nazwa>Sprzedawca</Nazwa></DaneIdentyfikacyjne>
<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Sprzedawcy 1</AdresL1></Adres>{seller}</Podmiot1>
<Podmiot2><DaneIdentyfikacyjne><NIP>2222222222</NIP><Nazwa>Nabywca</Nazwa></DaneIdentyfikacyjne>
<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Nabywcy 2</AdresL1></Adres>{buyer}<JST>2</JST><GV>2</GV></Podmiot2>
<Fa><KodWaluty>PLN</KodWaluty><P_1>2026-12-25</P_1>{header}<P_2>FV/R/1</P_2>{warehouse}
<P_13_1>{net}</P_13_1><P_14_1>{vat}</P_14_1><P_15>{gross}</P_15>
<Adnotacje><P_16>2</P_16><P_17>2</P_17><P_18>2</P_18><P_18A>2</P_18A>
<Zwolnienie><P_19N>1</P_19N></Zwolnienie><NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>
<P_23>2</P_23><PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy></Adnotacje>
<RodzajFaktury>VAT</RodzajFaktury>{description}{lines or _line(1)}{terms}</Fa>{footer}
</Faktura>""".encode()


class _Sections(HTMLParser):
    """Collect the visible text of each party card and table row."""

    def __init__(self) -> None:
        super().__init__()
        self.text: list[str] = []
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("style", "script"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.text.append(data.strip())


def _visible(html: str) -> str:
    parser = _Sections()
    parser.feed(html)
    return "\n".join(parser.text)


def _contacts(email: str, phone: str) -> str:
    return (
        f"<DaneKontaktowe><Email>{email}</Email></DaneKontaktowe>"
        f"<DaneKontaktowe><Telefon>{phone}</Telefon></DaneKontaktowe>"
    )


def _combined() -> bytes:
    return _invoice(
        seller=(
            "<AdresKoresp><KodKraju>PL</KodKraju><AdresL1>ul. Korespondencyjna 3</AdresL1>"
            "</AdresKoresp>" + _contacts("sprzedawca@example.invalid", "111000111")
        ),
        buyer=_contacts("nabywca@example.invalid", "222000222"),
        header="<P_1M>Miejscowość Żółć</P_1M>",
        warehouse="<WZ>WZ/2/2026</WZ><WZ>WZ/1/2026</WZ>",
        description=(
            "<DodatkowyOpis><NrWiersza>2</NrWiersza><Klucz>Seria</Klucz>"
            "<Wartosc>A-7</Wartosc></DodatkowyOpis>"
        ),
        lines=(
            _line(1, identifiers="<Indeks>IDX-ĄĘ-01</Indeks>")
            + _line(
                2,
                "<P_10>7.13</P_10>",
                "<GTIN>5900000000001</GTIN><PKWiU>62.01.11.0</PKWiU>",
                quantity="2", price="50.00", net="92.87",
            )
        ),
        terms=(
            "<WarunkiTransakcji><Umowy><DataUmowy>2026-01-05</DataUmowy><NrUmowy>U/9</NrUmowy></Umowy>"
            "<Zamowienia><DataZamowienia>2026-12-01</DataZamowienia><NrZamowienia>ZAM-1</NrZamowienia>"
            "</Zamowienia><Zamowienia><NrZamowienia>ZAM-2</NrZamowienia></Zamowienia></WarunkiTransakcji>"
        ),
        footer=(
            "<Stopka><Informacje><StopkaFaktury>Pierwsza stopka</StopkaFaktury></Informacje>"
            "<Informacje><StopkaFaktury>Druga stopka</StopkaFaktury></Informacje></Stopka>"
        ),
        totals=("192.87", "44.36", "237.23"),
    )


@pytest.mark.parametrize("template", TEMPLATES)
def test_combination_keeps_values_order_and_source_amounts(template: str) -> None:
    html = render_fa3_html(_combined(), template=template)
    text = _visible(html)
    for value in (
        "IDX-ĄĘ-01", "5900000000001", "62.01.11.0", "7", "Miejscowość Żółć",
        "U/9 z dnia 2026-01-05", "ZAM-1 z dnia 2026-12-01", "ZAM-2",
        "Seria (pozycja 2)", "A-7", "ul. Korespondencyjna 3",
    ):
        assert value in text
    for first, second in (
        ("WZ/2/2026", "WZ/1/2026"),
        ("ZAM-1", "ZAM-2"),
        ("Pierwsza stopka", "Druga stopka"),
        ("Pozycja 1", "IDX-ĄĘ-01"),
        ("IDX-ĄĘ-01", "Pozycja 2"),
        ("Pozycja 2", "5900000000001"),
    ):
        assert text.index(first) < text.index(second)
    assert "Indeks: IDX-ĄĘ-01" in text
    assert "GTIN: 5900000000001" in text
    assert "PKWiU: 62.01.11.0" in text
    # The discount is shown from the source and never subtracted again.
    assert "Rabat / obniżka" in text
    assert ("92,87" if template != "default" else "92.87") in text
    assert ("85,74" not in text) and ("85.74" not in text)
    assert ("237,23" if template != "default" else "237.23") in text


def test_ksef_sections_match_the_source_and_detect_a_moved_contact() -> None:
    xml = _combined()
    html = render_fa3_html(xml, template="ksef")
    assert_supported_source_matches_ksef_html(xml, html)
    for original, changed in (
        ("222000222", "999000999"),
        ("IDX-ĄĘ-01", "IDX-OTHER"),
        ("WZ/1/2026", "WZ/3/2026"),
        ("Druga stopka", "Inna stopka"),
        (">7,13<", ">7,31<"),
    ):
        assert html.count(original) == 1
        with pytest.raises(AssertionError):
            assert_supported_source_matches_ksef_html(
                xml, html.replace(original, changed)
            )


@pytest.mark.parametrize("template", TEMPLATES)
def test_contacts_stay_with_their_party(template: str) -> None:
    text = _visible(render_fa3_html(_combined(), template=template))
    seller = text.index("Sprzedawca")
    buyer = text.index("Nabywca", seller + 1)
    for value in ("sprzedawca@example.invalid", "111000111", "ul. Korespondencyjna 3"):
        assert seller < text.index(value) < buyer
    for value in ("nabywca@example.invalid", "222000222"):
        assert text.index(value) > buyer


@pytest.mark.parametrize("template", TEMPLATES)
def test_absent_optional_fields_add_no_sections(template: str) -> None:
    html = render_fa3_html(_invoice(), template=template)
    for marker in (
        "Rabat", "Indeks:", "GTIN:", "Adres korespondencyjny", "E-mail:",
        "Dokumenty i warunki transakcji", "Stopka faktury", "discount-items",
    ):
        assert marker not in html


@pytest.mark.parametrize("template", TEMPLATES)
def test_untrusted_values_are_escaped(template: str) -> None:
    payload = "&lt;script&gt;alert(1)&lt;/script&gt; \"q\" &amp; 'a'"
    xml = _invoice(
        seller=f"<DaneKontaktowe><Email>x@{payload}</Email></DaneKontaktowe>",
        warehouse=f"<WZ>{payload}</WZ>",
        lines=_line(1, identifiers=f"<Indeks>{payload}</Indeks>"),
        footer=f"<Stopka><Informacje><StopkaFaktury>{payload}</StopkaFaktury></Informacje></Stopka>",
    )
    html = render_fa3_html(xml, template=template)
    assert "<script>" not in html
    assert html.count("&lt;script&gt;") == 4


@pytest.mark.parametrize("template", TEMPLATES)
def test_long_values_and_many_lines_are_kept(template: str) -> None:
    footer = "Długa stopka " * 260
    lines = "".join(
        _line(number, "<P_10>1.00</P_10>" if number % 2 else "",
              f"<Indeks>{'I' * 45}{number:05d}</Indeks>",
              net="99.00" if number % 2 else "100.00")
        for number in range(1, 401)
    )
    xml = _invoice(
        lines=lines,
        footer=f"<Stopka><Informacje><StopkaFaktury>{footer}</StopkaFaktury></Informacje></Stopka>",
        totals=("39800.00", "9154.00", "48954.00"),
    )
    html = render_fa3_html(xml, template=template)
    assert f"{'I' * 45}00400" in html
    assert footer.strip() in html
    assert html == render_fa3_html(xml, template=template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_discount_works_with_explicit_line_vat(template: str) -> None:
    xml = _invoice(
        lines=(
            _line(1, "<P_10>10</P_10>", net="90.00", line_vat="20.70")
            + _line(2)
        ),
        totals=("190.00", "43.70", "233.70"),
    )
    text = _visible(render_fa3_html(xml, template=template))
    assert "Rabat / obniżka" in text
    assert "Kwota VAT" in text
    assert ("20,70" if template != "default" else "20.70") in text


@pytest.mark.parametrize(
    "changes",
    [
        {"lines": _line(1, "<P_10>abc</P_10>")},
        {"lines": _line(1, "<P_10>1</P_10><P_10>2</P_10>")},
        {"lines": _line(1, identifiers="<Indeks></Indeks>")},
        {"lines": _line(1, identifiers="<Indeks><x/></Indeks>")},
        {"lines": _line(1, identifiers="<CN>1234</CN>")},
        {"seller": "<DaneKontaktowe/>"},
        {"seller": "<DaneKontaktowe><Fax>1</Fax></DaneKontaktowe>"},
        {"seller": "<DaneKontaktowe><Email>a@b</Email></DaneKontaktowe>" * 4},
        {"seller": "<AdresKoresp><GLN>1</GLN></AdresKoresp>"},
        {"warehouse": "<WZ> </WZ>"},
        {"terms": "<WarunkiTransakcji><NrPartiiTowaru>1</NrPartiiTowaru></WarunkiTransakcji>"},
        {"terms": "<WarunkiTransakcji><Zamowienia/></WarunkiTransakcji>"},
        {"terms": "<WarunkiTransakcji><Umowy><DataUmowy>jutro</DataUmowy></Umowy></WarunkiTransakcji>"},
        {"footer": "<Stopka><Rejestry><KRS>0000000000</KRS></Rejestry></Stopka>"},
        {"footer": "<Stopka><Informacje/></Stopka>"},
        {
            "description": "<DodatkowyOpis><NrWiersza>5</NrWiersza><Klucz>k</Klucz>"
            "<Wartosc>v</Wartosc></DodatkowyOpis>"
        },
    ],
)
def test_shapes_outside_the_profile_are_refused(changes: dict) -> None:
    with pytest.raises(UnsupportedDocumentError):
        render_fa3_html(_invoice(**changes))
