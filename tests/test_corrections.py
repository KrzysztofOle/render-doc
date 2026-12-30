"""Tests for FA(3) corrective invoices (RodzajFaktury=KOR) across all templates.

Features (EN):
- Verifies DaneFaKorygowanej (KSeF and outside-KSeF), PrzyczynaKorekty, TypKorekty,
  OkresFaKorygowanej, NrFaKorygowany and line-level StanPrzed=1.
- Confirms clear separation between before-correction and after-correction lines
  and preserves source values (including negative summary amounts and duplicate NrWierszaFa).
- Rejects invalid correction combinations and correction elements on VAT invoices.

Funkcje (PL):
- Weryfikuje DaneFaKorygowanej (KSeF i poza KSeF), PrzyczynaKorekty, TypKorekty,
  OkresFaKorygowanej, NrFaKorygowany oraz StanPrzed=1 na poziomie pozycji.
- Potwierdza wyraźne rozróżnienie wierszy przed i po korekcie oraz zachowanie wartości źródłowych.
- Odrzuca nieprawidłowe kombinacje pól korekty oraz elementy korekty na zwykłych fakturach VAT.

File: tests/test_corrections.py
"""

from __future__ import annotations

import re
from html import unescape

import pytest

from render_doc import UnsupportedDocumentError, render_fa3_html

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"
TEMPLATES = ("default", "classic", "ksef")


def _normalize(html: str) -> str:
    text = re.sub(r"<style[^>]*>.*?</style>", " ", html, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<script[^>]*>.*?</script>", " ", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _build_kor(
    *,
    invoice_type: str = "KOR",
    correction_xml: str = """
    <PrzyczynaKorekty>Zmniejszenie ilosci</PrzyczynaKorekty>
    <DaneFaKorygowanej>
      <DataWystFaKorygowanej>2026-12-30</DataWystFaKorygowanej>
      <NrFaKorygowanej>FV/2026/001</NrFaKorygowanej>
      <NrKSeF>1</NrKSeF>
      <NrKSeFFaKorygowanej>5861395557-20261230-5CCB79-CA4B70-28</NrKSeFFaKorygowanej>
    </DaneFaKorygowanej>""",
    lines_xml: str = """
    <FaWiersz>
      <NrWierszaFa>1</NrWierszaFa>
      <P_7>Usluga podstawowa</P_7>
      <P_8A>usl.</P_8A>
      <P_8B>1</P_8B>
      <P_9A>100</P_9A>
      <P_11>100.00</P_11>
      <P_12>23</P_12>
      <StanPrzed>1</StanPrzed>
    </FaWiersz>
    <FaWiersz>
      <NrWierszaFa>1</NrWierszaFa>
      <P_7>Usluga podstawowa</P_7>
      <P_8A>usl.</P_8A>
      <P_8B>0.5</P_8B>
      <P_9A>100</P_9A>
      <P_11>50.00</P_11>
      <P_12>23</P_12>
    </FaWiersz>""",
    p13_1: str = "-50.00",
    p14_1: str = "-11.50",
    p15: str = "-61.50",
) -> bytes:
    xml = f"""<?xml version="1.0" encoding="utf-8"?>
<Faktura xmlns="{NS}">
  <Naglowek>
    <KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>
    <WariantFormularza>3</WariantFormularza>
    <DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>
  </Naglowek>
  <Podmiot1>
    <DaneIdentyfikacyjne>
      <NIP>5861395557</NIP>
      <Nazwa>Syntetyczny Sprzedawca Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1>
    </Adres>
  </Podmiot1>
  <Podmiot2>
    <DaneIdentyfikacyjne>
      <NIP>9581248159</NIP>
      <Nazwa>Syntetyczny Nabywca Sp. z o.o.</Nazwa>
    </DaneIdentyfikacyjne>
    <Adres>
      <KodKraju>PL</KodKraju>
      <AdresL1>ul. Nabywcy 2, 80-001 Gdańsk</AdresL1>
    </Adres>
    <JST>2</JST>
    <GV>2</GV>
  </Podmiot2>
  <Fa>
    <KodWaluty>PLN</KodWaluty>
    <P_1>2026-12-30</P_1>
    <P_2>KOR/2026/001</P_2>
    <P_13_1>{p13_1}</P_13_1>
    <P_14_1>{p14_1}</P_14_1>
    <P_15>{p15}</P_15>
    <RodzajFaktury>{invoice_type}</RodzajFaktury>
    {correction_xml}
    {lines_xml}
  </Fa>
</Faktura>"""
    return xml.encode("utf-8")


