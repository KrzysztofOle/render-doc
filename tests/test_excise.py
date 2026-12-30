"""Tests for FA(3) KwotaAkcyzy and ZwrotAkcyzy parsing and HTML rendering.

Features (EN):
- Verifies KwotaAkcyzy and ZwrotAkcyzy=1 across default, classic and ksef templates.
- Verifies absence vs explicit zero, mixed lines, PLN and EUR without conversion.
- Verifies excise is never added to net, VAT or P_15 totals.
- Rejects invalid decimal formats, repeated elements and invalid ZwrotAkcyzy values.

Funkcje (PL):
- Weryfikuje KwotaAkcyzy i ZwrotAkcyzy=1 we wszystkich trzech szablonach.
- Sprawdza brak vs jawne zero, walutę, brak podwójnego doliczania i walidację błędów.

File: tests/test_excise.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError, render_fa3_html
from render_doc.fragments import EXCISE_NOTE, EXCISE_REFUND_LABEL
from render_doc.renderer import _parse_invoice

NS = 'xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/"'


def _build_xml(
    *,
    currency: str = "PLN",
    rows_xml: str,
    summary_xml: str,
    excise_refund_xml: str = "",
) -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<Faktura {NS}>
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>5861395557</NIP>
      <Nazwa>KO-Projekt Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>
      <NIP>9581248159</NIP>
      <Nazwa>TEST_KSeF Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Nabywcy 2, 80-001 Gdańsk</AdresL1>
    </Adres>
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>{currency}</KodWaluty>
    <P_1>2026-12-30</P_1>
    <P_2>FV/EXCISE/2026/1</P_2>
    {summary_xml}
    <Adnotacje>
      <P_16>2</P_16>
      <P_17>2</P_17>
      <P_18>2</P_18>
      <P_18A>2</P_18A>
      <Zwolnienie><P_19N>1</P_19N></Zwolnienie>
      <NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>
      <P_23>2</P_23>
      <PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy>
    </Adnotacje>
    <RodzajFaktury>VAT</RodzajFaktury>
    {excise_refund_xml}
    {rows_xml}
  </Fa>
</Faktura>""".encode()


def _calc_excise_xml(*, currency: str = "PLN") -> bytes:
    return _build_xml(
        currency=currency,
        excise_refund_xml="<ZwrotAkcyzy>1</ZwrotAkcyzy>",
        summary_xml="<P_13_1>5000.00</P_13_1><P_14_1>1150.00</P_14_1><P_15>6150.00</P_15>",
        rows_xml=(
            "<FaWiersz>"
            "<NrWierszaFa>1</NrWierszaFa>"
            "<P_7>Olej napedowy</P_7>"
            "<P_8A>l</P_8A>"
            "<P_8B>1000</P_8B>"
            "<P_9A>5.00</P_9A>"
            "<P_11>5000.00</P_11>"
            "<P_12>23</P_12>"
            "<KwotaAkcyzy>1160.00</KwotaAkcyzy>"
            "</FaWiersz>"
        ),
    )


@pytest.mark.parametrize("template", ["default", "classic", "ksef"])
def test_excise_and_refund_rendered_without_double_counting(template: str) -> None:
    xml = _calc_excise_xml()
    html = render_fa3_html(xml, template=template)

    expected_excise = "1160.00" if template == "default" else "1\u00a0160,00"
    expected_net = "5000.00" if template == "default" else "5\u00a0000,00"
    expected_vat = "1150.00" if template == "default" else "1\u00a0150,00"
    expected_gross = "6150.00" if template == "default" else "6\u00a0150,00"
    forbidden_double_counted = "7310.00" if template == "default" else "7\u00a0310,00"

    assert "Kwota akcyzy" in html
    assert expected_excise in html
    assert expected_net in html
    assert expected_vat in html
    assert expected_gross in html
    assert forbidden_double_counted not in html
    assert EXCISE_REFUND_LABEL in html
    assert EXCISE_NOTE in html
    assert 'class="detail-value excise-refund"' in html or 'class="excise-refund"' in html
    assert 'class="excise-note"' in html or EXCISE_NOTE in html


@pytest.mark.parametrize("template", ["default", "classic", "ksef"])
def test_excise_eur_preserves_currency_without_conversion(template: str) -> None:
    xml = _calc_excise_xml(currency="EUR")
    html = render_fa3_html(xml, template=template)

    expected_excise = "1160.00 EUR" if template == "default" else (
        "1\u00a0160,00 EUR" if template == "classic" else "1\u00a0160,00"
    )
    assert expected_excise in html
    assert "Kwota akcyzy (EUR)" in html if template == "ksef" else "Kwota akcyzy" in html
    assert "6\u00a0150,00 EUR" in html if template != "default" else "6150.00 EUR" in html
    assert "PLN" not in html.replace("Informacja techniczna", "")


@pytest.mark.parametrize("template", ["default", "classic", "ksef"])
def test_document_without_excise_has_no_excise_markup(template: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_15>123.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usluga</P_7>"
            "<P_8A>szt</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A>"
            "<P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Kwota akcyzy" not in html
    assert EXCISE_REFUND_LABEL not in html
    assert EXCISE_NOTE not in html
    assert "line-excise" not in html


@pytest.mark.parametrize("template", ["default", "classic", "ksef"])
def test_excise_distinguishes_absent_vs_explicit_zero(template: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_1>300.00</P_13_1><P_14_1>69.00</P_14_1><P_15>369.00</P_15>",
        rows_xml=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Paliwo</P_7>"
            "<P_8A>l</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A>"
            "<P_11>100.00</P_11><P_12>23</P_12><KwotaAkcyzy>25.50</KwotaAkcyzy></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Usluga</P_7>"
            "<P_8A>szt</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A>"
            "<P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Towar zero</P_7>"
            "<P_8A>szt</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A>"
            "<P_11>100.00</P_11><P_12>23</P_12><KwotaAkcyzy>0.00</KwotaAkcyzy></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    zero_text = "0.00" if template == "default" else "0,00"
    assert "Kwota akcyzy" in html
    assert zero_text in html
    assert "—" in html
    assert EXCISE_REFUND_LABEL not in html


@pytest.mark.parametrize(
    "rows_xml,refund_xml",
    [
        (
            (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KwotaAkcyzy>10,00</KwotaAkcyzy></FaWiersz>"
            ),
            "",
        ),
        (
            (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KwotaAkcyzy></KwotaAkcyzy></FaWiersz>"
            ),
            "",
        ),
        (
            (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KwotaAkcyzy>1.00</KwotaAkcyzy><KwotaAkcyzy>2.00</KwotaAkcyzy></FaWiersz>"
            ),
            "",
        ),
        (
            (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
            ),
            "<ZwrotAkcyzy>2</ZwrotAkcyzy>",
        ),
        (
            (
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12></FaWiersz>"
            ),
            "<ZwrotAkcyzy>1</ZwrotAkcyzy><ZwrotAkcyzy>1</ZwrotAkcyzy>",
        ),
    ],
)
def test_excise_rejects_invalid_structures(rows_xml: str, refund_xml: str) -> None:
    xml = _build_xml(
        summary_xml="<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_15>123.00</P_15>",
        rows_xml=rows_xml,
        excise_refund_xml=refund_xml,
    )
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(xml)
