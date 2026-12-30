"""Tests for FA(3) ZAL (advance) and ROZ (settlement) invoices across all templates.

Features (EN):
- Covers single and multiple partial advances (ZaliczkaCzesciowa).
- Covers KSeF and outside-KSeF advance invoice references (FakturaZaliczkowa).
- Covers Zamowienie / ZamowienieWiersz (including ZAL without FaWiersz).
- Covers Rozliczenie (Obciazenia, Odliczenia, DoZaplaty, DoRozliczenia).
- Verifies rejection of invalid combinations and preserves VAT/KOR behavior.

Funkcje (PL):
- Testuje faktury zaliczkowe (ZAL) i rozliczeniowe (ROZ) we wszystkich 3 szablonach.
- Sprawdza jedną i wiele zaliczek, referencje KSeF i poza KSeF, zamówienie i rozliczenie.
- Weryfikuje odrzucanie błędnych kombinacji oraz brak regresji dla VAT i KOR.

File: tests/test_advances.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError, render_fa3_html

TEMPLATES = ("default", "classic", "ksef")


def _make_fa3(
    *,
    invoice_type: str = "ZAL",
    number: str = "FA/ZAL/1/2026",
    currency: str = "PLN",
    net: str = "123.00",
    vat: str = "28.29",
    gross: str = "151.29",
    extra_fa: str = "",
    lines: str | None = None,
    payment: str = (
        "<Platnosc>"
        "<TerminPlatnosci><Termin>2027-01-13</Termin></TerminPlatnosci>"
        "<FormaPlatnosci>6</FormaPlatnosci>"
        "</Platnosc>"
    ),
) -> bytes:
    if lines is None:
        lines = (
            "<FaWiersz>"
            "<NrWierszaFa>1</NrWierszaFa>"
            "<P_7>Zaliczka na usluge</P_7>"
            "<P_8A>usl.</P_8A>"
            "<P_8B>1</P_8B>"
            "<P_9A>123</P_9A>"
            "<P_11>123.00</P_11>"
            "<P_12>23</P_12>"
            "</FaWiersz>"
        )
    xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Faktura xmlns="http://crd.gov.pl/wzor/2025/06/25/13775/">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>5861395557</NIP>
      <Nazwa>Sprzedawca Test Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>
      <NIP>9581248159</NIP>
      <Nazwa>Nabywca Test Sp. z o.o.</Nazwa>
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
    <P_2>{number}</P_2>
    <P_13_1>{net}</P_13_1>
    <P_14_1>{vat}</P_14_1>
    <P_15>{gross}</P_15>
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
    <RodzajFaktury>{invoice_type}</RodzajFaktury>
    {extra_fa}
    {lines}
    {payment}
  </Fa>
</Faktura>
"""
    return xml.encode("utf-8")


