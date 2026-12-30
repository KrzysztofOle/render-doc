"""Unit tests for FA(3) foreign currency, exchange rates and line dates parser (CP01).

Features (EN):
- Verifies currency code validation, P_14_*W VAT in PLN, line KursWaluty and P_6A.
- Verifies ADR-036 fidelity: order, duplicates, Decimal scale, missing values and contractual rates.
- Verifies controlled UnsupportedDocumentError and InvalidXmlError rejections.

Funkcje (PL):
- Weryfikuje walidację kodów walut, P_14_*W (VAT w PLN), KursWaluty i P_6A na pozycjach.
- Weryfikuje wierność ADR-036: kolejność, duplikaty, skalę Decimal, braki i kursy umowne.
- Weryfikuje kontrolowane odmowy UnsupportedDocumentError i InvalidXmlError.

File: tests/test_fx_parser.py
"""

from __future__ import annotations

import pytest

from render_doc import InvalidXmlError, UnsupportedDocumentError
from render_doc.renderer import _parse_invoice

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"


def _build_fx_xml(
    *,
    currency: str = "EUR",
    totals: str = "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_1W>97.75</P_14_1W><P_15>123.00</P_15>",
    rows: str = (
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa IT</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
        "<P_12>23</P_12><KursWaluty>4.2500</KursWaluty></FaWiersz>"
    ),
    exemption: str = "<Zwolnienie><P_19N>1</P_19N></Zwolnienie>",
    terms: str = "",
    buyer_id: str = "<NIP>2222222222</NIP><Nazwa>Nabywca Sp. z o.o.</Nazwa>",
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
        f"<DaneIdentyfikacyjne>{buyer_id}</DaneIdentyfikacyjne>"
        "<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Kliencka 2, 00-002 Kraków</AdresL1></Adres>"
        "<JST>2</JST><GV>2</GV>"
        "</Podmiot2>"
        "<Fa>"
        f"<KodWaluty>{currency}</KodWaluty>"
        "<P_1>2026-12-30</P_1>"
        "<P_2>FV/FX/2026/1</P_2>"
        f"{totals}"
        "<Adnotacje>"
        "<P_16>2</P_16><P_17>2</P_17><P_18>2</P_18><P_18A>2</P_18A>"
        f"{exemption}"
        "<NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>"
        "<P_23>2</P_23><PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy>"
        "</Adnotacje>"
        "<RodzajFaktury>VAT</RodzajFaktury>"
        f"{rows}"
        f"{terms}"
        "</Fa>"
        "</Faktura>"
    ).encode()


def test_parse_eur_single_rate_and_vat_pln() -> None:
    data, rows, summary, _ = _parse_invoice(_build_fx_xml())
    assert data["currency"] == "EUR"
    assert data["gross"] == "123.00"
    assert data["contractual_rate"] is None
    assert rows[0]["exchange_rate"] == "4.2500"
    assert rows[0]["delivery_date"] == ""
    assert summary == [
        {"rate": "23%", "net": "100.00", "vat": "23.00", "vat_pln": "97.75"}
    ]
    assert data["exchange_rates"] == [
        {
            "scope": "line",
            "line_number": "1",
            "exchange_rate": "4.2500",
            "delivery_date": "",
        }
    ]


def test_parse_usd_multi_vat_rates_and_p14w() -> None:
    xml = _build_fx_xml(
        currency="USD",
        totals=(
            "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_1W>89.70</P_14_1W>"
            "<P_13_2>200.00</P_13_2><P_14_2>16.00</P_14_2><P_14_2W>63.20</P_14_2W>"
            "<P_13_3>300.00</P_13_3><P_14_3>15.00</P_14_3><P_14_3W>60.75</P_14_3W>"
            "<P_15>654.00</P_15>"
        ),
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>3.90</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>B</P_7><P_8A>szt.</P_8A><P_8B>2</P_8B>"
            "<P_9A>100.00</P_9A><P_11>200.00</P_11><P_12>8</P_12><KursWaluty>3.95</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>C</P_7><P_8A>szt.</P_8A><P_8B>3</P_8B>"
            "<P_9A>100.00</P_9A><P_11>300.00</P_11><P_12>5</P_12><KursWaluty>4.05</KursWaluty></FaWiersz>"
        ),
    )
    data, rows, summary, _ = _parse_invoice(xml)
    assert data["currency"] == "USD"
    assert [r["exchange_rate"] for r in rows] == ["3.90", "3.95", "4.05"]
    assert summary == [
        {"rate": "23%", "net": "100.00", "vat": "23.00", "vat_pln": "89.70"},
        {"rate": "8%", "net": "200.00", "vat": "16.00", "vat_pln": "63.20"},
        {"rate": "5%", "net": "300.00", "vat": "15.00", "vat_pln": "60.75"},
    ]


def test_parse_preserves_order_duplicates_and_decimal_scale_adr036() -> None:
    xml = _build_fx_xml(
        currency="EUR",
        totals="<P_13_1>400.00</P_13_1><P_14_1>92.00</P_14_1><P_14_1W>400.20</P_14_1W><P_15>492.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>P1</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.400000</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_6A>2026-12-10</P_6A><P_7>P2</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.123456</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>P3</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.400000</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>4</NrWierszaFa><P_6A>2026-12-10</P_6A><P_7>P4</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.123456</KursWaluty></FaWiersz>"
        ),
    )
    data, rows, _, _ = _parse_invoice(xml)
    assert [(r["number"], r["exchange_rate"], r["delivery_date"]) for r in rows] == [
        ("1", "4.400000", "2026-12-20"),
        ("2", "4.123456", "2026-12-10"),
        ("3", "4.400000", "2026-12-20"),
        ("4", "4.123456", "2026-12-10"),
    ]
    assert len(data["exchange_rates"]) == 4


