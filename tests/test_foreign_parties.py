"""Tests for FA(3) EU and foreign party identifiers across all templates.

Features (EN):
- Verifies Podmiot1/PrefiksPodatnika and Podmiot2 KodUE/NrVatUE, KodKraju/NrID, BrakID.
- Verifies exact preservation of source identifiers without automatic prefixing.
- Rejects invalid or ambiguous DaneIdentyfikacyjne combinations.

Funkcje (PL):
- Weryfikuje PrefiksPodatnika sprzedawcy oraz KodUE/NrVatUE, KodKraju/NrID i BrakID nabywcy.
- Sprawdza zachowanie oryginalnych wartości identyfikatorów bez automatycznego dopisywania prefiksów.
- Odrzuca błędne i niejednoznaczne kombinacje pól w DaneIdentyfikacyjne.

File: tests/test_foreign_parties.py
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from render_doc import UnsupportedDocumentError
from render_doc import render_fa3_html as render_invoice_html

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"
TEMPLATES = ("default", "classic", "ksef")


def _normalize_text(html: str) -> str:
    text = re.sub(r"<style[^>]*>.*?</style>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _section_text(html: str, template: str, heading: str) -> str:
    if template == "default":
        m = re.search(rf"<section><h2>{heading}</h2>(.*?)</section>", html, flags=re.DOTALL)
    elif template == "classic":
        m = re.search(rf"<td><h2>{heading}</h2>(.*?)</td>", html, flags=re.DOTALL)
    else:
        m = re.search(rf'<div class="party-card"><h2>{heading}</h2>(.*?)</div>', html, flags=re.DOTALL)
    assert m is not None, f"Missing '{heading}' section in template={template}"
    return _normalize_text(m.group(1))


def _build_invoice(
    *,
    seller_prefix: str | None = None,
    buyer_id_xml: str,
    buyer_name: str | None = "Buyer Entity",
    buyer_address_xml: str = "<Adres><KodKraju>DE</KodKraju><AdresL1>Teststrasse 1, Berlin</AdresL1></Adres>",
    rate: str = "23",
    net_summary_xml: str = "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1>",
    gross: str = "123.00",
) -> bytes:
    prefix_xml = f"<PrefiksPodatnika>{seller_prefix}</PrefiksPodatnika>" if seller_prefix else ""
    name_xml = f"<Nazwa>{buyer_name}</Nazwa>" if buyer_name is not None else ""
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<Faktura xmlns="{NS}">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    {prefix_xml}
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
      {buyer_id_xml}
      {name_xml}
    </DaneIdentyfikacyjne>
    {buyer_address_xml}
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>PLN</KodWaluty>
    <P_1>2026-12-30</P_1>
    <P_2>FV/2026/FP-01</P_2>
    {net_summary_xml}
    <P_15>{gross}</P_15>
    <RodzajFaktury>VAT</RodzajFaktury>
    <FaWiersz>
      <NrWierszaFa>1</NrWierszaFa>
      <P_7>Produkt testowy</P_7>
      <P_8A>szt.</P_8A>
      <P_8B>1</P_8B>
      <P_9A>100.00</P_9A>
      <P_11>100.00</P_11>
      <P_12>{rate}</P_12>
    </FaWiersz>
  </Fa>
</Faktura>"""
    return xml.encode("utf-8")


@pytest.mark.parametrize("template", TEMPLATES)
def test_seller_eu_prefix_and_buyer_vat_eu_wdt(template: str) -> None:
    xml = _build_invoice(
        seller_prefix="PL",
        buyer_id_xml="<KodUE>DE</KodUE><NrVatUE>123456789</NrVatUE>",
        buyer_name="Synthetic EU Buyer GmbH",
        rate="0 WDT",
        net_summary_xml="<P_13_6_2>100.00</P_13_6_2>",
        gross="100.00",
    )
    html = render_invoice_html(xml, template=template)
    seller = _section_text(html, template, "Sprzedawca")
    buyer = _section_text(html, template, "Nabywca")

    assert "NIP: 5861395557" in seller
    assert "PL5861395557" not in seller
    assert "Prefiks VAT UE: PL" in seller

    assert "Synthetic EU Buyer GmbH" in buyer
    assert "VAT UE: DE 123456789" in buyer
    assert "NIP:" not in buyer


@pytest.mark.parametrize("template", TEMPLATES)
def test_buyer_foreign_country_and_nr_id_export(template: str) -> None:
    xml = _build_invoice(
        buyer_id_xml="<KodKraju>US</KodKraju><NrID>SYNTH-0001</NrID>",
        buyer_name="Synthetic Overseas Buyer Inc.",
        buyer_address_xml="<Adres><KodKraju>US</KodKraju><AdresL1>1 Test Street, New York</AdresL1></Adres>",
        rate="0 EX",
        net_summary_xml="<P_13_6_3>100.00</P_13_6_3>",
        gross="100.00",
    )
    html = render_invoice_html(xml, template=template)
    seller = _section_text(html, template, "Sprzedawca")
    buyer = _section_text(html, template, "Nabywca")

    assert "Prefiks VAT UE:" not in seller
    assert "Synthetic Overseas Buyer Inc." in buyer
    assert "ID podatkowe (US): SYNTH-0001" in buyer
    assert "NIP:" not in buyer