@pytest.mark.parametrize("template", TEMPLATES)
def test_zal_single_partial_advance(template: str) -> None:
    xml = _make_fa3(
        invoice_type="ZAL",
        number="DEMO/ZAL/SC009",
        extra_fa=(
            "<ZaliczkaCzesciowa>"
            "<P_6Z>2026-12-30</P_6Z>"
            "<P_15Z>151.29</P_15Z>"
            "</ZaliczkaCzesciowa>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Faktura zaliczkowa" in html
    assert "advance-payments" in html
    if template == "default":
        assert "151.29 PLN" in html
        assert "2026-12-30" in html
    else:
        assert "151,29 PLN" in html
        assert ("30.12.2026" in html) or ("2026-12-30" in html)
    assert "Pozycje faktury zaliczkowej" in html
    # Must not double count advance payment into summary gross
    assert html.count("302.58") == 0
    assert html.count("302,58") == 0


@pytest.mark.parametrize("template", TEMPLATES)
def test_zal_multiple_partial_advances_with_order(template: str) -> None:
    xml = _make_fa3(
        invoice_type="ZAL",
        number="FA/ZAL/MULTI/2026",
        net="200.00",
        vat="46.00",
        gross="246.00",
        extra_fa=(
            "<ZaliczkaCzesciowa><P_6Z>2026-12-01</P_6Z><P_15Z>100.00</P_15Z></ZaliczkaCzesciowa>"
            "<ZaliczkaCzesciowa><P_6Z>2026-12-15</P_6Z><P_15Z>146.00</P_15Z><KursWalutyZW>4.2500</KursWalutyZW></ZaliczkaCzesciowa>"
            "<Zamowienie>"
            "<WartoscZamowienia>1000.00</WartoscZamowienia>"
            "<ZamowienieWiersz>"
            "<NrWierszaZam>1</NrWierszaZam>"
            "<P_7Z>Wdrozenie systemu ERP</P_7Z>"
            "<P_8AZ>usl.</P_8AZ>"
            "<P_8BZ>1</P_8BZ>"
            "<P_9AZ>813.01</P_9AZ>"
            "<P_11NettoZ>813.01</P_11NettoZ>"
            "<P_11VatZ>186.99</P_11VatZ>"
            "<P_12Z>23</P_12Z>"
            "</ZamowienieWiersz>"
            "</Zamowienie>"
        ),
        lines="",
    )
    html = render_fa3_html(xml, template=template)
    assert "Faktura zaliczkowa" in html
    assert "advance-payments" in html
    assert "order-section" in html
    assert "Wdrozenie systemu ERP" in html
    assert "4,2500" in html or "4.2500" in html
    assert "100,00" in html or "100.00" in html
    assert "146,00" in html or "146.00" in html
    assert "Pozycje faktury zaliczkowej" not in html


@pytest.mark.parametrize("template", TEMPLATES)
def test_roz_settlement_ksef_reference(template: str) -> None:
    ksef_ref = "5861395557-20261230-A6A2F5-533617-32"
    xml = _make_fa3(
        invoice_type="ROZ",
        number="DEMO/ROZ/SC010",
        extra_fa=(
            "<FakturaZaliczkowa>"
            f"<NrKSeFFaZaliczkowej>{ksef_ref}</NrKSeFFaZaliczkowej>"
            "</FakturaZaliczkowa>"
        ),
        lines=(
            "<FaWiersz>"
            "<NrWierszaFa>1</NrWierszaFa>"
            "<P_7>Usluga rozliczana po zaliczce</P_7>"
            "<P_8A>usl.</P_8A>"
            "<P_8B>1</P_8B>"
            "<P_9A>246</P_9A>"
            "<P_11>246.00</P_11>"
            "<P_12>23</P_12>"
            "</FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Faktura rozliczeniowa" in html
    assert "Rozliczone faktury zaliczkowe" in html
    assert ksef_ref in html
    assert "Wystawiona w KSeF" in html
    assert "Pozycje faktury rozliczeniowej" in html
    assert "settlement-lines-note" in html
    assert "151.29 PLN" in html or "151,29 PLN" in html


@pytest.mark.parametrize("template", TEMPLATES)
def test_roz_multiple_advance_refs_outside_ksef_and_rozliczenie(template: str) -> None:
    ksef_ref = "5861395557-20261210-111111-222222-33"
    xml = _make_fa3(
        invoice_type="ROZ",
        number="FA/ROZ/2/2026",
        extra_fa=(
            "<FakturaZaliczkowa>"
            f"<NrKSeFFaZaliczkowej>{ksef_ref}</NrKSeFFaZaliczkowej>"
            "</FakturaZaliczkowa>"
            "<FakturaZaliczkowa>"
            "<NrKSeFZN>1</NrKSeFZN>"
            "<NrFaZaliczkowej>FA/ZAL/OLD/99</NrFaZaliczkowej>"
            "</FakturaZaliczkowa>"
            "<Rozliczenie>"
            "<Obciazenia><Kwota>10.00</Kwota><Powod>Kaucja zwrotna</Powod></Obciazenia>"
            "<SumaObciazen>10.00</SumaObciazen>"
            "<Odliczenia><Kwota>20.00</Kwota><Powod>Rabat posprzedazowy</Powod></Odliczenia>"
            "<SumaOdliczen>20.00</SumaOdliczen>"
            "<DoZaplaty>141.29</DoZaplaty>"
            "</Rozliczenie>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert ksef_ref in html
    assert "FA/ZAL/OLD/99" in html
    assert "Poza KSeF" in html
    assert "settlement-section" in html
    assert "Kaucja zwrotna" in html
    assert "Rabat posprzedazowy" in html
    assert "141.29 PLN" in html or "141,29 PLN" in html
    assert html.index(ksef_ref) < html.index("FA/ZAL/OLD/99")


@pytest.mark.parametrize("template", TEMPLATES)
def test_roz_with_do_rozliczenia(template: str) -> None:
    xml = _make_fa3(
        invoice_type="ROZ",
        number="FA/ROZ/OVERPAID/2026",
        extra_fa=(
            "<FakturaZaliczkowa>"
            "<NrKSeFZN>1</NrKSeFZN>"
            "<NrFaZaliczkowej>FA/ZAL/200</NrFaZaliczkowej>"
            "</FakturaZaliczkowa>"
            "<Rozliczenie>"
            "<Odliczenia><Kwota>200.00</Kwota><Powod>Nadplata</Powod></Odliczenia>"
            "<DoRozliczenia>48.71</DoRozliczenia>"
            "</Rozliczenie>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Do rozliczenia / zwrotu" in html
    assert "48.71 PLN" in html or "48,71 PLN" in html


@pytest.mark.parametrize(
    ("kwargs", "error_fragment"),
    [
        (
            {
                "invoice_type": "VAT",
                "extra_fa": "<ZaliczkaCzesciowa><P_6Z>2026-12-30</P_6Z><P_15Z>10.00</P_15Z></ZaliczkaCzesciowa>",
            },
            "Nieobsługiwane pola dla faktury VAT",
        ),
        (
            {
                "invoice_type": "KOR",
                "extra_fa": (
                    "<DaneFaKorygowanej>"
                    "<DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>"
                    "<NrFaKorygowanej>FA/1</NrFaKorygowanej>"
                    "<NrKSeFN>1</NrKSeFN>"
                    "</DaneFaKorygowanej>"
                    "<FakturaZaliczkowa><NrKSeFFaZaliczkowej>5861395557-20261201-AAAAAA-BBBBBB-CC</NrKSeFFaZaliczkowej></FakturaZaliczkowa>"
                ),
            },
            "Nieobsługiwane pola dla faktury KOR",
        ),
        (
            {
                "invoice_type": "ROZ",
                "extra_fa": "<FakturaZaliczkowa><NrKSeFZN>2</NrKSeFZN><NrFaZaliczkowej>FA/1</NrFaZaliczkowej></FakturaZaliczkowa>",
            },
            "NrKSeFZN",
        ),
        (
            {
                "invoice_type": "ROZ",
                "extra_fa": "<Rozliczenie><DoZaplaty>10.00</DoZaplaty><DoRozliczenia>5.00</DoRozliczenia></Rozliczenie>",
            },
            "DoZaplaty albo DoRozliczenia",
        ),
        (
            {
                "invoice_type": "ZAL",
                "extra_fa": "<Zamowienie><WartoscZamowienia>100.00</WartoscZamowienia></Zamowienie>",
                "lines": "",
            },
            "ZamowienieWiersz",
        ),
    ],
)
def test_adv_rejects_invalid_structures(kwargs: dict, error_fragment: str) -> None:
    xml = _make_fa3(**kwargs)
    with pytest.raises(UnsupportedDocumentError, match=error_fragment):
        render_fa3_html(xml)


UNSUPPORTED_ORDER_LINE_FIELDS = (
    ("UU_IDZ", "uuid-123"),
    ("IndeksZ", "IND-01"),
    ("GTINZ", "05901234567890"),
    ("PKWiUZ", "62.01.11.0"),
    ("CNZ", "84713000"),
    ("PKOBZ", "1220"),
    ("P_12Z_XII", "19"),
    ("P_12Z_Zal_15", "1"),
    ("GTUZ", "GTU_12"),
    ("ProceduraZ", "TT_D"),
    ("KwotaAkcyzyZ", "12.50"),
    ("StanPrzedZ", "1"),
)


@pytest.mark.parametrize(("tag", "value"), UNSUPPORTED_ORDER_LINE_FIELDS)
def test_zal_rejects_unsupported_order_line_fields(tag: str, value: str) -> None:
    """Fail-closed: all 12 unrendered ZamowienieWiersz fields must raise explicitly."""
    xml = _make_fa3(
        invoice_type="ZAL",
        number="FA/ZAL/UNSUPPORTED/2026",
        extra_fa=(
            "<Zamowienie>"
            "<WartoscZamowienia>1000.00</WartoscZamowienia>"
            "<ZamowienieWiersz>"
            "<NrWierszaZam>1</NrWierszaZam>"
            "<P_7Z>Wdrozenie systemu ERP</P_7Z>"
            f"<{tag}>{value}</{tag}>"
            "<P_8AZ>usl.</P_8AZ>"
            "<P_8BZ>1</P_8BZ>"
            "<P_9AZ>813.01</P_9AZ>"
            "<P_11NettoZ>813.01</P_11NettoZ>"
            "<P_11VatZ>186.99</P_11VatZ>"
            "<P_12Z>23</P_12Z>"
            "</ZamowienieWiersz>"
            "</Zamowienie>"
        ),
        lines="",
    )
    with pytest.raises(UnsupportedDocumentError, match=tag):
        render_fa3_html(xml)


@pytest.mark.parametrize(
    ("invoice_type", "extra_fa"),
    [
        ("VAT", ""),
        (
            "ZAL",
            "<ZaliczkaCzesciowa><P_6Z>2026-12-30</P_6Z><P_15Z>151.29</P_15Z></ZaliczkaCzesciowa>",
        ),
        (
            "ROZ",
            (
                "<FakturaZaliczkowa><NrKSeFZN>1</NrKSeFZN><NrFaZaliczkowej>FA/ZAL/1</NrFaZaliczkowej></FakturaZaliczkowa>"
                "<Rozliczenie><DoZaplaty>100.00</DoZaplaty></Rozliczenie>"
            ),
        ),
        (
            "ROZ",
            (
                "<FakturaZaliczkowa><NrKSeFZN>1</NrKSeFZN><NrFaZaliczkowej>FA/ZAL/2</NrFaZaliczkowej></FakturaZaliczkowa>"
                "<Rozliczenie><DoRozliczenia>20.00</DoRozliczenia></Rozliczenie>"
            ),
        ),
        (
            "KOR",
            (
                "<PrzyczynaKorekty>Korekta testowa</PrzyczynaKorekty>"
                "<DaneFaKorygowanej><DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>"
                "<NrFaKorygowanej>FA/1</NrFaKorygowanej><NrKSeFN>1</NrKSeFN></DaneFaKorygowanej>"
            ),
        ),
    ],
)
def test_classic_uses_unambiguous_p15_label(invoice_type: str, extra_fa: str) -> None:
    """AUDIT-F02: classic template must label P_15 as 'Kwota należności ogółem'."""
    xml = _make_fa3(invoice_type=invoice_type, extra_fa=extra_fa)
    html = render_fa3_html(xml, template="classic")
    assert "Kwota należności ogółem: 151,29 PLN" in html
    assert '<p class="due"><strong>Do zapłaty:' not in html
    if "<DoZaplaty>" in extra_fa:
        assert "<th>Do zapłaty</th>" in html
        assert "100,00 PLN" in html
    if "<DoRozliczenia>" in extra_fa:
        assert "<th>Do rozliczenia / zwrotu</th>" in html
        assert "20,00 PLN" in html
