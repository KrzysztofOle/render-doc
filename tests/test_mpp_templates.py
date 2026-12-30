"""Template and XML-HTML consistency tests for FA(3) MPP and Annex 15 (CP02).

Features (EN):
- Verifies rendering of Adnotacje/P_18A and FaWiersz/P_12_Zal_15 across default, classic and ksef.
- Verifies per-line Annex 15 binding, independence from MPP, and compatibility with FX and discounts.
- Verifies mutation detection for missing, spurious, or misassigned MPP and Annex 15 markers.

Funkcje (PL):
- Weryfikuje prezentację Adnotacje/P_18A i FaWiersz/P_12_Zal_15 w szablonach default, classic i ksef.
- Weryfikuje powiązanie załącznika nr 15 z pozycją, niezależność od MPP oraz zgodność z FX i rabatami.
- Weryfikuje wykrywanie braku, błędnego dodania lub przypisania oznaczeń MPP i załącznika 15 do złej pozycji.

File: tests/test_mpp_templates.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from render_doc import render_fa3_html

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_mpp_parser import _build_mpp_xml  # noqa: E402
from test_source_html_consistency import (  # noqa: E402
    _class_nodes,
    _parse_html,
    assert_supported_source_matches_ksef_html,
)

TEMPLATES = ("default", "classic", "ksef")


def _table_body_rows(html: str, template: str) -> list:
    root = _parse_html(html)
    if template == "default":
        tables = root.descendants("table")
        assert tables
        items_table = tables[0]
    else:
        items_tables = _class_nodes(root, "items")
        assert len(items_tables) == 1
        items_table = items_tables[0]
    return [row for row in items_table.descendants("tr") if row.descendants("td")]


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_mpp_and_annex_15_single_line_fa3_vat_018_shape(template: str) -> None:
    xml = _build_mpp_xml()
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)

    mpp_nodes = _class_nodes(root, "split-payment")
    assert [node.text for node in mpp_nodes] == ["Mechanizm podzielonej płatności"]

    rows = _table_body_rows(html, template)
    assert len(rows) == 1
    annex_nodes = _class_nodes(rows[0], "annex-15")
    assert [node.text for node in annex_nodes] == ["Załącznik nr 15"]

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_inactive_mpp_and_no_annex_15_omits_markers(template: str) -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>2</P_18A>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Zwykła usługa</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)

    assert not _class_nodes(root, "split-payment")
    assert not _class_nodes(root, "annex-15")
    assert "Mechanizm podzielonej płatności" not in html
    assert "Załącznik nr 15" not in html

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_mixed_lines_binds_annex_15_only_to_marked_rows(template: str) -> None:
    xml = _build_mpp_xml(
        totals="<P_13_1>20000.00</P_13_1><P_14_1>4600.00</P_14_1><P_15>24600.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja bez załącznika</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja z załącznika 15</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10000.00</P_9A><P_11>10000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
            "<FaWiersz><NrWierszaFa>3</NrWierszaFa><P_7>Pozycja trzecia bez oznaczenia</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    rows = _table_body_rows(html, template)
    assert len(rows) == 3

    assert not _class_nodes(rows[0], "annex-15")
    assert [node.text for node in _class_nodes(rows[1], "annex-15")] == ["Załącznik nr 15"]
    assert not _class_nodes(rows[2], "annex-15")

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_independence_mpp_without_annex_15(template: str) -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>1</P_18A>",
        totals="<P_13_1>1000.00</P_13_1><P_14_1>230.00</P_14_1><P_15>1230.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Dobrowolny MPP</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>1000.00</P_9A><P_11>1000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)
    assert [node.text for node in _class_nodes(root, "split-payment")] == [
        "Mechanizm podzielonej płatności"
    ]
    assert not _class_nodes(root, "annex-15")
    assert "Załącznik nr 15" not in html

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_independence_annex_15_without_mpp(template: str) -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>2</P_18A>",
        totals="<P_13_1>1000.00</P_13_1><P_14_1>230.00</P_14_1><P_15>1230.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Towar poniżej progu</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>1000.00</P_9A><P_11>1000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)
    assert not _class_nodes(root, "split-payment")
    assert "Mechanizm podzielonej płatności" not in html
    rows = _table_body_rows(html, template)
    assert [node.text for node in _class_nodes(rows[0], "annex-15")] == ["Załącznik nr 15"]

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_mpp_and_annex_15_with_fx_currency_and_identifiers(template: str) -> None:
    xml = _build_mpp_xml(
        currency="EUR",
        totals=(
            "<P_13_1>5000.00</P_13_1><P_14_1>1150.00</P_14_1>"
            "<P_14_1W>4887.50</P_14_1W><P_15>6150.00</P_15>"
        ),
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-28</P_6A>"
            "<P_7>Podzespoły elektroniczne</P_7><Indeks>EL-01</Indeks>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>5000.00</P_9A><P_11>5000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15><KursWaluty>4.2500</KursWaluty></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)
    assert [node.text for node in _class_nodes(root, "split-payment")] == [
        "Mechanizm podzielonej płatności"
    ]
    assert "EL-01" in html
    assert "EUR" in html
    rows = _table_body_rows(html, template)
    assert [node.text for node in _class_nodes(rows[0], "annex-15")] == ["Załącznik nr 15"]

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


def test_consistency_detects_missing_mpp_annotation() -> None:
    xml = _build_mpp_xml()
    html = render_fa3_html(xml, template="ksef")
    mutated, count = re.subn(
        r'<div><span class="detail-label">Adnotacje</span>'
        r'<span class="detail-value split-payment">Mechanizm podzielonej płatności</span></div>',
        "",
        html,
        count=1,
    )
    assert count == 1
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_consistency_detects_spurious_mpp_annotation() -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>2</P_18A>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Zwykła usługa</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template="ksef")
    injected = html.replace(
        "</div></section>",
        '<div><span class="detail-label">Adnotacje</span>'
        '<span class="detail-value split-payment">Mechanizm podzielonej płatności</span></div>'
        "</div></section>",
        1,
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, injected)


def test_consistency_detects_missing_annex_15_marker() -> None:
    xml = _build_mpp_xml()
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace('<br><small class="annex-15">Załącznik nr 15</small>', "", 1)
    assert mutated != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_consistency_detects_spurious_annex_15_marker() -> None:
    xml = _build_mpp_xml(
        p_18a="<P_18A>1</P_18A>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Zwykła pozycja</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>20000.00</P_9A><P_11>20000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template="ksef")
    injected = html.replace(
        "Zwykła pozycja</td>",
        'Zwykła pozycja<br><small class="annex-15">Załącznik nr 15</small></td>',
        1,
    )
    assert injected != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, injected)


def test_consistency_detects_annex_15_assigned_to_wrong_row() -> None:
    xml = _build_mpp_xml(
        totals="<P_13_1>20000.00</P_13_1><P_14_1>4600.00</P_14_1><P_15>24600.00</P_15>",
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Pozycja pierwsza</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10000.00</P_9A><P_11>10000.00</P_11>"
            "<P_12>23</P_12></FaWiersz>"
            "<FaWiersz><NrWierszaFa>2</NrWierszaFa><P_7>Pozycja druga</P_7>"
            "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>10000.00</P_9A><P_11>10000.00</P_11>"
            "<P_12>23</P_12><P_12_Zal_15>1</P_12_Zal_15></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template="ksef")
    badge = '<br><small class="annex-15">Załącznik nr 15</small>'
    swapped = html.replace(f"Pozycja druga{badge}", "Pozycja druga", 1).replace(
        "Pozycja pierwsza", f"Pozycja pierwsza{badge}", 1
    )
    assert swapped != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)