@pytest.mark.parametrize("template", TEMPLATES)
def test_buyer_nr_id_without_country_does_not_guess_country(template: str) -> None:
    xml = _build_invoice(
        buyer_id_xml="<NrID>EXT-9988/A</NrID>",
        buyer_name="Foreign Without Country Co.",
        buyer_address_xml="",
    )
    html = render_invoice_html(xml, template=template)
    buyer = _section_text(html, template, "Nabywca")

    assert "Foreign Without Country Co." in buyer
    assert "ID podatkowe: EXT-9988/A" in buyer
    assert "ID podatkowe (" not in buyer


@pytest.mark.parametrize("template", TEMPLATES)
def test_buyer_brak_id_with_and_without_optional_name(template: str) -> None:
    xml_named = _build_invoice(
        buyer_id_xml="<BrakID>1</BrakID>",
        buyer_name="Konsument bez ID",
        buyer_address_xml="<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Prosta 2</AdresL1></Adres>",
    )
    buyer_named = _section_text(render_invoice_html(xml_named, template=template), template, "Nabywca")
    assert "Konsument bez ID" in buyer_named
    assert "Brak identyfikatora podatkowego" in buyer_named
    assert "NIP:" not in buyer_named

    xml_unnamed = _build_invoice(
        buyer_id_xml="<BrakID>1</BrakID>",
        buyer_name=None,
        buyer_address_xml="",
    )
    buyer_unnamed = _section_text(render_invoice_html(xml_unnamed, template=template), template, "Nabywca")
    assert "Brak identyfikatora podatkowego" in buyer_unnamed
    assert "()" not in buyer_unnamed


@pytest.mark.parametrize("template", TEMPLATES)
def test_polish_buyer_nip_regression_free(template: str) -> None:
    xml = _build_invoice(
        buyer_id_xml="<NIP>9581652130</NIP>",
        buyer_name="Polski Nabywca Sp. z o.o.",
        buyer_address_xml="<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Polska 10, Gdańsk</AdresL1></Adres>",
    )
    html = render_invoice_html(xml, template=template)
    seller = _section_text(html, template, "Sprzedawca")
    buyer = _section_text(html, template, "Nabywca")

    assert "Prefiks VAT UE:" not in seller
    assert "NIP: 5861395557" in seller
    assert "Polski Nabywca Sp. z o.o." in buyer
    assert "NIP: 9581652130" in buyer
    assert "VAT UE:" not in buyer
    assert "ID podatkowe" not in buyer


@pytest.mark.parametrize("template", TEMPLATES)
def test_source_identifiers_preserved_without_normalization(template: str) -> None:
    xml = _build_invoice(
        seller_prefix="PL",
        buyer_id_xml="<KodUE>XI</KodUE><NrVatUE>001234567</NrVatUE>",
        buyer_name="Northern Ireland Ltd.",
    )
    html = render_invoice_html(xml, template=template)
    seller = _section_text(html, template, "Sprzedawca")
    buyer = _section_text(html, template, "Nabywca")

    assert "Prefiks VAT UE: PL" in seller
    assert "VAT UE: XI 001234567" in buyer


@pytest.mark.parametrize(
    "bad_buyer_id_xml",
    [
        "<KodUE>DE</KodUE>",
        "<NrVatUE>123456789</NrVatUE>",
        "<KodUE>XX</KodUE><NrVatUE>123456789</NrVatUE>",
        "<KodKraju>US</KodKraju>",
        "<KodKraju>USA</KodKraju><NrID>SYNTH-0001</NrID>",
        "<NIP>9581652130</NIP><NrID>SYNTH-0001</NrID>",
        "<BrakID>2</BrakID>",
        "<BrakID>1</BrakID><NIP>9581652130</NIP>",
    ],
)
def test_invalid_buyer_identity_combinations_rejected(bad_buyer_id_xml: str) -> None:
    xml = _build_invoice(buyer_id_xml=bad_buyer_id_xml)
    with pytest.raises(UnsupportedDocumentError):
        render_invoice_html(xml)


def test_invalid_seller_tax_prefix_rejected() -> None:
    xml = _build_invoice(
        seller_prefix="ZZ",
        buyer_id_xml="<NIP>9581652130</NIP>",
    )
    with pytest.raises(UnsupportedDocumentError):
        render_invoice_html(xml)
