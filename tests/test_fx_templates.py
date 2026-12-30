"""Independent XML-to-HTML consistency and mutation tests for FA(3) FX templates (CP02).

Features (EN):
- Reads expected FX values directly from XML (independent of renderer._parse_invoice).
- Verifies default, classic and ksef templates for EUR, USD and contractual-rate PLN invoices.
- Mutation tests detect currency swaps, lost/swapped rates, removed duplicates,
  substituted missing values, altered VAT in PLN and altered total due.

Funkcje (PL):
- Niezależnie odczytuje oczekiwane wartości FX z XML (bez użycia renderer._parse_invoice).
- Weryfikuje szablony default, classic i ksef dla faktur EUR, USD i PLN z kursem umownym.
- Testy mutacyjne wykrywają zamianę walut, utratę/zamianę kursów, usunięcie duplikatów,
  podstawienie brakujących wartości, zmianę VAT w PLN i zmianę należności ogółem.

File: tests/test_fx_templates.py
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from xml.etree import ElementTree

import pytest
from lxml import html as lxml_html
from test_fx_parser import _build_fx_xml
from test_source_html_consistency import assert_supported_source_matches_ksef_html

from render_doc import render_fa3_html

NS = {"fa": "http://crd.gov.pl/wzor/2025/06/25/13775/"}
TEMPLATES = ("default", "classic", "ksef")


def _pl_num(value: str) -> str:
    num = Decimal(value)
    precision = max(0, -num.as_tuple().exponent)
    return f"{num:,.{precision}f}".replace(",", "\u00a0").replace(".", ",")


def _pl_date(value: str) -> str:
    return date.fromisoformat(value).strftime("%d.%m.%Y")


def _assert_fx_html_matches_xml(xml_bytes: bytes, html: str, template: str) -> None:
    """Independently verify FX fields from XML against rendered HTML for any template."""
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml_bytes, html)
        return

    src = ElementTree.fromstring(xml_bytes)
    fa = src.find("fa:Fa", NS)
    assert fa is not None
    doc = lxml_html.fromstring(html)

    currency = fa.findtext("fa:KodWaluty", "", NS).strip()
    p15 = fa.findtext("fa:P_15", "", NS).strip()
    src_rows = fa.findall("fa:FaWiersz", NS)
    has_line_date = any(r.find("fa:P_6A", NS) is not None for r in src_rows)
    has_line_rate = any(r.find("fa:KursWaluty", NS) is not None for r in src_rows)

    def fmt_num(v: str) -> str:
        return v if template == "default" else _pl_num(v)

    # 1. Currency metadata & total due
    if currency != "PLN":
        assert currency in doc.text_content()
    if template == "classic":
        due_text = "".join(doc.xpath('//p[@class="due"]//text()'))
        assert f"{fmt_num(p15)} {currency}" in due_text
    else:
        summary_text = "".join(doc.xpath('//section[@class="summary"]//text()'))
        assert f"{fmt_num(p15)} {currency}" in summary_text

    # 2. Items table: order, duplicates, missing values, rates and line dates
    items_table = (
        doc.xpath('//table[contains(@class,"items")]')[0]
        if template == "classic"
        else doc.xpath('//section[h2[text()="Pozycje faktury"]]//table')[0]
    )
    headers = [th.text_content().strip() for th in items_table.xpath(".//thead//th")]
    assert ("Data dostawy" in headers) == has_line_date
    assert ("Kurs waluty" in headers) == has_line_rate
    # Never mislabel delivery date P_6A as exchange rate date
    assert not any("data kursu" in h.lower() for h in headers)

    body_rows = items_table.xpath(".//tbody/tr")
    assert len(body_rows) == len(src_rows)
    for src_row, tr in zip(src_rows, body_rows, strict=True):
        cells = [td.text_content().strip() for td in tr.xpath("./td")]
        assert cells[0] == src_row.findtext("fa:NrWierszaFa", "", NS).strip()
        assert f"{fmt_num(src_row.findtext('fa:P_9A', '', NS).strip())} {currency}" in cells
        assert f"{fmt_num(src_row.findtext('fa:P_11', '', NS).strip())} {currency}" in cells
        if has_line_date:
            expected_date = src_row.findtext("fa:P_6A", "", NS).strip() or "—"
            date_cells = [td.text_content().strip() for td in tr.xpath('./td[contains(@class,"line-date")]')]
            assert date_cells == [expected_date]
        if has_line_rate:
            raw_rate = src_row.findtext("fa:KursWaluty", "", NS).strip()
            expected_rate = fmt_num(raw_rate) if raw_rate else "—"
            rate_cells = [td.text_content().strip() for td in tr.xpath('./td[contains(@class,"line-rate")]')]
            assert rate_cells == [expected_rate]

    # 3. VAT in PLN (P_14_*W) separated from invoice currency VAT
    p14w_values = [
        fa.findtext(f"fa:{tag}", "", NS).strip()
        for tag in ("P_14_1W", "P_14_2W", "P_14_3W")
        if fa.findtext(f"fa:{tag}", "", NS).strip()
    ]
    if template == "classic":
        vat_table = doc.xpath('//table[@class="vat"]')[0]
        vat_headers = [th.text_content().strip() for th in vat_table.xpath(".//thead//th")]
        assert ("VAT (PLN)" in vat_headers) == bool(p14w_values)
        if p14w_values:
            pln_cells = [td.text_content().strip() for td in vat_table.xpath('.//td[contains(@class,"vat-pln")]')]
            assert [c for c in pln_cells if c != "—"] == [f"{fmt_num(v)} PLN" for v in p14w_values]
    else:
        pln_divs = [d.text_content().strip() for d in doc.xpath('//div[@class="summary-vat-pln"]')]
        assert len(pln_divs) == len(p14w_values)
        for div_text, v in zip(pln_divs, p14w_values, strict=True):
            assert f"{fmt_num(v)} PLN" in div_text

    # 4. Contractual exchange rate in WarunkiTransakcji
    c_rate = fa.findtext("fa:WarunkiTransakcji/fa:KursUmowny", "", NS).strip()
    c_curr = fa.findtext("fa:WarunkiTransakcji/fa:WalutaUmowna", "", NS).strip()
    if c_rate and c_curr:
        terms_text = "".join(
            doc.xpath('//section[h2[text()="Dokumenty i warunki transakcji"]]//text()')
        )
        assert "Kurs umowny" in terms_text
        assert f"{fmt_num(c_rate)} ({c_curr})" in terms_text


FX_CASES = [
    pytest.param(
        _build_fx_xml(),
        id="eur-single-rate",
    ),
    pytest.param(
        _build_fx_xml(
            currency="EUR",
            totals="<P_13_1>320.00</P_13_1><P_14_1>73.60</P_14_1><P_14_1W>322.69</P_14_1W><P_15>393.60</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-29</P_6A><P_7>Pozycja 1</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.33</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_6A>2026-12-22</P_6A><P_7>Pozycja 2</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>120.00</P_9A><P_11>120.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.40</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_6A>2026-12-11</P_6A><P_7>Pozycja 3</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.50</KursWaluty></FaWiersz>"
            ),
        ),
        id="eur-multi-rate-adr036",
    ),
    pytest.param(
        _build_fx_xml(
            currency="EUR",
            totals="<P_13_1>400.00</P_13_1><P_14_1>92.00</P_14_1><P_14_1W>400.20</P_14_1W><P_15>492.00</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>A1</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.40</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_6A>2026-12-10</P_6A><P_7>B1</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.30</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>A2</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.40</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>4</NrWierszaFa><P_6A>2026-12-10</P_6A><P_7>B2</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.30</KursWaluty></FaWiersz>"
            ),
        ),
        id="eur-duplicates",
    ),
    pytest.param(
        _build_fx_xml(
            currency="EUR",
            totals="<P_13_1>300.00</P_13_1><P_14_1>69.00</P_14_1><P_14_1W>298.08</P_14_1W><P_15>369.00</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-18</P_6A><P_7>Full</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.30</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Rate only</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "<KursWaluty>4.40</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_6A>2026-12-04</P_6A><P_7>Date only</P_7>"
                "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
                "</FaWiersz>"
            ),
        ),
        id="eur-incomplete",
    ),
    pytest.param(
        _build_fx_xml(
            currency="USD",
            totals=(
                "<P_13_1>100.00</P_13_1><P_14_1>23.00</P_14_1><P_14_1W>89.70</P_14_1W>"
                "<P_13_2>200.00</P_13_2><P_14_2>16.00</P_14_2><P_14_2W>63.20</P_14_2W>"
                "<P_13_3>300.00</P_13_3><P_14_3>15.00</P_14_3><P_14_3W>60.75</P_14_3W>"
                "<P_15>654.00</P_15>"
            ),
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>USD 23</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>3.90</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>USD 8</P_7><P_8A>szt.</P_8A><P_8B>2</P_8B>"
                "<P_9A>100.00</P_9A><P_11>200.00</P_11><P_12>8</P_12><KursWaluty>3.95</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>USD 5</P_7><P_8A>szt.</P_8A><P_8B>3</P_8B>"
                "<P_9A>100.00</P_9A><P_11>300.00</P_11><P_12>5</P_12><KursWaluty>4.05</KursWaluty></FaWiersz>"
            ),
        ),
        id="usd-multi-vat",
    ),
    pytest.param(
        _build_fx_xml(
            currency="EUR",
            totals="<P_13_6_1>500.00</P_13_6_1><P_13_7>100.00</P_13_7><P_15>600.00</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Zero</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>500.00</P_9A><P_11>500.00</P_11><P_12>0 KR</P_12><KursWaluty>4.30</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Zwolniona</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>zw</P_12><KursWaluty>4.30</KursWaluty></FaWiersz>"
            ),
            exemption="<Zwolnienie><P_19>1</P_19><P_19A>Art. 43 ust. 1</P_19A></Zwolnienie>",
        ),
        id="eur-untaxed-0kr-zw",
    ),
    pytest.param(
        _build_fx_xml(
            currency="EUR",
            totals="<P_13_1>200.00</P_13_1><P_14_1>46.00</P_14_1><P_14_1W>192.59</P_14_1W><P_15>246.00</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Scale 1</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>4.250000</KursWaluty></FaWiersz>"
                "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Scale 2</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>4.123456</KursWaluty></FaWiersz>"
            ),
        ),
        id="eur-decimal-scale",
    ),
    pytest.param(
        _build_fx_xml(
            currency="PLN",
            totals="<P_13_1>4300.00</P_13_1><P_14_1>989.00</P_14_1><P_15>5289.00</P_15>",
            rows=(
                "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa PLN</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
                "<P_9A>4300.00</P_9A><P_11>4300.00</P_11><P_12>23</P_12></FaWiersz>"
            ),
            terms="<WarunkiTransakcji><KursUmowny>4.300000</KursUmowny><WalutaUmowna>EUR</WalutaUmowna></WarunkiTransakcji>",
        ),
        id="pln-contractual-rate",
    ),
]


@pytest.mark.parametrize("template", TEMPLATES)
@pytest.mark.parametrize("xml_bytes", FX_CASES)
def test_fx_templates_match_independent_xml(xml_bytes: bytes, template: str) -> None:
    html = render_fa3_html(xml_bytes, template=template)
    assert "<script" not in html.lower()
    _assert_fx_html_matches_xml(xml_bytes, html, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_currency_confusion_eur_vs_pln(template: str) -> None:
    xml_bytes = _build_fx_xml()
    html = render_fa3_html(xml_bytes, template=template)
    mutated = html.replace("EUR", "PLN")
    assert mutated != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_lost_exchange_rate(template: str) -> None:
    xml_bytes = _build_fx_xml()
    html = render_fa3_html(xml_bytes, template=template)
    needle = "4.2500" if template == "default" else "4,2500"
    mutated = html.replace(needle, "—")
    assert mutated != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_swapped_rates_between_lines(template: str) -> None:
    xml_bytes = _build_fx_xml(
        currency="EUR",
        totals="<P_13_1>200.00</P_13_1><P_14_1>46.00</P_14_1><P_14_1W>203.09</P_14_1W><P_15>246.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>A</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>4.33</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>B</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12><KursWaluty>4.50</KursWaluty></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml_bytes, template=template)
    r1, r2 = ("4.33", "4.50") if template == "default" else ("4,33", "4,50")
    mutated = html.replace(r1, "__TMP__").replace(r2, r1).replace("__TMP__", r2)
    assert mutated != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_removed_duplicate_line(template: str) -> None:
    xml_bytes = _build_fx_xml(
        currency="EUR",
        totals="<P_13_1>200.00</P_13_1><P_14_1>46.00</P_14_1><P_14_1W>202.40</P_14_1W><P_15>246.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>Dup 1</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.40</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_6A>2026-12-20</P_6A><P_7>Dup 2</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.40</KursWaluty></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml_bytes, template=template)
    # Remove second <tr> in items tbody
    marker = "Dup 2"
    pos = html.index(marker)
    tr_start = html.rindex("<tr>", 0, pos)
    tr_end = html.index("</tr>", pos) + len("</tr>")
    mutated = html[:tr_start] + html[tr_end:]
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_substituted_missing_rate_or_date(template: str) -> None:
    xml_bytes = _build_fx_xml(
        currency="EUR",
        totals="<P_13_1>200.00</P_13_1><P_14_1>46.00</P_14_1><P_14_1W>197.80</P_14_1W><P_15>246.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-18</P_6A><P_7>A</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "<KursWaluty>4.30</KursWaluty></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>B</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_11>100.00</P_11><P_12>23</P_12>"
            "</FaWiersz>"
        ),
    )
    html = render_fa3_html(xml_bytes, template=template)
    mutated = html.replace('<td class="number line-rate">—</td>', '<td class="number line-rate">0</td>')
    if mutated == html:
        mutated = html.replace('<td class="line-rate">—</td>', '<td class="line-rate">0</td>')
    assert mutated != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated, template)


@pytest.mark.parametrize("template", TEMPLATES)
def test_mutation_detects_altered_vat_pln_and_total_due(template: str) -> None:
    xml_bytes = _build_fx_xml()
    html = render_fa3_html(xml_bytes, template=template)
    vat_pln = "97.75" if template == "default" else "97,75"
    mutated_vat_pln = html.replace(vat_pln, "99.99" if template == "default" else "99,99")
    assert mutated_vat_pln != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated_vat_pln, template)

    due = "123.00" if template == "default" else "123,00"
    mutated_due = html.replace(due, "124.00" if template == "default" else "124,00")
    assert mutated_due != html
    with pytest.raises(AssertionError):
        _assert_fx_html_matches_xml(xml_bytes, mutated_due, template)