def test_parse_incomplete_rate_date_bindings_without_inference() -> None:
    xml = _build_fx_xml(
        currency="EUR",
        totals="<P_13_1>300.00</P_13_1><P_14_1>69.00</P_14_1><P_14_1W>298.08</P_14_1W><P_15>369.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-18</P_6A><P_7>P1</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.30</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>P2</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.40</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_6A>2026-12-04</P_6A><P_7>P3</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "</FaWiersz>"
        ),
    )
    _, rows, _, _ = _parse_invoice(xml)
    assert [(r["exchange_rate"], r["delivery_date"]) for r in rows] == [
        ("4.30", "2026-12-18"),
        ("4.40", ""),
        ("", "2026-12-04"),
    ]


def test_parse_eur_without_line_rate_and_without_p14w_for_untaxed() -> None:
    xml_no_rate = _build_fx_xml(
        currency="EUR",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    data, rows, summary, _ = _parse_invoice(xml_no_rate)
    assert rows[0]["exchange_rate"] == ""
    assert summary[0]["vat_pln"] == "97.75"
    assert data["exchange_rates"] == []

    xml_untaxed = _build_fx_xml(
        currency="EUR",
        totals="<P_13_6_1>500.00</P_13_6_1><P_13_7>100.00</P_13_7><P_15>600.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Zero</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>500.00</P_9A><P_11>500.00</P_11>"
            "<P_12>0 KR</P_12><KursWaluty>4.30</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Zwolniona</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
            "<P_12>zw</P_12><KursWaluty>4.30</KursWaluty></FaWiersz>"
        ),
        exemption="<Zwolnienie><P_19>1</P_19><P_19A>Art. 43 ust. 1</P_19A></Zwolnienie>",
    )
    _, _, summary_u, _ = _parse_invoice(xml_untaxed)
    assert summary_u == [
        {"rate": "0% (krajowa)", "net": "500.00", "vat": None, "vat_pln": None},
        {"rate": "zwolniona", "net": "100.00", "vat": None, "vat_pln": None},
    ]


def test_parse_contractual_exchange_rate_in_warunki_transakcji() -> None:
    xml = _build_fx_xml(
        currency="PLN",
        totals="<P_13_1>4300.00</P_13_1><P_14_1>989.00</P_14_1><P_15>5289.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>4300.00</P_9A><P_11>4300.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
        terms=(
            "<WarunkiTransakcji>"
            "<KursUmowny>4.300000</KursUmowny>"
            "<WalutaUmowna>EUR</WalutaUmowna>"
            "</WarunkiTransakcji>"
        ),
    )
    data, _, summary, _ = _parse_invoice(xml)
    assert data["currency"] == "PLN"
    assert data["contractual_rate"] == {"rate": "4.300000", "currency": "EUR"}
    assert summary[0]["vat_pln"] is None
    assert data["exchange_rates"] == [
        {"scope": "contractual", "exchange_rate": "4.300000", "currency": "EUR"}
    ]


@pytest.mark.parametrize(
    "kwargs",
    [
        {"currency": "eur"},
        {"currency": "ZZZ"},
        {"currency": "EURO"},
        # P_14_1W forbidden on PLN invoice
        {
            "currency": "PLN",
            "totals": "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_1W>23.00</P_14_1W><P_15>123.00</P_15>",
        },
        # P_14_2W without P_13_2/P_14_2
        {
            "currency": "EUR",
            "totals": "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_2W>10.00</P_14_2W><P_15>123.00</P_15>",
        },
        # Unsupported P_14_4W
        {
            "currency": "EUR",
            "totals": "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_4W>10.00</P_14_4W><P_15>123.00</P_15>",
        },
        # Incomplete contractual rate pair
        {"terms": "<WarunkiTransakcji><KursUmowny>4.30</KursUmowny></WarunkiTransakcji>"},
        {"terms": "<WarunkiTransakcji><WalutaUmowna>EUR</WalutaUmowna></WarunkiTransakcji>"},
        # Invalid contractual currency or rate format
        {
            "terms": "<WarunkiTransakcji><KursUmowny>abc</KursUmowny><WalutaUmowna>EUR</WalutaUmowna></WarunkiTransakcji>"
        },
        {
            "terms": "<WarunkiTransakcji><KursUmowny>4.30</KursUmowny><WalutaUmowna>ZZZ</WalutaUmowna></WarunkiTransakcji>"
        },
        # Invalid P_6A date or KursWaluty format
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-13-40</P_6A><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
            )
        },
        {
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4,25</KursWaluty></FaWiersz>"
            )
        },
        # Invalid KursWaluty format on OSS invoice
        {
            "totals": "<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
            "rows": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
                "<P_12_XII>19</P_12_XII><KursWaluty>4,30</KursWaluty></FaWiersz>"
            ),
            "buyer_id": "<BrakID>1</BrakID><Nazwa>Klient UE</Nazwa>",
        },
    ],
)
def test_parse_rejects_invalid_or_unsupported_fx_structures(kwargs: dict[str, str]) -> None:
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(_build_fx_xml(**kwargs))


def test_parse_rejects_dtd_on_fx_xml() -> None:
    xml = b'<!DOCTYPE Faktura [<!ENTITY x "1">]>' + _build_fx_xml().split(b"?>", 1)[1]
    with pytest.raises(InvalidXmlError):
        _parse_invoice(xml)
