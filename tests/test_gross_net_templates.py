"""Template and XML-HTML mutation tests for FA(3) net/gross prices and values (CP02).

Features (EN):
- Verifies gross-only, dual net+gross, mixed lines, discounts, explicit zero vs absent,
  high Decimal precision and fractional quantities across default, classic and ksef.
- Verifies 9 independent XML-HTML mutation tests catching swapped net/gross, omitted values,
  altered amounts, wrong headers, altered VAT rate, re-subtracted discounts, injected
  calculated values, swapped rows and lost Decimal scale.

Funkcje (PL):
- Weryfikuje warianty brutto, netto+brutto, mieszane pozycje, rabaty, jawne zera vs braki,
  precyzję Decimal i ilości ułamkowe w szablonach default, classic i ksef.
- Weryfikuje 9 niezależnych testów mutacyjnych XML-HTML.

File: tests/test_gross_net_templates.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from render_doc import render_fa3_html

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_gross_net_parser import _build_lines_xml  # noqa: E402
from test_source_html_consistency import (  # noqa: E402
    assert_supported_source_matches_ksef_html,
)

TEMPLATES = ("default", "classic", "ksef")


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_gross_only_has_no_empty_net_columns(template: str) -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Cena brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>123.00</P_9B>"
        "<P_11A>123.00</P_11A><P_11Vat>23.00</P_11Vat><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template=template)
    assert "Cena brutto" in html
    assert "Wartość brutto" in html
    assert "Cena netto" not in html
    assert "Wartość netto" not in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_gross_with_discount_preserves_source_values(template: str) -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa 8</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>120.00</P_9B><P_10>12.00</P_10>"
        "<P_11A>108.00</P_11A><P_12>8</P_12></FaWiersz>",
        totals="<P_13_2>100.00</P_13_2><P_14_2>8.00</P_14_2><P_15>108.00</P_15>",
    )
    html = render_fa3_html(xml, template=template)
    assert "Cena brutto" in html
    assert "Rabat / obniżka" in html
    assert "Wartość brutto" in html
    assert ("108.00" if template == "default" else "108,00") in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_mixed_net_and_gross_lines_distinguishes_absent_from_zero(template: str) -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja netto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10.01</P_9A><P_11>10.01</P_11><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>10.02</P_9B><P_11A>10.02</P_11A><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Jawne zero brutto</P_7>"
        "<P_8A>kg</P_8A><P_8B>0.1250</P_8B><P_9B>0.0000</P_9B><P_11A>0.00</P_11A><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>18.16</P_13_1><P_14_1>4.18</P_14_1><P_15>22.34</P_15>",
    )
    html = render_fa3_html(xml, template=template)
    assert "Cena netto" in html
    assert "Cena brutto" in html
    assert "Wartość netto" in html
    assert "Wartość brutto" in html
    assert ("0.0000" if template == "default" else "0,0000") in html
    assert ("0.1250" if template == "default" else "0,1250") in html
    assert "—" in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_dual_net_and_gross_on_same_line(template: str) -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja pełna</P_7>"
        "<P_8A>szt.</P_8A><P_8B>2</P_8B><P_9A>50.00</P_9A><P_9B>61.50</P_9B>"
        "<P_11>100.00</P_11><P_11A>123.00</P_11A><P_11Vat>23.00</P_11Vat><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template=template)
    for token in ("Cena netto", "Cena brutto", "Wartość netto", "Wartość brutto", "Kwota VAT"):
        assert token in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


def test_mutation_detects_swapped_net_and_gross_values() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_9B>123.00</P_9B>"
        "<P_11>100.00</P_11><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template="ksef")
    swapped = html.replace(
        '<td class="number">100,00</td><td class="number">123,00</td>',
        '<td class="number">123,00</td><td class="number">100,00</td>',
        1,
    )
    assert swapped != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)


def test_mutation_detects_omitted_gross_value() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>100.00</P_9A><P_9B>123.00</P_9B>"
        "<P_11>100.00</P_11><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace('<td class="number">123,00</td>', '<td class="number">—</td>', 1)
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_altered_gross_amount() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>123.00</P_9B><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace('<td class="number">123,00</td>', '<td class="number">124,00</td>', 1)
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_wrong_column_header_label() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>123.00</P_9B><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace("Cena brutto", "Cena netto", 1)
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_altered_vat_rate() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>123.00</P_9B><P_11A>123.00</P_11A><P_12>23</P_12></FaWiersz>"
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace("<td>23%</td>", "<td>8%</td>", 1)
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_discount_subtracted_again() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>120.00</P_9B><P_10>12.00</P_10>"
        "<P_11A>108.00</P_11A><P_12>8</P_12></FaWiersz>",
        totals="<P_13_2>100.00</P_13_2><P_14_2>8.00</P_14_2><P_15>108.00</P_15>",
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace('<td class="number">108,00</td>', '<td class="number">96,00</td>', 1)
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_fabricated_calculated_value_on_mixed_row() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Netto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10.01</P_9A><P_11>10.01</P_11><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Brutto</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>10.02</P_9B><P_11A>10.02</P_11A><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>18.16</P_13_1><P_14_1>4.18</P_14_1><P_15>22.34</P_15>",
    )
    html = render_fa3_html(xml, template="ksef")
    # Fabricating a calculated gross price where source P_9B is absent
    mutated = html.replace(
        '<td class="number">10,01</td><td class="number">—</td>',
        '<td class="number">10,01</td><td class="number">12,31</td>',
        1,
    )
    assert mutated != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_swapped_values_between_rows() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja A</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>100.00</P_9B><P_11A>100.00</P_11A><P_12>23</P_12></FaWiersz>"
        "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja B</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9B>200.00</P_9B><P_11A>200.00</P_11A><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>243.90</P_13_1><P_14_1>56.10</P_14_1><P_15>300.00</P_15>",
    )
    html = render_fa3_html(xml, template="ksef")
    swapped = (
        html.replace('<td class="number">100,00</td>', "__TMP__", 1)
        .replace('<td class="number">200,00</td>', '<td class="number">100,00</td>', 1)
        .replace("__TMP__", '<td class="number">200,00</td>', 1)
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)


def test_mutation_detects_lost_decimal_scale() -> None:
    xml = _build_lines_xml(
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Precyzja</P_7>"
        "<P_8A>kg</P_8A><P_8B>0.1250</P_8B><P_9B>12.345600</P_9B><P_11A>1.54</P_11A><P_12>23</P_12></FaWiersz>",
        totals="<P_13_1>1.25</P_13_1><P_14_1>0.29</P_14_1><P_15>1.54</P_15>",
    )
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace("12,345600", "12,35", 1)
    assert mutated != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)
