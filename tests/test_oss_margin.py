"""Tests for FA(3) OSS (P_12_XII, P_13_5, P_14_5) and margin (PMarzy, P_13_11) support.

Features (EN):
- Verifies OSS in PLN and EUR (preserving document currency and KursWaluty without conversion).
- Verifies optional P_14_5 absence and all four PMarzy subtypes (art. 119 / art. 120).
- Verifies mixed tax groups combined with OSS and margin across default, classic and ksef.
- Keeps invalid combinations and KwotaAkcyzy strictly rejected.

Funkcje (PL):
- Weryfikuje OSS w PLN i EUR (bez przeliczania waluty, z zachowaniem KursWaluty).
- Weryfikuje brak opcjonalnego P_14_5 oraz cztery podtypy PMarzy (art. 119 / art. 120).
- Weryfikuje mieszane grupy podatkowe razem z OSS i marżą w default, classic i ksef.
- Zachowuje ścisłe odrzucanie błędnych kombinacji oraz KwotaAkcyzy.

File: tests/test_oss_margin.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError, render_fa3_html
from render_doc.renderer import _parse_invoice

_TEMPLATES = ("default", "classic", "ksef")


def _build_xml(
    *,
    summary_xml: str,
    rows_xml: str,
    currency: str = "PLN",
    p_18: str = "2",
    exemption_xml: str = "<P_19N>1</P_19N>",
    margin_xml: str = "<P_PMarzyN>1</P_PMarzyN>",
    buyer_id_xml: str = "<BrakID>1</BrakID><Nazwa>Synthetic Consumer</Nazwa>",
    buyer_country: str = "DE",
) -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
    <SystemInfo>test</SystemInfo>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>5260250995</NIP>
      <Nazwa>Sprzedawca Testowy Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>{buyer_id_xml}</DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>{buyer_country}</KodKraju>
      <AdresL1>Teststrasse 2, 10115 Berlin</AdresL1>
    </Adres>
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>{currency}</KodWaluty>
    <P_1>2026-12-30</P_1>
    <P_2>FV/OSS-MARZA/2026/001</P_2>
    {summary_xml}
    <Adnotacje>
      <P_16>2</P_16>
      <P_17>2</P_17>
      <P_18>{p_18}</P_18>
      <P_18A>2</P_18A>
      <Zwolnienie>{exemption_xml}</Zwolnienie>
      <NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>
      <P_23>2</P_23>
      <PMarzy>{margin_xml}</PMarzy>
    </Adnotacje>
    <RodzajFaktury>VAT</RodzajFaktury>
    {rows_xml}
  </Fa>
</Faktura>""".encode()


@pytest.mark.parametrize("template", _TEMPLATES)
def test_oss_pln_all_templates(template: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar WSTO do DE</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
            "<P_12_XII>19</P_12_XII></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Procedura OSS (dział XII rozdz. 6a ustawy o VAT)" in html
    assert "19% (OSS)" in html
    assert "OSS (dział XII rozdz. 6a)" in html
    assert "119.00" in html or "119,00" in html
    assert "19.00" in html or "19,00" in html
    assert 'class="margin-procedure"' not in html


@pytest.mark.parametrize("template", _TEMPLATES)
def test_oss_eur_preserves_currency_and_rate_without_conversion(template: str) -> None:
    xml = _build_xml(
        currency="EUR",
        summary_xml="<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar WSTO do DE</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
            "<P_12_XII>19</P_12_XII><KursWaluty>4.30</KursWaluty></FaWiersz>"
        ),
    )
    data, rows, summary, _ = _parse_invoice(xml)
    assert data["currency"] == "EUR"
    assert data["oss_procedure"] is True
    assert rows[0]["tax_rate"] == "19% (OSS)"
    assert rows[0]["exchange_rate"] == "4.30"
    assert summary[0]["kind"] == "oss"
    assert summary[0]["vat_pln"] is None

    html = render_fa3_html(xml, template=template)
    assert "EUR" in html
    assert "19% (OSS)" in html
    assert "4.30" in html or "4,30" in html
    # Must NOT self-convert EUR values into PLN (100 * 4.30 = 430, 19 * 4.30 = 81.70, 119 * 4.30 = 511.70)
    assert "430.00" not in html and "430,00" not in html
    assert "81.70" not in html and "81,70" not in html
    assert "511.70" not in html and "511,70" not in html
    assert "VAT (PLN)" not in html


