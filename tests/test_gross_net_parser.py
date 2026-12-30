"""Unit tests for FA(3) net/gross unit prices and line values parser (CP01).

Features (EN):
- Verifies P_9A, P_9B, P_11, P_11A, P_10 and P_11Vat independent parsing.
- Verifies mixed net/gross lines, explicit zero values, Decimal scale, fractional quantities,
  rounding differences, and rejection of invalid or repeated singletons.

Funkcje (PL):
- Weryfikuje niezależny odczyt P_9A, P_9B, P_11, P_11A, P_10 i P_11Vat.
- Weryfikuje mieszane pozycje netto/brutto, jawne zera, skalę Decimal, ilości ułamkowe,
  różnice zaokrągleń oraz odrzucanie błędnych i powtórzonych pól.

File: tests/test_gross_net_parser.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError
from render_doc.renderer import _parse_invoice

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"


def _build_lines_xml(
    rows_xml: str,
    *,
    currency: str = "PLN",
    p_18a: str = "2",
    totals: str = "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_15>123.00</P_15>",
    payment_xml: str = "",
) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<Faktura xmlns="{NS}">'
        "<Naglowek>"
        '<KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>'
        "<WariantFormularza>3</WariantFormularza>"
        "<DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>"
        "</Naglowek>"
        "<Podmiot1>"
        "<DaneIdentyfikacyjne><NIP>1111111111</NIP><Nazwa>Sprzedawca Sp. z o.o.</Nazwa></DaneIdentyfikacyjne>"
        "<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1></Adres>"
        "</Podmiot1>"
        "<Podmiot2>"
        "<DaneIdentyfikacyjne><NIP>2222222222</NIP><Nazwa>Nabywca Sp. z o.o.</Nazwa></DaneIdentyfikacyjne>"
        "<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Kliencka 2, 00-002 Kraków</AdresL1></Adres>"
        "<JST>2</JST><GV>2</GV>"
        "</Podmiot2>"
        "<Fa>"
        f"<KodWaluty>{currency}</KodWaluty>"
        "<P_1>2026-12-30</P_1>"
        "<P_2>FV/GN/2026/1</P_2>"
        f"{totals}"
        "<Adnotacje>"
        f"<P_16>2</P_16><P_17>2</P_17><P_18>2</P_18><P_18A>{p_18a}</P_18A>"
        "<Zwolnienie><P_19N>1</P_19N></Zwolnienie>"
        "<NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>"
        "<P_23>2</P_23><PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy>"
        "</Adnotacje>"
        "<RodzajFaktury>VAT</RodzajFaktury>"
        f"{rows_xml}"
        f"{payment_xml}"
        "</Fa>"
        "</Faktura>"
    ).encode()


def test_parse_gross_only_line_with_line_vat() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Cena brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>123.00</P_9B>"
        "<P_11A>123.00</P_11A><P_11Vat>23.00</P_11Vat><P_12>23</P_12></FaWiersz>"
    )
    _, rows, summary, _ = _parse_invoice(xml)
    assert rows[0]["unit_net"] == ""
    assert rows[0]["unit_gross"] == "123.00"
    assert rows[0]["net"] == ""
    assert rows[0]["gross"] == "123.00"
    assert rows[0]["line_vat"] == "23.00"
    assert summary == [{"rate": "23%", "net": "100.00", "vat": "23.00", "vat_pln": None}]


def test_parse_gross_with_discount_multiple_rates() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa 8</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>120.00</P_9B><P_10>12.00</P_10>"
        "<P_11A>108.00</P_11A><P_12>8</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Towar 5</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>231.00</P_9B><P_10>21.00</P_10>"
        "<P_11A>210.00</P_11A><P_12>5</P_12></FaWiersz>",
        totals=(
            "<P_13_2>100.00</P_13_2><P_14_2>8.00</P_14_2>"
            "<P_13_3>200.00</P_13_3><P_14_3>10.00</P_14_3><P_15>318.00</P_15>"
        ),
    )
    _, rows, _, _ = _parse_invoice(xml)
    assert [(r["unit_gross"], r["discount"], r["gross"], r["unit_net"], r["net"]) for r in rows] == [
        ("120.00", "12.00", "108.00", "", ""),
        ("231.00", "21.00", "210.00", "", ""),
    ]


def test_parse_both_net_and_gross_on_same_line() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja pełna</P_7>"
        "<P_8A>szt.</P_8A><P_8B>2</P_8B><P_9A>50.00</P_9A><P_9B>61.50</P_9B>"
        "<P_11>100.00</P_11><P_11A>123.00</P_11A><P_11Vat>23.00</P_11Vat><P_12>23</P_12></FaWiersz>"
    )
    _, rows, _, _ = _parse_invoice(xml)
    assert rows[0]["unit_net"] == "50.00"
    assert rows[0]["unit_gross"] == "61.50"
    assert rows[0]["net"] == "100.00"
    assert rows[0]["gross"] == "123.00"
    assert rows[0]["line_vat"] == "23.00"


def test_parse_mixed_net_and_gross_lines_preserves_rounding_difference() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja netto A</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10.01</P_9A><P_11>10.01</P_11><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>10.02</P_9B><P_11A>10.02</P_11A><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Pozycja netto B</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>8.15</P_9A><P_11>8.15</P_11><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>26.31</P_13_1><P_14_1>6.05</P_14_1><P_15>32.36</P_15>",
    )
    data, rows, summary, _ = _parse_invoice(xml)
    assert [(r["unit_net"], r["unit_gross"], r["net"], r["gross"]) for r in rows] == [
        ("10.01", "", "10.01", ""),
        ("", "10.02", "", "10.02"),
        ("8.15", "", "8.15", ""),
    ]
    assert summary == [{"rate": "23%", "net": "26.31", "vat": "6.05", "vat_pln": None}]
    assert data["gross"] == "32.36"


def test_parse_preserves_explicit_zero_and_decimal_scale_and_fractional_qty() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Precyzja i zera</P_7>"
        "<P_8A>kg</P_8A><P_8B>0.1250</P_8B><P_9B>12.345600</P_9B><P_10>0.00</P_10>"
        "<P_11A>0.00</P_11A><P_11Vat>0.00</P_11Vat><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>0.00</P_13_1><P_14_1>0.00</P_14_1><P_15>0.00</P_15>",
    )
    _, rows, _, _ = _parse_invoice(xml)
    assert rows[0]["quantity"] == "0.1250"
    assert rows[0]["unit_gross"] == "12.345600"
    assert rows[0]["unit_net"] == ""
    assert rows[0]["gross"] == "0.00"
    assert rows[0]["net"] == ""
    assert rows[0]["discount"] == "0.00"
    assert rows[0]["line_vat"] == "0.00"


@pytest.mark.parametrize(
    "row_xml",
    [
        # Missing both unit prices (P_9A and P_9B)
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_11>100.00</P_11><P_12>23</P_12></FaWiersz>",
        # Missing both line values (P_11 and P_11A)
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B>123.00</P_9B><P_12>23</P_12></FaWiersz>",
        # Repeated singletons
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B>10.00</P_9B><P_9B>20.00</P_9B><P_11A>10.00</P_11A><P_12>23</P_12></FaWiersz>",
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B>10.00</P_9B><P_11A>10.00</P_11A><P_11A>20.00</P_11A><P_12>23</P_12></FaWiersz>",
        # Invalid decimal format
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B>123,00</P_9B><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>",
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B>123.00</P_9B><P_11A>abc</P_11A><P_12>23</P_12></FaWiersz>",
        # Empty element
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9B></P_9B><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>",
        # Unsupported KwotaAkcyzy still rejected
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KwotaAkcyzy>5.00</KwotaAkcyzy></FaWiersz>",
    ],
)
def test_parse_rejects_invalid_gross_net_line_structures(row_xml: str) -> None:
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(_build_lines_xml(row_xml))