@pytest.mark.parametrize("template", TEMPLATES)
def test_kor_sc011_before_after_and_ksef_ref(template: str) -> None:
    html = render_fa3_html(_build_kor(), template=template)
    text = _normalize(html)
    assert "korygująca" in text.lower()
    assert "Dane faktury korygowanej" in text
    assert "Zmniejszenie ilosci" in text
    assert "FV/2026/001" in text
    assert "5861395557-20261230-5CCB79-CA4B70-28" in text
    assert "Przed korektą" in text
    assert "Po korekcie" in text
    assert 'class="before-correction"' in html
    assert 'class="after-correction"' in html
    if template == "default":
        assert "-50.00 PLN" in text
        assert "-11.50 PLN" in text
        assert "-61.50 PLN" in text
    elif template == "classic":
        assert "-50,00 PLN" in text
        assert "-11,50 PLN" in text
        assert "-61,50 PLN" in text
    else:
        assert "-50,00" in text
        assert "-11,50" in text
        assert "-61,50 PLN" in text
    if template == "ksef":
        assert "30.12.2026" in text
    else:
        assert "2026-12-30" in text


@pytest.mark.parametrize("template", TEMPLATES)
def test_kor_single_line_outside_ksef_with_kind(template: str) -> None:
    xml = _build_kor(
        correction_xml="""
        <PrzyczynaKorekty>Syntetyczna korekta</PrzyczynaKorekty>
        <TypKorekty>1</TypKorekty>
        <DaneFaKorygowanej>
          <DataWystFaKorygowanej>2026-11-28</DataWystFaKorygowanej>
          <NrFaKorygowanej>SYNT/E2E/0000/2026</NrFaKorygowanej>
          <NrKSeFN>1</NrKSeFN>
        </DaneFaKorygowanej>""",
        lines_xml="""
        <FaWiersz>
          <NrWierszaFa>1</NrWierszaFa>
          <P_7>Korekta</P_7>
          <P_8A>szt.</P_8A>
          <P_8B>1</P_8B>
          <P_9A>100.00</P_9A>
          <P_11>100.00</P_11>
          <P_12>23</P_12>
        </FaWiersz>""",
        p13_1="100.00",
        p14_1="23.00",
        p15="123.00",
    )
    html = render_fa3_html(xml, template=template)
    text = _normalize(html)
    assert "Syntetyczna korekta" in text
    assert "SYNT/E2E/0000/2026" in text
    assert "Poza KSeF" in text
    assert "Korekta skutkująca w dacie ujęcia faktury pierwotnej" in text
    assert "Przed korektą" not in text
    assert 'class="before-correction"' not in html


@pytest.mark.parametrize("template", TEMPLATES)
def test_kor_multiple_corrected_invoices_and_optional_fields(template: str) -> None:
    xml = _build_kor(
        correction_xml="""
        <DaneFaKorygowanej>
          <DataWystFaKorygowanej>2026-10-01</DataWystFaKorygowanej>
          <NrFaKorygowanej>FV/OLD/001</NrFaKorygowanej>
          <NrKSeFN>1</NrKSeFN>
        </DaneFaKorygowanej>
        <DaneFaKorygowanej>
          <DataWystFaKorygowanej>2026-10-15</DataWystFaKorygowanej>
          <NrFaKorygowanej>FV/OLD/002</NrFaKorygowanej>
          <NrKSeF>1</NrKSeF>
          <NrKSeFFaKorygowanej>5861395557-20261015-AAA111-BBB222-99</NrKSeFFaKorygowanej>
        </DaneFaKorygowanej>
        <OkresFaKorygowanej>2026-10-01 do 2026-10-31</OkresFaKorygowanej>
        <NrFaKorygowany>FV/FIXED/001</NrFaKorygowany>""",
    )
    html = render_fa3_html(xml, template=template)
    text = _normalize(html)
    assert "Przyczyna korekty" not in text
    assert "Typ korekty" not in text
    assert "FV/OLD/001" in text
    assert "FV/OLD/002" in text
    assert "Poza KSeF" in text
    assert "5861395557-20261015-AAA111-BBB222-99" in text
    assert "2026-10-01 do 2026-10-31" in text
    assert "FV/FIXED/001" in text