@pytest.mark.parametrize("template", _TEMPLATES)
def test_oss_without_optional_p14_5(template: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_5>100.00</P_13_5><P_15>100.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar OSS</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11>"
            "<P_12_XII>0</P_12_XII></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "0% (OSS)" in html
    assert "OSS (dział XII rozdz. 6a)" in html
    assert "100.00" in html or "100,00" in html


@pytest.mark.parametrize(
    ("subtag", "expected_label"),
    [
        ("P_PMarzy_2", "Procedura marży dla biur podróży"),
        ("P_PMarzy_3_1", "Procedura marży - towary używane"),
        ("P_PMarzy_3_2", "Procedura marży - dzieła sztuki"),
        ("P_PMarzy_3_3", "Procedura marży - przedmioty kolekcjonerskie i antyki"),
    ],
)
@pytest.mark.parametrize("template", _TEMPLATES)
def test_margin_procedure_subtypes_all_templates(
    subtag: str, expected_label: str, template: str
) -> None:
    xml = _build_xml(
        summary_xml="<P_13_11>80.00</P_13_11><P_15>80.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja w marży</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>80.00</P_9B><P_11A>80.00</P_11A>"
            "</FaWiersz>"
        ),
        margin_xml=f"<P_PMarzy>1</P_PMarzy><{subtag}>1</{subtag}>",
        buyer_id_xml="<NIP>9581248159</NIP><Nazwa>Nabywca PL</Nazwa>",
        buyer_country="PL",
    )
    html = render_fa3_html(xml, template=template)
    assert expected_label in html
    assert "marża" in html
    assert "80.00" in html or "80,00" in html
    assert "art. 119 i art. 120 ustawy o VAT" in html
    if template == "default":
        assert "Wartość sprzedaży (procedura marży)" in html
        assert "VAT Procedura marży" not in html
    assert 'class="oss-procedure"' not in html


