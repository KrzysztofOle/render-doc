"""Unit tests for FA(3) split payment (MPP / P_18A) and Annex 15 (P_12_Zal_15) parser (CP01).

Features (EN):
- Verifies active and inactive Adnotacje/P_18A parsing.
- Verifies optional FaWiersz/P_12_Zal_15 parsing across single, multiple and mixed lines.
- Verifies independence between MPP and Annex 15 and rejection of invalid or repeated values.

Funkcje (PL):
- Weryfikuje odczyt aktywnego i nieaktywnego pola Adnotacje/P_18A.
- Weryfikuje opcjonalne pole FaWiersz/P_12_Zal_15 dla jednej, wielu i mieszanych pozycji.
- Weryfikuje niezależność oznaczeń MPP i załącznika nr 15 oraz odrzucanie błędnych i powtórzonych wartości.

File: tests/test_mpp_parser.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError
from render_doc.renderer import _parse_invoice

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"


def _build_mpp_xml(
    *,
    p_18a: str = "<P_18A>1</P_18A>",
    p_16: str = "2",
    p_17: str = "2",
    p_18: str = "2",
    p_23: str = "2",
    include_annotations: bool = True,
    currency: str = "PLN",
    totals: str = "<P_13_1>20000.00</P_13_1><P_14_1>4600.00</P_14_1><P_15>24600.00</P_15>",
    rows: str = (
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar z załącznika nr 15</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
        "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
    ),
) -> bytes:
    annotations = (
        "<Adnotacje>"
        f"<P_16>{p_16}</P_16><P_17>{p_17}</P_17><P_18>{p_18}</P_18>{p_18a}"
        "<Zwolnienie><P_19N>1</P_19N></Zwolnienie>"
        "<NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>"
        f"<P_23>{p_23}</P_23><PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy>"
        "</Adnotacje>"
        if include_annotations
        else ""
    )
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
        "<P_2>FV/MPP/2026/1</P_2>"
        f"{totals}"
        f"{annotations}"
        "<RodzajFaktury>VAT</RodzajFaktury>"
        f"{rows}"
        "</Fa>"
        "</Faktura>"
    ).encode()


def test_parse_active_mpp_and_single_annex_15_line() -> None:
    data, rows, summary, _ = _parse_invoice(_build_mpp_xml())
    assert data["split_payment"] is True
    assert data["gross"] == "24600.00"
    assert len(rows) == 1
    assert rows[0]["annex_15"] is True
    assert summary == [{"rate": "23%", "net": "20000.00", "vat": "4600.00", "vat_pln": None}]


def test_parse_inactive_mpp_even_above_threshold_does_not_infer_mpp() -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>2</P_18A>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa zwykła</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is False
    assert rows[0]["annex_15"] is False


def test_parse_missing_annotations_defaults_split_payment_false() -> None:
    xml = _build_mpp_xml(
        include_annotations=False,
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is False
    assert rows[0]["annex_15"] is False


def test_parse_multiple_annex_15_lines_all_marked() -> None:
    xml = _build_mpp_xml(
        totals="<P_13_1>20000.00</P_13_1><P_14_1>4600.00</P_14_1><P_15>24600.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja A</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>12000.00</P_9A><P_11>12000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja B</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>8000.00</P_9A><P_11>8000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is True
    assert [(r["number"], r["annex_15"]) for r in rows] == [("1", True), ("2", True)]


def test_parse_mixed_annex_15_lines_preserves_exact_line_binding() -> None:
    xml = _build_mpp_xml(
        totals="<P_13_1>20000.00</P_13_1><P_14_1>4600.00</P_14_1><P_15>24600.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Bez załącznika</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Z załącznikiem</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10000.00</P_9A><P_11>10000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Zwykła usługa</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is True
    assert [(r["number"], r["annex_15"]) for r in rows] == [
        ("1", False),
        ("2", True),
        ("3", False),
    ]


def test_parse_independence_mpp_without_annex_15() -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>1</P_18A>",
        totals="<P_13_1>1000.00</P_13_1><P_14_1>230.00</P_14_1><P_15>1230.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa dobrowolny MPP</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>1000.00</P_9A><P_11>1000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is True
    assert rows[0]["annex_15"] is False


def test_parse_independence_annex_15_without_mpp() -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>2</P_18A>",
        totals="<P_13_1>1000.00</P_13_1><P_14_1>230.00</P_14_1><P_15>1230.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar z załącznika poniżej progu</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>1000.00</P_9A><P_11>1000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert data["split_payment"] is False
    assert rows[0]["annex_15"] is True


def test_parse_mpp_with_foreign_currency_eur() -> None:
    xml = _build_mpp_xml(
        currency="EUR",
        totals=(
            "<P_13_1>5000.00</P_13_1><P_14_1>1150.00</P_14_1>"
            "<P_14_1W>4887.50</P_14_1W><P_15>6150.00</P_15>"
        ),
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Elektronika</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15><KursWaluty>4.2500</KursWaluty></FaWiersz>"
        ),
    )
    data, rows, summary, _ = _parse_invoice(xml)
    assert data["currency"] == "EUR"
    assert data["split_payment"] is True
    assert rows[0]["annex_15"] is True
    assert rows[0]["exchange_rate"] == "4.2500"
    assert summary[0]["vat_pln"] == "4887.50"


@pytest.mark.parametrize(
    "kwargs",
    [
        # Invalid or missing/repeated P_18A
        {"p_18a": "<P_18A>0</P_18A>"},
        {"p_18a": "<P_18A>3</P_18A>"},
        {"p_18a": "<P_18A>true</P_18A>"},
        {"p_18a": "<P_18A></P_18A>"},
        {"p_18a": "<P_18A>   </P_18A>"},
        {"p_18a": "<P_18A><x>1</x></P_18A>"},
        {"p_18a": ""},
        {"p_18a": "<P_18A>1</P_18A><P_18A>1</P_18A>"},
        {"p_18a": "<P_18A>2</P_18A><P_18A>1</P_18A>"},
        # Invalid or repeated P_12_Zal_15
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15>2</P_12_Zal_15></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15>0</P_12_Zal_15></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15>true</P_12_Zal_15></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15></P_12_Zal_15></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15><x>1</x></P_12_Zal_15></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
            )
        },
        # Other unsupported annotations must remain strictly rejected
        {"p_16": "1"},
        {"p_17": "1"},
        {"p_18": "1"},
        {"p_23": "1"},
    ],
)
def test_parse_rejects_invalid_or_unsupported_mpp_and_other_annotations(
    kwargs: dict[str, str],
) -> None:
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(_build_mpp_xml(**kwargs))
