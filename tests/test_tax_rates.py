"""Unit and template tests for FA(3) historical, special and mixed tax rates.

Features (EN):
- Covers historical rates 22%, 7%, 4%, 3% and special codes oo, np I, np II.
- Verifies shared FA(3) summary bands (23/22, 8/7, 4/3) without duplicate rows.
- Verifies Adnotacje/P_18=1 reverse charge display and absence of invented VAT.
- Keeps OSS, margin procedure (PMarzy/P_13_11) and KwotaAkcyzy rejected.

Funkcje (PL):
- Pokrywa stawki historyczne 22%, 7%, 4%, 3% oraz oznaczenia oo, np I, np II.
- Weryfikuje wspólne grupy sumaryczne FA(3) (23/22, 8/7, 4/3) bez duplikacji wierszy.
- Weryfikuje prezentację Adnotacje/P_18=1 oraz brak sztucznego wyliczania VAT.
- Zachowuje odrzucanie OSS, procedury marży i KwotaAkcyzy.

File: tests/test_tax_rates.py
"""

from __future__ import annotations

import pytest

from render_doc.renderer import (
    UnsupportedDocumentError,
    _parse_invoice,
    render_fa3_html,
)

_TEMPLATES = ("default", "classic", "ksef")


def _build_xml(
    *,
    currency: str = "PLN",
    summary_xml: str,
    rows_xml: str,
    p_18: str = "2",
    exemption_xml: str = "<P_19N>1</P_19N>",
    margin_xml: str = "<P_PMarzyN>1</P_PMarzyN>",
) -> bytes:
    return f"""<?xml version="1.0" encoding="utf-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>1234567890</NIP>
      <Nazwa>Sprzedawca Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>
      <NIP>9876543210</NIP>
      <Nazwa>Nabywca S.A.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Kliencka 2, 00-002 Kraków</AdresL1>
    </Adres>
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>{currency}</KodWaluty>
    <P_1>2026-12-30</P_1>
    <P_2>FV/TAX/2026/1</P_2>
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
</Faktura>
""".encode("utf-8")


@pytest.mark.parametrize(
    ("rate_code", "expected_label", "net_tag", "vat_tag", "net", "vat", "gross", "p_18"),
    [
        ("22", "22%", "P_13_1", "P_14_1", "100.00", "22.00", "122.00", "2"),
        ("7", "7%", "P_13_2", "P_14_2", "200.00", "14.00", "214.00", "2"),
        ("4", "4%", "P_13_4", "P_14_4", "50.00", "2.00", "52.00", "2"),
        ("3", "3%", "P_13_4", "P_14_4", "300.00", "9.00", "309.00", "2"),
        ("oo", "odwrotne obciążenie (oo)", "P_13_10", None, "5000.00", None, "5000.00", "1"),
        ("np I", "nie podlega (np I)", "P_13_8", None, "600.00", None, "600.00", "2"),
        ("np II", "nie podlega (np II)", "P_13_9", None, "700.00", None, "700.00", "1"),
    ],
)
@pytest.mark.parametrize("template", _TEMPLATES)
def test_single_historical_and_special_rates_all_templates(
    rate_code: str,
    expected_label: str,
    net_tag: str,
    vat_tag: str | None,
    net: str,
    vat: str | None,
    gross: str,
    p_18: str,
    template: str,
) -> None:
    vat_xml = f"<{vat_tag}>{vat}</{vat_tag}>" if vat_tag and vat else ""
    xml = _build_xml(
        summary_xml=f"<{net_tag}>{net}</{net_tag}>{vat_xml}<P_15>{gross}</P_15>",
        rows_xml=(
            f"<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja {rate_code}</P_7>"
            f"<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>{net}</P_9A><P_11>{net}</P_11>"
            f"<P_12>{rate_code}</P_12></FaWiersz>"
        ),
        p_18=p_18,
    )
    html = render_fa3_html(xml, template=template)
    assert expected_label in html
    if p_18 == "1":
        assert "Odwrotne obciążenie" in html
    else:
        assert "reverse-charge" not in html
    if vat_tag is None and template == "default":
        assert f"VAT {expected_label}" not in html
    if template == "ksef" and vat_tag is None:
        assert "nie podlega i odwrotne obciążenie" in html


@pytest.mark.parametrize("template", _TEMPLATES)
def test_mix_22_23_shares_single_p13_1_summary_band(template: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_1>300.00</P_13_1><P_14_1>68.00</P_14_1><P_15>368.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2010-12-15</P_6A>"
            "<P_7>Pozycja 22</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>22</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_6A>2011-01-15</P_6A>"
            "<P_7>Pozycja 23</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>200.00</P_9A><P_11>200.00</P_11><P_12>23</P_12></FaWiersz>"
        ),
    )
    _, _, summary, _ = _parse_invoice(xml)
    assert len(summary) == 1
    assert summary[0] == {
        "rate": "23% / 22%",
        "net": "300.00",
        "vat": "68.00",
        "vat_pln": None,
    }
    html = render_fa3_html(xml, template=template)
    assert "23% / 22%" in html