@pytest.mark.parametrize("template", TEMPLATES)
def test_kor_multiple_lines_before_after_order(template: str) -> None:
    xml = _build_kor(
        lines_xml="""
        <FaWiersz>
          <NrWierszaFa>1</NrWierszaFa>
          <P_7>Pozycja A</P_7>
          <P_8A>szt.</P_8A>
          <P_8B>2</P_8B>
          <P_9A>50.00</P_9A>
          <P_11>100.00</P_11>
          <P_12>23</P_12>
          <StanPrzed>1</StanPrzed>
        </FaWiersz>
        <FaWiersz>
          <NrWierszaFa>1</NrWierszaFa>
          <P_7>Pozycja A</P_7>
          <P_8A>szt.</P_8A>
          <P_8B>1</P_8B>
          <P_9A>50.00</P_9A>
          <P_11>50.00</P_11>
          <P_12>23</P_12>
        </FaWiersz>
        <FaWiersz>
          <NrWierszaFa>2</NrWierszaFa>
          <P_7>Pozycja B</P_7>
          <P_8A>szt.</P_8A>
          <P_8B>1</P_8B>
          <P_9A>20.00</P_9A>
          <P_11>20.00</P_11>
          <P_12>23</P_12>
          <StanPrzed>1</StanPrzed>
        </FaWiersz>
        <FaWiersz>
          <NrWierszaFa>2</NrWierszaFa>
          <P_7>Pozycja B</P_7>
          <P_8A>szt.</P_8A>
          <P_8B>3</P_8B>
          <P_9A>20.00</P_9A>
          <P_11>60.00</P_11>
          <P_12>23</P_12>
        </FaWiersz>""",
        p13_1="-10.00",
        p14_1="-2.30",
        p15="-12.30",
    )
    html = render_fa3_html(xml, template=template)
    assert html.count('class="before-correction"') == 2
    assert html.count('class="after-correction"') == 2
    assert html.index("Pozycja A") < html.index("Pozycja B")


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"correction_xml": "<PrzyczynaKorekty>Brak ref</PrzyczynaKorekty>"}, "DaneFaKorygowanej"),
        (
            {
                "invoice_type": "VAT",
                "correction_xml": """
                <DaneFaKorygowanej>
                  <DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>
                  <NrFaKorygowanej>FV/1</NrFaKorygowanej>
                  <NrKSeFN>1</NrKSeFN>
                </DaneFaKorygowanej>""",
            },
            "Nieobsługiwane pola dla faktury VAT",
        ),
        (
            {
                "invoice_type": "VAT",
                "correction_xml": "",
            },
            "StanPrzed",
        ),
        (
            {
                "correction_xml": """
                <TypKorekty>9</TypKorekty>
                <DaneFaKorygowanej>
                  <DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>
                  <NrFaKorygowanej>FV/1</NrFaKorygowanej>
                  <NrKSeFN>1</NrKSeFN>
                </DaneFaKorygowanej>""",
            },
            "TypKorekty",
        ),
        (
            {
                "correction_xml": """
                <DaneFaKorygowanej>
                  <DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>
                  <NrFaKorygowanej>FV/1</NrFaKorygowanej>
                  <NrKSeF>1</NrKSeF>
                  <NrKSeFFaKorygowanej>586-20261201-ABC</NrKSeFFaKorygowanej>
                  <NrKSeFN>1</NrKSeFN>
                </DaneFaKorygowanej>""",
            },
            "DaneFaKorygowanej",
        ),
        (
            {
                "correction_xml": """
                <DaneFaKorygowanej>
                  <DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>
                  <NrFaKorygowanej>FV/1</NrFaKorygowanej>
                  <NrKSeFN>2</NrKSeFN>
                </DaneFaKorygowanej>""",
            },
            "NrKSeFN",
        ),
        (
            {
                "correction_xml": """
                <DaneFaKorygowanej>
                  <DataWystFaKorygowanej>2026-12-01</DataWystFaKorygowanej>
                  <NrFaKorygowanej>FV/1</NrFaKorygowanej>
                  <NrKSeF>1</NrKSeF>
                  <NrKSeFFaKorygowanej>BAD REF</NrKSeFFaKorygowanej>
                </DaneFaKorygowanej>""",
            },
            "białych znaków",
        ),
        (
            {
                "lines_xml": """
                <FaWiersz>
                  <NrWierszaFa>1</NrWierszaFa>
                  <P_7>Test</P_7>
                  <P_8B>1</P_8B>
                  <P_9A>10.00</P_9A>
                  <P_11>10.00</P_11>
                  <P_12>23</P_12>
                  <StanPrzed>2</StanPrzed>
                </FaWiersz>""",
            },
            "StanPrzed",
        ),
        ({"invoice_type": "UPR"}, "zaliczkowa ZAL lub rozliczeniowa ROZ"),
    ],
)
def test_kor_rejects_invalid_structures(kwargs: dict, match: str) -> None:
    with pytest.raises(UnsupportedDocumentError, match=match):
        render_fa3_html(_build_kor(**kwargs))
