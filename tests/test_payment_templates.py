"""Template rendering and XML-HTML mutation tests for complex FA(3) payments (CP02).

Features (EN):
- Verifies rendering of multi-term, multi-account, factor account, paid/partial payment
  and descriptive payment methods across default, classic and ksef templates.
- Verifies independent XML-HTML consistency and mutation detection (missing term/account,
  swapped accounts, misassigned bank name, altered partial amount, dropped duplicate,
  reordered items, fabricated date or payment method).

Funkcje (PL):
- Weryfikuje prezentację wielu terminów, wielu rachunków, rachunków faktora, zapłaty i płatności
  częściowych oraz innych form płatności w szablonach default, classic i ksef.
- Weryfikuje niezależną zgodność XML-HTML i testy mutacyjne (pominięcie, zamiana, przypisanie
  banku do złego rachunku, zmiana kwoty, usunięcie duplikatu, zmiana kolejności, dopisanie danych).

File: tests/test_payment_templates.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from render_doc import render_fa3_html

TESTS_DIR = Path(__file__).resolve().parent
if str(TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(TESTS_DIR))

from test_payment_parser import _build_payment_xml  # noqa: E402
from test_source_html_consistency import (  # noqa: E402
    _class_nodes,
    _parse_html,
    assert_supported_source_matches_ksef_html,
)

TEMPLATES = ("default", "classic", "ksef")

COMPLEX_PAYMENT_XML = (
    "<Platnosc>"
    "<ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej>"
    "<ZaplataCzesciowa>"
    "<KwotaZaplatyCzesciowej>300.00</KwotaZaplatyCzesciowej>"
    "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej>"
    "<FormaPlatnosci>6</FormaPlatnosci>"
    "</ZaplataCzesciowa>"
    "<ZaplataCzesciowa>"
    "<KwotaZaplatyCzesciowej>300.00</KwotaZaplatyCzesciowej>"
    "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej>"
    "<PlatnoscInna>1</PlatnoscInna>"
    "<OpisPlatnosci>Potrącenie wzajemne</OpisPlatnosci>"
    "</ZaplataCzesciowa>"
    "<TerminPlatnosci><Termin>2027-01-15</Termin></TerminPlatnosci>"
    "<TerminPlatnosci><Termin>2027-01-15</Termin><TerminOpis>"
    "<Ilosc>30</Ilosc><Jednostka>dni</Jednostka>"
    "<ZdarzeniePoczatkowe>od daty wystawienia</ZdarzeniePoczatkowe>"
    "</TerminOpis></TerminPlatnosci>"
    "<PlatnoscInna>1</PlatnoscInna>"
    "<OpisPlatnosci>Rozliczenie ratalne</OpisPlatnosci>"
    "<RachunekBankowy>"
    "<NrRB>PL61109010140000071219812874</NrRB>"
    "<SWIFT>WBKPPLPP</SWIFT>"
    "<RachunekWlasnyBanku>1</RachunekWlasnyBanku>"
    "<NazwaBanku>Bank Alfa S.A.</NazwaBanku>"
    "<OpisRachunku>Rachunek główny PLN</OpisRachunku>"
    "</RachunekBankowy>"
    "<RachunekBankowy>"
    "<NrRB>PL27114020040000300201355387</NrRB>"
    "<NazwaBanku>Bank Beta S.A.</NazwaBanku>"
    "</RachunekBankowy>"
    "<RachunekBankowyFaktora>"
    "<NrRB>PL99102010260000042270201111</NrRB>"
    "<SWIFT>BPKOPLPW</SWIFT>"
    "<NazwaBanku>Faktor Bank S.A.</NazwaBanku>"
    "<OpisRachunku>Rachunek cesyjny</OpisRachunku>"
    "</RachunekBankowyFaktora>"
    "</Platnosc>"
)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_complex_payment_all_templates(template: str) -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)

    assert "Zapłacono w części" in html
    assert "Inna: Rozliczenie ratalne" in html
    assert len(_class_nodes(root, "payment-term-item")) == 2
    assert len(_class_nodes(root, "payment-partial-row")) == 2
    assert len(_class_nodes(root, "bank-account-card")) == 2
    assert len(_class_nodes(root, "factor-account-card")) == 1
    assert "Bank Alfa S.A." in html
    assert "Bank Beta S.A." in html
    assert "Faktor Bank S.A." in html
    assert "Rachunek cesyjny" in html

    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_paid_invoice_and_missing_optional_blocks_no_empty_sections(template: str) -> None:
    xml = _build_payment_xml(
        "<Platnosc><Zaplacono>1</Zaplacono><DataZaplaty>2026-12-29</DataZaplaty></Platnosc>"
    )
    html = render_fa3_html(xml, template=template)
    root = _parse_html(html)
    assert "Zapłacono" in html
    assert not _class_nodes(root, "payment-terms")
    assert not _class_nodes(root, "payment-partials")
    assert not _class_nodes(root, "payment-accounts")
    assert not _class_nodes(root, "payment-factor-accounts")
    assert "Forma płatności" not in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


@pytest.mark.parametrize("template", TEMPLATES)
def test_render_complex_payment_combined_with_fx_and_mpp(template: str) -> None:
    xml = _build_payment_xml(
        COMPLEX_PAYMENT_XML,
        currency="EUR",
        p_18a="1",
        totals=(
            "<P_13_1>5000.00</P_13_1><P_14_1>1150.00</P_14_1>"
            "<P_14_1W>4887.50</P_14_1W><P_15>6150.00</P_15>"
        ),
        rows=(
            "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_6A>2026-12-28</P_6A>"
            "<P_7>Towar z załącznika 15</P_7><P_8A>szt.</P_8A><P_8B>1</P_8B>"
            "<P_9A>5000.00</P_9A><P_11>5000.00</P_11><P_12>23</P_12>"
            "<P_12_Zal_15>1</P_12_Zal_15><KursWaluty>4.2500</KursWaluty></FaWiersz>"
        ),
    )
    html = render_fa3_html(xml, template=template)
    assert "Mechanizm podzielonej płatności" in html
    assert "Załącznik nr 15" in html
    assert "EUR" in html
    assert "Faktor Bank S.A." in html
    if template == "ksef":
        assert_supported_source_matches_ksef_html(xml, html)


def test_mutation_detects_missing_due_term() -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template="ksef")
    target = '<li class="payment-term-item"><span class="term-date">15.01.2027</span></li>'
    assert target in html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, html.replace(target, "", 1))


def test_mutation_detects_missing_bank_account() -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template="ksef")
    target = (
        '<div class="bank-account-card">'
        '<p class="account-number"><strong>Nr rachunku:</strong> <span>PL27114020040000300201355387</span></p>'
        '<p class="account-bank"><strong>Nazwa banku:</strong> <span>Bank Beta S.A.</span></p></div>'
    )
    assert target in html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, html.replace(target, "", 1))


def test_mutation_detects_swapped_bank_accounts() -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template="ksef")
    swapped = (
        html.replace("PL61109010140000071219812874", "__TMP__")
        .replace("PL27114020040000300201355387", "PL61109010140000071219812874")
        .replace("__TMP__", "PL27114020040000300201355387")
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)


def test_mutation_detects_bank_name_assigned_to_wrong_account() -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template="ksef")
    swapped = (
        html.replace("Bank Alfa S.A.", "__TMP__")
        .replace("Bank Beta S.A.", "Bank Alfa S.A.")
        .replace("__TMP__", "Bank Beta S.A.")
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)


def test_mutation_detects_altered_partial_payment_amount() -> None:
    xml = _build_payment_xml(COMPLEX_PAYMENT_XML)
    html = render_fa3_html(xml, template="ksef")
    mutated = html.replace("300,00 PLN", "301,00 PLN", 1)
    assert mutated != html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, mutated)


def test_mutation_detects_removed_duplicate_partial_payment() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej>"
        "<ZaplataCzesciowa><KwotaZaplatyCzesciowej>250.00</KwotaZaplatyCzesciowej>"
        "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej></ZaplataCzesciowa>"
        "<ZaplataCzesciowa><KwotaZaplatyCzesciowej>250.00</KwotaZaplatyCzesciowej>"
        "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej></ZaplataCzesciowa>"
        "</Platnosc>"
    )
    html = render_fa3_html(xml, template="ksef")
    dup_row = (
        '<tr class="payment-partial-row"><td>2</td>'
        '<td class="partial-date">20.12.2026</td>'
        '<td class="number partial-amount">250,00 PLN</td>'
        '<td class="partial-method">—</td></tr>'
    )
    assert dup_row in html
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, html.replace(dup_row, "", 1))


def test_mutation_detects_reordered_due_terms() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<TerminPlatnosci><Termin>2027-01-10</Termin></TerminPlatnosci>"
        "<TerminPlatnosci><Termin>2027-01-20</Termin></TerminPlatnosci>"
        "</Platnosc>"
    )
    html = render_fa3_html(xml, template="ksef")
    swapped = (
        html.replace("10.01.2027", "__TMP__")
        .replace("20.01.2027", "10.01.2027")
        .replace("__TMP__", "20.01.2027")
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, swapped)


def test_mutation_detects_fabricated_date_or_payment_method() -> None:
    xml = _build_payment_xml(
        "<Platnosc><RachunekBankowy><NrRB>PL61109010140000071219812874</NrRB>"
        "<NazwaBanku>Bank Alfa</NazwaBanku></RachunekBankowy></Platnosc>"
    )
    html = render_fa3_html(xml, template="ksef")
    # Injecting a non-existent payment form
    fabricated_form = html.replace(
        '<div class="payment-group payment-accounts">',
        '<table class="payments"><tbody><tr class="payment-method">'
        "<td>Forma płatności</td><td>Przelew</td></tr></tbody></table>"
        '<div class="payment-group payment-accounts">',
        1,
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, fabricated_form)

    # Injecting a non-existent due term
    fabricated_term = html.replace(
        '<div class="payment-group payment-accounts">',
        '<div class="payment-group payment-terms"><ol class="payment-terms-list">'
        '<li class="payment-term-item"><span class="term-date">30.12.2026</span></li>'
        '</ol></div><div class="payment-group payment-accounts">',
        1,
    )
    with pytest.raises(AssertionError):
        assert_supported_source_matches_ksef_html(xml, fabricated_term)