def test_shared_bands_8_7_and_4_3_and_multi_currency() -> None:
    xml = _build_xml(
        currency="EUR",
        summary_xml=(
            "<P_13_2>300.00</P_13_2><P_14_2>22.00</P_14_2><P_14_2W>94.60</P_14_2W>"
            "<P_13_4>200.00</P_13_4><P_14_4>7.00</P_14_4><P_14_4W>30.10</P_14_4W>"
            "<P_13_8>50.00</P_13_8><P_13_9>60.00</P_13_9><P_13_10>70.00</P_13_10>"
            "<P_15>709.00</P_15>"
        ),
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>8</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>B</P_7><P_8B>1</P_8B>"
            "<P_9A>200.00</P_9A><P_11>200.00</P_11><P_12>7</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>C</P_7><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>4</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>4</NrWierszaFa><P_7>D</P_7><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>3</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>5</NrWierszaFa><P_7>E</P_7><P_8B>1</P_8B>"
            "<P_9A>50.00</P_9A><P_11>50.00</P_11><P_12>np I</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>6</NrWierszaFa><P_7>F</P_7><P_8B>1</P_8B>"
            "<P_9A>60.00</P_9A><P_11>60.00</P_11><P_12>np II</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>7</NrWierszaFa><P_7>G</P_7><P_8B>1</P_8B>"
            "<P_9A>70.00</P_9A><P_11>70.00</P_11><P_12>oo</P_12></FaWiersz>"
        ),
        p_18="1",
    )
    data, _, summary, _ = _parse_invoice(xml)
    assert data["currency"] == "EUR"
    assert data["reverse_charge"] is True
    assert [s["rate"] for s in summary] == [
        "8% / 7%",
        "4% / 3%",
        "nie podlega (np I)",
        "nie podlega (np II)",
        "odwrotne obciążenie (oo)",
    ]
    assert summary[1]["vat_pln"] == "30.10"
    for tpl in _TEMPLATES:
        html = render_fa3_html(xml, template=tpl)
        assert "EUR" in html
        assert "8% / 7%" in html
        assert "4% / 3%" in html
        assert "nie podlega (np I)" in html
        assert "nie podlega (np II)" in html
        assert "odwrotne obciążenie (oo)" in html
        assert "Odwrotne obciążenie" in html


@pytest.mark.parametrize("rate_code", ["22", "7", "4", "3"])
def test_line_vat_allowed_for_historical_percentage_rates(rate_code: str) -> None:
    net_tag, vat_tag = {
        "22": ("P_13_1", "P_14_1"),
        "7": ("P_13_2", "P_14_2"),
        "4": ("P_13_4", "P_14_4"),
        "3": ("P_13_4", "P_14_4"),
    }[rate_code]
    xml = _build_xml(
        summary_xml=f"<{net_tag}>100.00</{net_tag}><{vat_tag}>{rate_code}.00</{vat_tag}><P_15>1{int(rate_code):02d}.00</P_15>",
        rows_xml=(
            f"<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja</P_7><P_8B>1</P_8B>"
            f"<P_9A>100.00</P_9A><P_11>100.00</P_11><P_11Vat>{rate_code}.00</P_11Vat>"
            f"<P_12>{rate_code}</P_12></FaWiersz>"
        ),
    )
    _, rows, _, _ = _parse_invoice(xml)
    assert rows[0]["line_vat"] == f"{rate_code}.00"


@pytest.mark.parametrize("rate_code", ["oo", "np I", "np II"])
def test_line_vat_rejected_for_non_percentage_special_codes(rate_code: str) -> None:
    net_tag = {"oo": "P_13_10", "np I": "P_13_8", "np II": "P_13_9"}[rate_code]
    xml = _build_xml(
        summary_xml=f"<{net_tag}>100.00</{net_tag}><P_15>100.00</P_15>",
        rows_xml=(
            f"<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja</P_7><P_8B>1</P_8B>"
            f"<P_9A>100.00</P_9A><P_11>100.00</P_11><P_11Vat>0.00</P_11Vat>"
            f"<P_12>{rate_code}</P_12></FaWiersz>"
        ),
    )
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(xml)


def test_oss_margin_and_excise_remain_rejected() -> None:
    oss_xml = _build_xml(
        summary_xml="<P_13_5>100.00</P_13_5><P_14_5>19.00</P_14_5><P_15>119.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>OSS</P_7><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12_XII>19</P_12_XII></FaWiersz>"
        ),
    )
    margin_xml = _build_xml(
        summary_xml="<P_13_11>80.00</P_13_11><P_15>80.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Marza</P_7><P_8B>1</P_8B>"
            "<P_9B>80.00</P_9B><P_11A>80.00</P_11A></FaWiersz>"
        ),
        margin_xml="<P_PMarzy>1</P_PMarzy><P_PMarzy_3_1>1</P_PMarzy_3_1>",
    )
    excise_xml = _build_xml(
        summary_xml="<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_15>123.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Akcyza</P_7><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KwotaAkcyzy>10.00</KwotaAkcyzy></FaWiersz>"
        ),
    )
    for xml in (oss_xml, margin_xml, excise_xml):
        with pytest.raises(UnsupportedDocumentError):
            _parse_invoice(xml)