@pytest.mark.parametrize("template", _TEMPLATES)
def test_mixed_groups_with_oss_and_margin_all_templates(template: str) -> None:
    xml = _build_xml(
        summary_xml=(
            "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1>"
            "<P_13_2>100.00</P_13_2><P_14_2>8.00</P_14_2>"
            "<P_13_3>100.00</P_13_3><P_14_3>5.00</P_14_3>"
            "<P_13_4>100.00</P_13_4><P_14_4>4.00</P_14_4>"
            "<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5>"
            "<P_13_6_1>10.00</P_13_6_1>"
            "<P_13_6_2>20.00</P_13_6_2>"
            "<P_13_6_3>30.00</P_13_6_3>"
            "<P_13_7>40.00</P_13_7>"
            "<P_13_8>50.00</P_13_8>"
            "<P_13_9>60.00</P_13_9>"
            "<P_13_10>70.00</P_13_10>"
            "<P_13_11>80.00</P_13_11>"
            "<P_15>919.00</P_15>"
        ),
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja 23</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja 8</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>8</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Pozycja 5</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>5</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>4</NrWierszaFa><P_7>Pozycja 4</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>4</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>5</NrWierszaFa><P_7>Pozycja OSS</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>19</P_12_XII></FaWiersz>"
            "<FaWiersz><NrWierszaFa>6</NrWierszaFa><P_7>Pozycja 0 KR</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10.00</P_9A><P_11>10.00</P_11><P_12>0 KR</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>7</NrWierszaFa><P_7>Pozycja 0 WDT</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20.00</P_9A><P_11>20.00</P_11><P_12>0 WDT</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>8</NrWierszaFa><P_7>Pozycja 0 EX</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>30.00</P_9A><P_11>30.00</P_11><P_12>0 EX</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>9</NrWierszaFa><P_7>Pozycja zw</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>40.00</P_9A><P_11>40.00</P_11><P_12>zw</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>10</NrWierszaFa><P_7>Pozycja np I</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>50.00</P_9A><P_11>50.00</P_11><P_12>np I</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>11</NrWierszaFa><P_7>Pozycja np II</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>60.00</P_9A><P_11>60.00</P_11><P_12>np II</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>12</NrWierszaFa><P_7>Pozycja oo</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>70.00</P_9A><P_11>70.00</P_11><P_12>oo</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>13</NrWierszaFa><P_7>Pozycja w marzy</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>80.00</P_9B><P_11A>80.00</P_11A></FaWiersz>"
        ),
        p_18="1",
        exemption_xml="<P_19>1</P_19><P_19A>art. 43 ust. 1 ustawy o VAT</P_19A>",
        margin_xml="<P_PMarzy>1</P_PMarzy><P_PMarzy_3_1>1</P_PMarzy_3_1>",
        buyer_id_xml="<NIP>9581248159</NIP><Nazwa>Nabywca PL</Nazwa>",
        buyer_country="PL",
    )
    data, rows, summary, _ = _parse_invoice(xml)
    assert len(rows) == 13
    assert len(summary) == 13
    assert data["gross"] == "919.00"
    assert [item["kind"] for item in summary[-2:]] == ["oss", "margin"]
    assert rows[4]["tax_kind"] == "oss"
    assert rows[12]["tax_kind"] == "margin"

    html = render_fa3_html(xml, template=template)
    assert "Odwrotne obciążenie" in html
    assert "Procedura OSS (dział XII rozdz. 6a ustawy o VAT)" in html
    assert "Procedura marży - towary używane" in html
    assert "19% (OSS)" in html
    assert "OSS (dział XII rozdz. 6a)" in html
    assert "Procedura marży (P_13_11)" in html
    assert "919.00" in html or "919,00" in html


@pytest.mark.parametrize(
    "kwargs",
    [
        # Both P_12 and P_12_XII on the same row
        {
            "summary_xml": "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>X</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><P_12_XII>19</P_12_XII></FaWiersz>"
            ),
        },
        # P_14_5 without P_13_5
        {
            "summary_xml": "<P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>19</P_12_XII></FaWiersz>"
            ),
        },
        # P_12_XII without P_13_5
        {
            "summary_xml": "<P_15>119.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>19</P_12_XII></FaWiersz>"
            ),
        },
        # P_12_XII out of range
        {
            "summary_xml": "<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>101</P_12_XII></FaWiersz>"
            ),
        },
        # P_12_XII negative
        {
            "summary_xml": "<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>-1</P_12_XII></FaWiersz>"
            ),
        },
        # P_13_11 without P_PMarzy=1
        {
            "summary_xml": "<P_13_11>80.00</P_13_11><P_15>80.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Marza</P_7><P_8B>1</P_8B>"
                "<P_9B>80.00</P_9B><P_11A>80.00</P_11A><P_12>23</P_12></FaWiersz>"
            ),
        },
        # P_PMarzy=1 without subtype
        {
            "summary_xml": "<P_13_11>80.00</P_13_11><P_15>80.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Marza</P_7><P_8B>1</P_8B>"
                "<P_9B>80.00</P_9B><P_11A>80.00</P_11A></FaWiersz>"
            ),
            "margin_xml": "<P_PMarzy>1</P_PMarzy>",
        },
        # Margin line without P_13_11
        {
            "summary_xml": "<P_15>80.00</P_15>",
            "rows_xml": (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Marza</P_7><P_8B>1</P_8B>"
                "<P_9B>80.00</P_9B><P_11A>80.00</P_11A></FaWiersz>"
            ),
            "margin_xml": "<P_PMarzy>1</P_PMarzy><P_PMarzy_3_1>1</P_PMarzy_3_1>",
        },
    ],
)
def test_invalid_oss_and_margin_rejected(kwargs: dict[str, str]) -> None:
    with pytest.raises(UnsupportedDocumentError):
        render_fa3_html(_build_xml(**kwargs))
