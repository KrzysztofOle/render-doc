"""Render a supported FA(3) invoice profile as a standalone HTML document.

Features (EN):
- Parses XML without loading DTDs, entities, or network resources.
- Renders a restricted basic VAT invoice profile (PLN and foreign currencies).
- Preserves source exchange rates, line delivery dates, VAT in PLN and contractual rates.
- Presents line discounts and identifiers, contacts, WZ, terms and footers.

Funkcje (PL):
- Parsuje XML bez wczytywania DTD, encji ani zasobów sieciowych.
- Renderuje ograniczony profil podstawowej faktury VAT (PLN i waluty obce).
- Zachowuje źródłowe kursy walut, daty dostawy pozycji, VAT w PLN i kursy umowne.
- Prezentuje rabaty i identyfikatory pozycji, kontakty, WZ, warunki transakcji i stopki.

File: src/render_doc/renderer.py
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal
from html import escape
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as package_version
from io import BytesIO

from lxml import etree

from render_doc.fragments import (
    ADVANCE_CSS,
    COMPLEX_PAYMENT_CSS,
    CORRECTION_CSS,
    CORRECTION_LINES_NOTE,
    CORRECTION_STATUS_HEADER,
    CORRECTION_TITLE,
    DISCOUNT_HEADER,
    DISCOUNT_NOTE,
    DISCOUNT_NOTE_GROSS,
    EXCISE_NOTE,
    EXCISE_REFUND_LABEL,
    FOOTER_TITLE,
    MARGIN_PROCEDURE_LABELS,
    MARGIN_SUMMARY_NOTE,
    OSS_PROCEDURE_LABEL,
    REVERSE_CHARGE_LABEL,
    SETTLEMENT_LINES_NOTE,
    SPLIT_PAYMENT_LABEL,
    TERMS_TITLE,
    advance_section_html,
    annex_15_html,
    complex_payment_html,
    correction_section_html,
    correction_state_badge,
    document_type_labels,
    footers_html,
    identifiers_html,
    is_simple_payment,
    party_extra_html,
    settlement_section_html,
    terms_rows_html,
    terms_with_contractual_rate,
)
from render_doc.ksef_template import render_ksef_template
from render_doc.ksef_verification import KsefVerification, _verification_panel


class RenderDocError(ValueError):
    """Błąd danych wejściowych renderera."""


class InvalidXmlError(RenderDocError):
    """Nie można bezpiecznie odczytać wejściowego XML."""


class UnsupportedDocumentError(RenderDocError):
    """Dokument nie należy do obsługiwanego profilu FA(3)."""


def _qualified(parent: etree._Element, name: str) -> str:
    namespace = etree.QName(parent).namespace
    return f"{{{namespace}}}{name}" if namespace else name


def _one(parent: etree._Element, name: str) -> etree._Element:
    found = parent.findall(_qualified(parent, name))
    if len(found) != 1:
        raise UnsupportedDocumentError(f"Wymagany jest dokładnie jeden element {name}.")
    return found[0]


def _text(parent: etree._Element, name: str, *, required: bool = True) -> str:
    found = parent.findall(_qualified(parent, name))
    if len(found) > 1:
        raise UnsupportedDocumentError(f"Pole {name} występuje wielokrotnie.")
    if not found:
        if required:
            raise UnsupportedDocumentError(f"Brak wymaganego pola {name}.")
        return ""
    value = found[0].text
    if value is None or not value.strip():
        if required:
            raise UnsupportedDocumentError(f"Pole {name} jest puste.")
        return ""
    return value.strip()


def _children(parent: etree._Element, allowed: set[str]) -> None:
    namespace = etree.QName(parent).namespace
    unexpected = {
        etree.QName(child).localname
        for child in parent
        if isinstance(child.tag, str)
        and (
            etree.QName(child).namespace != namespace
            or etree.QName(child).localname not in allowed
        )
    }
    if unexpected:
        raise UnsupportedDocumentError(
            "Nieobsługiwane pola: " + ", ".join(sorted(unexpected)) + "."
        )


# Official ISO 4217 currency codes from FA(3) v1-0E TKodWaluty.
_ISO_4217_CURRENCIES = frozenset(
    ["AED", "AFN", "ALL", "AMD", "ANG", "AOA", "ARS", "AUD", "AWG", "AZN", "BAM", "BBD", "BDT", "BGN", "BHD", "BIF", "BMD", "BND", "BOB", "BOV", "BRL", "BSD", "BTN", "BWP", "BYN", "BZD", "CAD", "CDF", "CHE", "CHF", "CHW", "CLF", "CLP", "CNY", "COP", "COU", "CRC", "CUC", "CUP", "CVE", "CZK", "DJF", "DKK", "DOP", "DZD", "EGP", "ERN", "ETB", "EUR", "FJD", "FKP", "GBP", "GEL", "GGP", "GHS", "GIP", "GMD", "GNF", "GTQ", "GYD", "HKD", "HNL", "HRK", "HTG", "HUF", "IDR", "ILS", "IMP", "INR", "IQD", "IRR", "ISK", "JEP", "JMD", "JOD", "JPY", "KES", "KGS", "KHR", "KMF", "KPW", "KRW", "KWD", "KYD", "KZT", "LAK", "LBP", "LKR", "LRD", "LSL", "LYD", "MAD", "MDL", "MGA", "MKD", "MMK", "MNT", "MOP", "MRU", "MUR", "MVR", "MWK", "MXN", "MXV", "MYR", "MZN", "NAD", "NGN", "NIO", "NOK", "NPR", "NZD", "OMR", "PAB", "PEN", "PGK", "PHP", "PKR", "PLN", "PYG", "QAR", "RON", "RSD", "RUB", "RWF", "SAR", "SBD", "SCR", "SDG", "SEK", "SGD", "SHP", "SLL", "SOS", "SRD", "SSP", "STN", "SVC", "SYP", "SZL", "THB", "TJS", "TMT", "TND", "TOP", "TRY", "TTD", "TWD", "TZS", "UAH", "UGX", "USD", "USN", "UYI", "UYU", "UYW", "UZS", "VES", "VND", "VUV", "WST", "XAF", "XAG", "XAU", "XBA", "XBB", "XBC", "XBD", "XCD", "XCG", "XDR", "XOF", "XPD", "XPF", "XPT", "XSU", "XUA", "XXX", "YER", "ZAR", "ZMW", "ZWL"]
)


def _decimal(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    if not re.fullmatch(r"[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)", value):
        raise UnsupportedDocumentError(
            f"Pole {name} nie ma formatu liczby dziesiętnej FA(3)."
        )
    return value


def _currency_code(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    if value not in _ISO_4217_CURRENCIES:
        raise UnsupportedDocumentError(
            f"Nieobsługiwany kod waluty w polu {name}: {value}."
        )
    return value


def _leaf(parent: etree._Element, name: str) -> str:
    """Read one required simple value without nested elements."""
    value = _text(parent, name)
    if len(_one(parent, name)):
        raise UnsupportedDocumentError(f"Pole {name} musi być pojedynczą wartością.")
    return value


def _present(parent: etree._Element, name: str) -> bool:
    return bool(parent.findall(_qualified(parent, name)))


def _optional(parent: etree._Element, name: str) -> str:
    return _leaf(parent, name) if _present(parent, name) else ""


def _groups(
    parent: etree._Element, name: str, *, limit: int
) -> list[etree._Element]:
    """Return a repeated FA(3) group within its schema limit."""
    found = parent.findall(_qualified(parent, name))
    if len(found) > limit:
        raise UnsupportedDocumentError(f"Zbyt wiele elementów {name}.")
    return found


def _fa3_date(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    try:
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            raise ValueError
        date.fromisoformat(value)
    except ValueError as exc:
        raise UnsupportedDocumentError(
            f"Pole {name} nie zawiera prawidłowej daty FA(3)."
        ) from exc
    return value


_EXEMPTION_BASES = {
    "P_19A": "Podstawa zwolnienia z VAT (ustawa lub akt wykonawczy)",
    "P_19B": "Podstawa zwolnienia z VAT (dyrektywa 2006/112/WE)",
    "P_19C": "Podstawa zwolnienia z VAT (inna podstawa prawna)",
}


def _validate_annotations(
    invoice: etree._Element,
) -> tuple[dict[str, str] | None, bool, bool, str | None]:
    annotations = invoice.findall(_qualified(invoice, "Adnotacje"))
    if len(annotations) > 1:
        raise UnsupportedDocumentError("Pole Adnotacje występuje wielokrotnie.")
    if not annotations:
        return None, False, False, None
    node = annotations[0]
    _children(
        node,
        {
            "P_16",
            "P_17",
            "P_18",
            "P_18A",
            "Zwolnienie",
            "NoweSrodkiTransportu",
            "P_23",
            "PMarzy",
        },
    )
    for field in ("P_16", "P_17", "P_23"):
        if _text(node, field) != "2":
            raise UnsupportedDocumentError(
                f"Obsługiwana jest wyłącznie nieaktywna wartość 2 w polu {field}."
            )
    reverse_charge_value = _leaf(node, "P_18")
    if reverse_charge_value not in ("1", "2"):
        raise UnsupportedDocumentError(
            "Obsługiwana jest wyłącznie wartość 1 lub 2 w polu P_18."
        )
    reverse_charge = reverse_charge_value == "1"
    split_payment_value = _leaf(node, "P_18A")
    if split_payment_value not in ("1", "2"):
        raise UnsupportedDocumentError(
            "Obsługiwana jest wyłącznie wartość 1 lub 2 w polu P_18A."
        )
    split_payment = split_payment_value == "1"
    nst = _one(node, "NoweSrodkiTransportu")
    _children(nst, {"P_22N"})
    if _text(nst, "P_22N") != "1":
        raise UnsupportedDocumentError(
            "Obsługiwany jest wyłącznie znacznik braku P_22N=1."
        )
    margin_node = _one(node, "PMarzy")
    _children(margin_node, {"P_PMarzy", "P_PMarzyN", *MARGIN_PROCEDURE_LABELS})
    margin_fields = [child for child in margin_node if isinstance(child.tag, str)]
    margin_names = [etree.QName(child).localname for child in margin_fields]
    margin_procedure: str | None = None
    if margin_names == ["P_PMarzyN"] and _text(margin_node, "P_PMarzyN") == "1":
        margin_procedure = None
    elif (
        len(margin_names) == 2
        and margin_names[0] == "P_PMarzy"
        and margin_names[1] in MARGIN_PROCEDURE_LABELS
        and _text(margin_node, "P_PMarzy") == "1"
        and _text(margin_node, margin_names[1]) == "1"
    ):
        margin_procedure = MARGIN_PROCEDURE_LABELS[margin_names[1]]
    else:
        raise UnsupportedDocumentError(
            "Obsługiwane jest wyłącznie P_PMarzyN=1 albo P_PMarzy=1 z jednym z pól "
            "P_PMarzy_2, P_PMarzy_3_1, P_PMarzy_3_2, P_PMarzy_3_3."
        )
    exemption = _one(node, "Zwolnienie")
    _children(exemption, {"P_19", "P_19N", *_EXEMPTION_BASES})
    fields = [child for child in exemption if isinstance(child.tag, str)]
    names = [etree.QName(child).localname for child in fields]
    if names == ["P_19N"] and _text(exemption, "P_19N") == "1":
        return None, split_payment, reverse_charge, margin_procedure
    if (
        len(names) != 2
        or names[0] != "P_19"
        or names[1] not in _EXEMPTION_BASES
        or any(len(child) or child.attrib for child in fields)
        or _text(exemption, "P_19") != "1"
    ):
        raise UnsupportedDocumentError("Wymagane P_19=1 i jedna podstawa lub P_19N=1.")
    basis = fields[1].text or ""
    if not basis.strip():
        raise UnsupportedDocumentError(f"Pole {names[1]} jest puste.")
    return (
        {"key": _EXEMPTION_BASES[names[1]], "value": basis},
        split_payment,
        reverse_charge,
        margin_procedure,
    )


def _additional_descriptions(
    invoice: etree._Element, row_numbers: set[str]
) -> list[dict[str, str]]:
    descriptions: list[dict[str, str]] = []
    for description in invoice.findall(_qualified(invoice, "DodatkowyOpis")):
        _children(description, {"NrWiersza", "Klucz", "Wartosc"})
        key = _text(description, "Klucz")
        row_number = _optional(description, "NrWiersza")
        if row_number:
            if row_number not in row_numbers:
                raise UnsupportedDocumentError(
                    "DodatkowyOpis/NrWiersza nie wskazuje pozycji faktury."
                )
            key = f"{key} (pozycja {row_number})"
        descriptions.append({"key": key, "value": _text(description, "Wartosc")})
    return descriptions


def _transaction_terms(
    invoice: etree._Element,
) -> tuple[list[tuple[str, list[str]]], dict[str, str] | None]:
    """Collect P_1M, WZ numbers, contracts, orders and contractual FX rate in FA(3) order."""
    terms: list[tuple[str, list[str]]] = []
    if issue_place := _optional(invoice, "P_1M"):
        terms.append(("Miejsce wystawienia", [issue_place]))
    warehouse = []
    for node in _groups(invoice, "WZ", limit=1000):
        value = (node.text or "").strip()
        if not value or len(node):
            raise UnsupportedDocumentError("Pole WZ jest puste lub złożone.")
        warehouse.append(value)
    if warehouse:
        terms.append(("Dokumenty WZ", warehouse))
    conditions = _groups(invoice, "WarunkiTransakcji", limit=1)
    if not conditions:
        return terms, None
    _children(
        conditions[0],
        {"Umowy", "Zamowienia", "KursUmowny", "WalutaUmowna"},
    )
    for group, label, number_field, date_field in (
        ("Umowy", "Umowy", "NrUmowy", "DataUmowy"),
        ("Zamowienia", "Zamówienia", "NrZamowienia", "DataZamowienia"),
    ):
        values = []
        for node in _groups(conditions[0], group, limit=100):
            _children(node, {number_field, date_field})
            number = _optional(node, number_field)
            day = (
                _fa3_date(node, date_field) if _present(node, date_field) else ""
            )
            if not number and not day:
                raise UnsupportedDocumentError(f"Element {group} jest pusty.")
            values.append(
                f"{number} z dnia {day}" if number and day else number or f"z dnia {day}"
            )
        if values:
            terms.append((label, values))
    has_rate = _present(conditions[0], "KursUmowny")
    has_currency = _present(conditions[0], "WalutaUmowna")
    if has_rate != has_currency:
        raise UnsupportedDocumentError(
            "Pola KursUmowny i WalutaUmowna muszą występować razem."
        )
    contractual_rate: dict[str, str] | None = None
    if has_rate:
        contractual_rate = {
            "rate": _decimal(conditions[0], "KursUmowny"),
            "currency": _currency_code(conditions[0], "WalutaUmowna"),
        }
    return terms, contractual_rate


def _footers(root: etree._Element) -> list[str]:
    """Read Stopka/Informacje; registry entries remain unsupported."""
    footers = []
    for footer in _groups(root, "Stopka", limit=1):
        _children(footer, {"Informacje"})
        for information in _groups(footer, "Informacje", limit=3):
            _children(information, {"StopkaFaktury"})
            footers.append(_leaf(information, "StopkaFaktury"))
    return footers


_VAT_RATES = {
    "23": ("23%", "P_13_1", "P_14_1", "P_14_1W"),
    "22": ("22%", "P_13_1", "P_14_1", "P_14_1W"),
    "8": ("8%", "P_13_2", "P_14_2", "P_14_2W"),
    "7": ("7%", "P_13_2", "P_14_2", "P_14_2W"),
    "5": ("5%", "P_13_3", "P_14_3", "P_14_3W"),
    "4": ("4%", "P_13_4", "P_14_4", "P_14_4W"),
    "3": ("3%", "P_13_4", "P_14_4", "P_14_4W"),
    "0 KR": ("0% (krajowa)", "P_13_6_1", None, None),
    "0 WDT": ("0% (WDT)", "P_13_6_2", None, None),
    "0 EX": ("0% (eksport)", "P_13_6_3", None, None),
    "zw": ("zwolniona", "P_13_7", None, None),
    "np I": ("nie podlega (np I)", "P_13_8", None, None),
    "np II": ("nie podlega (np II)", "P_13_9", None, None),
    "oo": ("odwrotne obciążenie (oo)", "P_13_10", None, None),
}

# Percentage rates that allow per-line P_11Vat (excludes 0%, zw, np I, np II, oo).
_TAXABLE_PERCENT_RATES = frozenset({"23", "22", "8", "7", "5", "4", "3"})

# Canonical FA(3) summary bands; shared bands (23/22, 8/7, 4/3) map to one P_13_* row.
_SUMMARY_BANDS: tuple[tuple[tuple[str, ...], str, str | None, str | None], ...] = (
    (("23", "22"), "P_13_1", "P_14_1", "P_14_1W"),
    (("8", "7"), "P_13_2", "P_14_2", "P_14_2W"),
    (("5",), "P_13_3", "P_14_3", "P_14_3W"),
    (("4", "3"), "P_13_4", "P_14_4", "P_14_4W"),
    (("0 KR",), "P_13_6_1", None, None),
    (("0 WDT",), "P_13_6_2", None, None),
    (("0 EX",), "P_13_6_3", None, None),
    (("zw",), "P_13_7", None, None),
    (("np I",), "P_13_8", None, None),
    (("np II",), "P_13_9", None, None),
    (("oo",), "P_13_10", None, None),
)


def _summary_band_label(codes: tuple[str, ...], observed_rates: set[str]) -> str:
    """Return display label for one FA(3) summary band based on observed line rates."""
    matched = [code for code in codes if code in observed_rates]
    if not matched:
        return _VAT_RATES[codes[0]][0]
    return " / ".join(_VAT_RATES[code][0] for code in matched)

_PAYMENT_FORMS = {
    "1": "Gotówka",
    "2": "Karta",
    "3": "Bon",
    "4": "Czek",
    "5": "Kredyt",
    "6": "Przelew",
    "7": "Płatność mobilna",
}

_PARTIAL_PAYMENT_MARKERS = {
    "1": "Zapłacono w części",
    "2": "Zapłacono w całości (płatności częściowe)",
}

_OWN_BANK_ACCOUNT_TYPES = {
    "1": "Rachunek banku/SKOK do rozliczeń nabywanych wierzytelności",
    "2": "Rachunek banku/SKOK do pobrania i przekazania należności",
    "3": "Rachunek własny banku/SKOK (gospodarka własna)",
}

_CORRECTION_KINDS = {
    "1": "Korekta skutkująca w dacie ujęcia faktury pierwotnej",
    "2": "Korekta skutkująca w dacie wystawienia faktury korygującej",
    "3": "Korekta skutkująca w dacie innej",
}


def _parse_corrected_invoice(node: etree._Element) -> dict[str, object]:
    """Parse one DaneFaKorygowanej entry in FA(3) XSD order."""
    _children(
        node,
        {
            "DataWystFaKorygowanej",
            "NrFaKorygowanej",
            "NrKSeF",
            "NrKSeFFaKorygowanej",
            "NrKSeFN",
        },
    )
    fields = [
        etree.QName(child).localname
        for child in node
        if isinstance(child.tag, str)
    ]
    if fields not in (
        ["DataWystFaKorygowanej", "NrFaKorygowanej", "NrKSeF", "NrKSeFFaKorygowanej"],
        ["DataWystFaKorygowanej", "NrFaKorygowanej", "NrKSeFN"],
    ):
        raise UnsupportedDocumentError(
            "DaneFaKorygowanej wymaga DataWystFaKorygowanej, NrFaKorygowanej "
            "oraz dokładnie jednej referencji KSeF (NrKSeF+NrKSeFFaKorygowanej lub NrKSeFN)."
        )
    issue_date = _fa3_date(node, "DataWystFaKorygowanej")
    invoice_number = _leaf(node, "NrFaKorygowanej")
    if "NrKSeFN" in fields:
        if _leaf(node, "NrKSeFN") != "1":
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 w polu NrKSeFN."
            )
        return {
            "issue_date": issue_date,
            "invoice_number": invoice_number,
            "outside_ksef": True,
            "ksef_number": "",
        }
    if _leaf(node, "NrKSeF") != "1":
        raise UnsupportedDocumentError(
            "Obsługiwana jest wyłącznie wartość 1 w polu NrKSeF."
        )
    ksef_number = _leaf(node, "NrKSeFFaKorygowanej")
    if re.search(r"\s", ksef_number):
        raise UnsupportedDocumentError(
            "Pole NrKSeFFaKorygowanej nie może zawierać białych znaków."
        )
    return {
        "issue_date": issue_date,
        "invoice_number": invoice_number,
        "outside_ksef": False,
        "ksef_number": ksef_number,
    }


def _parse_partial_advances(invoice: etree._Element) -> list[dict[str, str]]:
    """Parse FA(3) ZaliczkaCzesciowa entries preserving source order and decimals."""
    items: list[dict[str, str]] = []
    for node in _groups(invoice, "ZaliczkaCzesciowa", limit=31):
        _children(node, {"P_6Z", "P_15Z", "KursWalutyZW"})
        payment_date = _fa3_date(node, "P_6Z")
        amount = _decimal(node, "P_15Z")
        exchange_rate = (
            _decimal(node, "KursWalutyZW") if _present(node, "KursWalutyZW") else ""
        )
        items.append(
            {
                "payment_date": payment_date,
                "amount": amount,
                "exchange_rate": exchange_rate,
            }
        )
    return items


def _parse_advance_invoices(invoice: etree._Element) -> list[dict[str, object]]:
    """Parse FA(3) FakturaZaliczkowa references (KSeF or outside KSeF)."""
    refs: list[dict[str, object]] = []
    for node in _groups(invoice, "FakturaZaliczkowa", limit=100):
        _children(node, {"NrKSeFZN", "NrFaZaliczkowej", "NrKSeFFaZaliczkowej"})
        child_names = [
            etree.QName(child).localname
            for child in node
            if isinstance(child.tag, str)
        ]
        if child_names == ["NrKSeFFaZaliczkowej"]:
            refs.append(
                {
                    "outside_ksef": False,
                    "ksef_number": _leaf(node, "NrKSeFFaZaliczkowej"),
                    "invoice_number": "",
                }
            )
        elif child_names == ["NrKSeFZN", "NrFaZaliczkowej"]:
            if _leaf(node, "NrKSeFZN") != "1":
                raise UnsupportedDocumentError(
                    "Obsługiwana jest wyłącznie wartość 1 w polu NrKSeFZN."
                )
            refs.append(
                {
                    "outside_ksef": True,
                    "ksef_number": "",
                    "invoice_number": _leaf(node, "NrFaZaliczkowej"),
                }
            )
        else:
            raise UnsupportedDocumentError(
                "Element FakturaZaliczkowa wymaga NrKSeFFaZaliczkowej albo NrKSeFZN=1 i NrFaZaliczkowej."
            )
    return refs


def _parse_order(invoice: etree._Element) -> dict[str, object] | None:
    """Parse FA(3) Zamowienie and ZamowienieWiersz entries for advance/settlement invoices."""
    nodes = _groups(invoice, "Zamowienie", limit=1)
    if not nodes:
        return None
    node = nodes[0]
    _children(node, {"WartoscZamowienia", "ZamowienieWiersz"})
    order_value = _decimal(node, "WartoscZamowienia")
    lines: list[dict[str, object]] = []
    for row in node.findall(_qualified(node, "ZamowienieWiersz")):
        _children(
            row,
            {
                "NrWierszaZam",
                "UU_IDZ",
                "P_7Z",
                "IndeksZ",
                "GTINZ",
                "PKWiUZ",
                "CNZ",
                "PKOBZ",
                "P_8AZ",
                "P_8BZ",
                "P_9AZ",
                "P_11NettoZ",
                "P_11VatZ",
                "P_12Z",
                "P_12Z_XII",
                "P_12Z_Zal_15",
                "GTUZ",
                "ProceduraZ",
                "KwotaAkcyzyZ",
                "StanPrzedZ",
            },
        )
        raw_rate = _optional(row, "P_12Z")
        tax_rate = ""
        if raw_rate:
            if raw_rate not in _VAT_RATES:
                raise UnsupportedDocumentError(
                    f"Nieobsługiwana stawka VAT w polu P_12Z: {raw_rate}."
                )
            tax_rate = _VAT_RATES[raw_rate][0]
        lines.append(
            {
                "number": _text(row, "NrWierszaZam"),
                "description": _optional(row, "P_7Z"),
                "unit": _optional(row, "P_8AZ"),
                "quantity": _decimal(row, "P_8BZ") if _present(row, "P_8BZ") else "",
                "unit_net": _decimal(row, "P_9AZ") if _present(row, "P_9AZ") else "",
                "net": _decimal(row, "P_11NettoZ") if _present(row, "P_11NettoZ") else "",
                "vat": _decimal(row, "P_11VatZ") if _present(row, "P_11VatZ") else "",
                "tax_rate": tax_rate,
            }
        )
    if not lines:
        raise UnsupportedDocumentError(
            "Element Zamowienie musi zawierać co najmniej jeden element ZamowienieWiersz."
        )
    return {"value": order_value, "lines": lines}


def _parse_settlement(invoice: etree._Element) -> dict[str, object] | None:
    """Parse FA(3) Rozliczenie without inventing missing totals or balances."""
    nodes = _groups(invoice, "Rozliczenie", limit=1)
    if not nodes:
        return None
    node = nodes[0]
    _children(
        node,
        {
            "Obciazenia",
            "SumaObciazen",
            "Odliczenia",
            "SumaOdliczen",
            "DoZaplaty",
            "DoRozliczenia",
        },
    )
    charges: list[dict[str, str]] = []
    for item in _groups(node, "Obciazenia", limit=100):
        _children(item, {"Kwota", "Powod"})
        charges.append({"amount": _decimal(item, "Kwota"), "reason": _leaf(item, "Powod")})
    charges_total = (
        _decimal(node, "SumaObciazen") if _present(node, "SumaObciazen") else ""
    )
    deductions: list[dict[str, str]] = []
    for item in _groups(node, "Odliczenia", limit=100):
        _children(item, {"Kwota", "Powod"})
        deductions.append({"amount": _decimal(item, "Kwota"), "reason": _leaf(item, "Powod")})
    deductions_total = (
        _decimal(node, "SumaOdliczen") if _present(node, "SumaOdliczen") else ""
    )
    has_due = _present(node, "DoZaplaty")
    has_settle = _present(node, "DoRozliczenia")
    if has_due and has_settle:
        raise UnsupportedDocumentError(
            "Element Rozliczenie może zawierać DoZaplaty albo DoRozliczenia, nie oba jednocześnie."
        )
    return {
        "charges": charges,
        "charges_total": charges_total,
        "deductions": deductions,
        "deductions_total": deductions_total,
        "amount_due": _decimal(node, "DoZaplaty") if has_due else "",
        "amount_to_settle": _decimal(node, "DoRozliczenia") if has_settle else "",
    }


def _parse_correction(invoice: etree._Element) -> dict[str, object]:
    """Parse FA(3) correction header fields for RodzajFaktury=KOR."""
    corrected_nodes = _groups(invoice, "DaneFaKorygowanej", limit=50000)
    if not corrected_nodes:
        raise UnsupportedDocumentError(
            "Faktura korygująca KOR wymaga co najmniej jednego elementu DaneFaKorygowanej."
        )
    reason = _optional(invoice, "PrzyczynaKorekty")
    correction_kind = _optional(invoice, "TypKorekty")
    correction_kind_label = ""
    if correction_kind:
        try:
            correction_kind_label = _CORRECTION_KINDS[correction_kind]
        except KeyError as exc:
            raise UnsupportedDocumentError(
                f"Nieobsługiwana wartość pola TypKorekty: {correction_kind}."
            ) from exc
    corrected_period = _optional(invoice, "OkresFaKorygowanej")
    corrected_invoice_number = _optional(invoice, "NrFaKorygowany")
    return {
        "reason": reason,
        "correction_kind": correction_kind,
        "correction_kind_label": correction_kind_label,
        "corrected_invoices": [
            _parse_corrected_invoice(node) for node in corrected_nodes
        ],
        "corrected_period": corrected_period,
        "corrected_invoice_number": corrected_invoice_number,
    }


def _integer(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    if not re.fullmatch(r"[-+]?[0-9]+", value):
        raise UnsupportedDocumentError(
            f"Pole {name} musi zawierać liczbę całkowitą FA(3)."
        )
    return value


def _parse_payment_method(parent: etree._Element) -> tuple[str, bool, str]:
    """Parse optional choice FormaPlatnosci OR (PlatnoscInna + OpisPlatnosci)."""
    has_form = _present(parent, "FormaPlatnosci")
    has_other = _present(parent, "PlatnoscInna")
    has_desc = _present(parent, "OpisPlatnosci")
    if has_form and (has_other or has_desc):
        raise UnsupportedDocumentError(
            "Nie można łączyć FormaPlatnosci z PlatnoscInna/OpisPlatnosci."
        )
    if has_other != has_desc:
        raise UnsupportedDocumentError(
            "Pola PlatnoscInna i OpisPlatnosci muszą występować razem."
        )
    if has_form:
        form_code = _leaf(parent, "FormaPlatnosci")
        try:
            return _PAYMENT_FORMS[form_code], False, ""
        except KeyError as exc:
            raise UnsupportedDocumentError(
                "Nieobsługiwana wartość pola FormaPlatnosci."
            ) from exc
    if has_other:
        if _leaf(parent, "PlatnoscInna") != "1":
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 w polu PlatnoscInna."
            )
        return "", True, _leaf(parent, "OpisPlatnosci")
    return "", False, ""


def _parse_bank_account(node: etree._Element) -> dict[str, str]:
    """Parse TRachunekBankowy (RachunekBankowy or RachunekBankowyFaktora)."""
    allowed_order = [
        "NrRB",
        "SWIFT",
        "RachunekWlasnyBanku",
        "NazwaBanku",
        "OpisRachunku",
    ]
    _children(node, set(allowed_order))
    fields = [etree.QName(child).localname for child in node if isinstance(child.tag, str)]
    if len(fields) != len(set(fields)):
        raise UnsupportedDocumentError(
            "Powtórzone pole w elemencie rachunku bankowego."
        )
    indices = [allowed_order.index(name) for name in fields]
    if indices != sorted(indices) or "NrRB" not in fields:
        raise UnsupportedDocumentError(
            "Element rachunku bankowego wymaga pola NrRB i kolejności FA(3)."
        )
    own_code = _optional(node, "RachunekWlasnyBanku")
    own_label = ""
    if own_code:
        try:
            own_label = _OWN_BANK_ACCOUNT_TYPES[own_code]
        except KeyError as exc:
            raise UnsupportedDocumentError(
                "Nieobsługiwana wartość pola RachunekWlasnyBanku."
            ) from exc
    return {
        "number": _leaf(node, "NrRB"),
        "swift": _optional(node, "SWIFT"),
        "own_bank_account": own_code,
        "own_bank_account_label": own_label,
        "bank_name": _optional(node, "NazwaBanku"),
        "description": _optional(node, "OpisRachunku"),
    }


def _parse_due_term(node: etree._Element) -> dict[str, object]:
    """Parse TerminPlatnosci containing optional Termin and/or TerminOpis."""
    _children(node, {"Termin", "TerminOpis"})
    fields = [etree.QName(child).localname for child in node if isinstance(child.tag, str)]
    if fields not in ([], ["Termin"], ["TerminOpis"], ["Termin", "TerminOpis"]):
        raise UnsupportedDocumentError(
            "TerminPlatnosci obsługuje opcjonalne Termin oraz TerminOpis w kolejności FA(3)."
        )
    due_date = _fa3_date(node, "Termin") if "Termin" in fields else ""
    description: dict[str, str] | None = None
    if "TerminOpis" in fields:
        desc_node = _one(node, "TerminOpis")
        _children(desc_node, {"Ilosc", "Jednostka", "ZdarzeniePoczatkowe"})
        desc_fields = [
            etree.QName(child).localname
            for child in desc_node
            if isinstance(child.tag, str)
        ]
        if desc_fields != ["Ilosc", "Jednostka", "ZdarzeniePoczatkowe"]:
            raise UnsupportedDocumentError(
                "TerminOpis wymaga dokładnie pól Ilosc, Jednostka i ZdarzeniePoczatkowe w kolejności FA(3)."
            )
        description = {
            "quantity": _integer(desc_node, "Ilosc"),
            "unit": _leaf(desc_node, "Jednostka"),
            "event": _leaf(desc_node, "ZdarzeniePoczatkowe"),
        }
    return {"date": due_date, "description": description}


def _parse_partial_payment(node: etree._Element) -> dict[str, object]:
    """Parse one ZaplataCzesciowa entry."""
    allowed = {
        "KwotaZaplatyCzesciowej",
        "DataZaplatyCzesciowej",
        "FormaPlatnosci",
        "PlatnoscInna",
        "OpisPlatnosci",
    }
    _children(node, allowed)
    fields = [etree.QName(child).localname for child in node if isinstance(child.tag, str)]
    if fields not in (
        ["KwotaZaplatyCzesciowej", "DataZaplatyCzesciowej"],
        ["KwotaZaplatyCzesciowej", "DataZaplatyCzesciowej", "FormaPlatnosci"],
        [
            "KwotaZaplatyCzesciowej",
            "DataZaplatyCzesciowej",
            "PlatnoscInna",
            "OpisPlatnosci",
        ],
    ):
        raise UnsupportedDocumentError(
            "ZaplataCzesciowa wymaga KwotaZaplatyCzesciowej, DataZaplatyCzesciowej "
            "oraz opcjonalnej formy płatności w kolejności FA(3)."
        )
    form, other_form, other_desc = _parse_payment_method(node)
    return {
        "amount": _decimal(node, "KwotaZaplatyCzesciowej"),
        "date": _fa3_date(node, "DataZaplatyCzesciowej"),
        "form": form,
        "other_form": other_form,
        "other_description": other_desc,
    }


def _payment_data(invoice: etree._Element) -> dict[str, object] | None:
    payments = invoice.findall(_qualified(invoice, "Platnosc"))
    if len(payments) > 1:
        raise UnsupportedDocumentError("Pole Platnosc występuje wielokrotnie.")
    if not payments:
        return None

    payment = payments[0]
    section_rank = {
        "Zaplacono": 0,
        "DataZaplaty": 1,
        "ZnacznikZaplatyCzesciowej": 0,
        "ZaplataCzesciowa": 1,
        "TerminPlatnosci": 2,
        "FormaPlatnosci": 3,
        "PlatnoscInna": 3,
        "OpisPlatnosci": 4,
        "RachunekBankowy": 5,
        "RachunekBankowyFaktora": 6,
    }
    _children(payment, set(section_rank))
    field_order = [
        etree.QName(child).localname for child in payment if isinstance(child.tag, str)
    ]
    ranks = [section_rank[name] for name in field_order]
    if ranks != sorted(ranks):
        raise UnsupportedDocumentError(
            "Elementy w sekcji Platnosc muszą występować w kolejności FA(3)."
        )

    has_paid = _present(payment, "Zaplacono")
    has_paid_date = _present(payment, "DataZaplaty")
    has_partial_marker = _present(payment, "ZnacznikZaplatyCzesciowej")
    partial_nodes = _groups(payment, "ZaplataCzesciowa", limit=100)

    if (has_paid or has_paid_date) and (has_partial_marker or partial_nodes):
        raise UnsupportedDocumentError(
            "Nie można łączyć Zaplacono/DataZaplaty z płatnościami częściowymi."
        )
    if has_paid != has_paid_date:
        raise UnsupportedDocumentError(
            "Pola Zaplacono i DataZaplaty muszą występować razem."
        )
    if has_partial_marker != bool(partial_nodes):
        raise UnsupportedDocumentError(
            "ZnacznikZaplatyCzesciowej wymaga co najmniej jednego elementu ZaplataCzesciowa."
        )

    paid = False
    paid_date = ""
    if has_paid:
        if _leaf(payment, "Zaplacono") != "1":
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 w polu Zaplacono."
            )
        paid = True
        paid_date = _fa3_date(payment, "DataZaplaty")

    partial_marker = ""
    partial_marker_label = ""
    partial_payments: list[dict[str, object]] = []
    if has_partial_marker:
        partial_marker = _leaf(payment, "ZnacznikZaplatyCzesciowej")
        try:
            partial_marker_label = _PARTIAL_PAYMENT_MARKERS[partial_marker]
        except KeyError as exc:
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 lub 2 w polu ZnacznikZaplatyCzesciowej."
            ) from exc
        partial_payments = [_parse_partial_payment(node) for node in partial_nodes]

    due_terms = [
        term
        for node in _groups(payment, "TerminPlatnosci", limit=100)
        if (term := _parse_due_term(node))["date"] or term["description"] is not None
    ]
    payment_form, other_form, other_description = _parse_payment_method(payment)
    bank_accounts = [
        _parse_bank_account(node)
        for node in _groups(payment, "RachunekBankowy", limit=100)
    ]
    factor_accounts = [
        _parse_bank_account(node)
        for node in _groups(payment, "RachunekBankowyFaktora", limit=20)
    ]

    if not any(
        (
            paid,
            partial_payments,
            due_terms,
            payment_form,
            other_form,
            bank_accounts,
            factor_accounts,
        )
    ):
        return None

    return {
        "paid": paid,
        "paid_date": paid_date,
        "partial_marker": partial_marker,
        "partial_marker_label": partial_marker_label,
        "partial_payments": partial_payments,
        "due_terms": due_terms,
        "form": payment_form,
        "other_form": other_form,
        "other_description": other_description,
        "bank_accounts": bank_accounts,
        "factor_accounts": factor_accounts,
    }


def _address_lines(address: etree._Element) -> list[str]:
    _children(address, {"KodKraju", "AdresL1", "AdresL2"})
    return [
        value
        for field in ("KodKraju", "AdresL1", "AdresL2")
        if (value := _text(address, field, required=False))
    ]


def _contacts(party: etree._Element) -> list[list[tuple[str, str]]]:
    contacts = []
    for contact in _groups(party, "DaneKontaktowe", limit=3):
        _children(contact, {"Email", "Telefon"})
        fields = [
            (label, value)
            for label, field in (("E-mail", "Email"), ("Telefon", "Telefon"))
            if (value := _optional(contact, field))
        ]
        if not fields:
            raise UnsupportedDocumentError("Element DaneKontaktowe jest pusty.")
        contacts.append(fields)
    return contacts


# Official EU VAT country codes from FA(3) v1-0E TKodyKrajowUE.
_EU_COUNTRY_CODES = frozenset(
    {
        "AT",
        "BE",
        "BG",
        "CY",
        "CZ",
        "DK",
        "EE",
        "FI",
        "FR",
        "DE",
        "EL",
        "HR",
        "HU",
        "IE",
        "IT",
        "LV",
        "LT",
        "LU",
        "MT",
        "NL",
        "PL",
        "PT",
        "RO",
        "SK",
        "SI",
        "ES",
        "SE",
        "XI",
    }
)


def _eu_country_code(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    if value not in _EU_COUNTRY_CODES:
        raise UnsupportedDocumentError(
            f"Nieobsługiwany kod kraju UE w polu {name}: {value}."
        )
    return value


def _country_code(parent: etree._Element, name: str) -> str:
    value = _leaf(parent, name)
    if not re.fullmatch(r"[A-Z]{2}", value):
        raise UnsupportedDocumentError(
            f"Pole {name} musi zawierać dwuliterowy kod kraju ISO."
        )
    return value


def _party_identity(
    identity: etree._Element, *, buyer: bool
) -> tuple[str, dict[str, str]]:
    """Parse DaneIdentyfikacyjne for Podmiot1 or Podmiot2 (NIP, VAT UE, NrID, BrakID)."""
    if not buyer:
        _children(identity, {"NIP", "Nazwa"})
        name = _text(identity, "Nazwa")
        nip = _text(identity, "NIP")
        return f"{name} (NIP: {nip})", {"kind": "nip", "name": name, "nip": nip}

    _children(identity, {"NIP", "KodUE", "NrVatUE", "KodKraju", "NrID", "BrakID", "Nazwa"})
    fields = [
        etree.QName(child).localname
        for child in identity
        if isinstance(child.tag, str)
    ]
    if len(fields) != len(set(fields)):
        raise UnsupportedDocumentError(
            "Powtórzone pole w elemencie DaneIdentyfikacyjne nabywcy."
        )
    id_fields = [field for field in fields if field != "Nazwa"]
    name = _optional(identity, "Nazwa")

    if id_fields == ["NIP"]:
        nip = _leaf(identity, "NIP")
        label = f"NIP: {nip}"
        meta = {"kind": "nip", "name": name, "nip": nip}
    elif id_fields == ["KodUE", "NrVatUE"]:
        eu_code = _eu_country_code(identity, "KodUE")
        vat_eu = _leaf(identity, "NrVatUE")
        label = f"VAT UE: {eu_code} {vat_eu}"
        meta = {"kind": "vat_eu", "name": name, "country_code": eu_code, "vat_eu": vat_eu}
    elif id_fields == ["KodKraju", "NrID"]:
        country_code = _country_code(identity, "KodKraju")
        tax_id = _leaf(identity, "NrID")
        label = f"ID podatkowe ({country_code}): {tax_id}"
        meta = {"kind": "other_id", "name": name, "country_code": country_code, "tax_id": tax_id}
    elif id_fields == ["NrID"]:
        tax_id = _leaf(identity, "NrID")
        label = f"ID podatkowe: {tax_id}"
        meta = {"kind": "other_id", "name": name, "country_code": "", "tax_id": tax_id}
    elif id_fields == ["BrakID"]:
        if _leaf(identity, "BrakID") != "1":
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 w polu BrakID."
            )
        label = "Brak identyfikatora podatkowego"
        meta = {"kind": "no_id", "name": name}
    else:
        raise UnsupportedDocumentError(
            "Nieprawidłowa kombinacja lub kolejność identyfikatorów nabywcy w DaneIdentyfikacyjne."
        )

    display_name = f"{name} ({label})" if name else label
    return display_name, meta


def _party(
    root: etree._Element, name: str, *, buyer: bool = False
) -> tuple[str, list[str], dict[str, object]]:
    party = _one(root, name)
    allowed_fields = {"DaneIdentyfikacyjne", "Adres", "AdresKoresp", "DaneKontaktowe"}
    if buyer:
        allowed_fields.update({"JST", "GV"})
    else:
        allowed_fields.add("PrefiksPodatnika")
    _children(party, allowed_fields)
    tax_prefix = ""
    if buyer:
        for field in ("JST", "GV"):
            if _text(party, field) != "2":
                raise UnsupportedDocumentError(
                    f"Obsługiwana jest wyłącznie wartość 2 w polu {field}."
                )
    elif _present(party, "PrefiksPodatnika"):
        tax_prefix = _eu_country_code(party, "PrefiksPodatnika")
    identity = _one(party, "DaneIdentyfikacyjne")
    display_name, identity_meta = _party_identity(identity, buyer=buyer)
    addresses = party.findall(_qualified(party, "Adres"))
    if len(addresses) > 1:
        raise UnsupportedDocumentError("Wiele adresów podmiotu nie jest obsługiwanych.")
    address_lines = _address_lines(addresses[0]) if addresses else []
    correspondence = _groups(party, "AdresKoresp", limit=1)
    extra: dict[str, object] = {
        "correspondence": _address_lines(correspondence[0]) if correspondence else [],
        "contacts": _contacts(party),
        "identity": identity_meta,
    }
    if tax_prefix:
        extra["tax_prefix"] = tax_prefix
    return display_name, address_lines, extra


def _parse_invoice(
    xml_bytes: bytes,
) -> tuple[
    dict[str, object],
    list[dict[str, str]],
    list[dict[str, str | None]],
    list[dict[str, str]],
]:
    if not isinstance(xml_bytes, bytes):
        raise TypeError("xml_bytes musi mieć typ bytes.")
    parser = etree.XMLParser(
        resolve_entities=False,
        load_dtd=False,
        no_network=True,
        recover=False,
        huge_tree=False,
    )
    try:
        tree = etree.parse(BytesIO(xml_bytes), parser)
    except (etree.XMLSyntaxError, ValueError) as exc:
        raise InvalidXmlError("Nie można odczytać dokumentu XML.") from exc
    if tree.docinfo.doctype:
        raise InvalidXmlError("Dokumenty XML z deklaracją DTD nie są obsługiwane.")

    root = tree.getroot()
    if (
        etree.QName(root).localname != "Faktura"
        or etree.QName(root).namespace != "http://crd.gov.pl/wzor/2025/06/25/13775/"
    ):
        raise UnsupportedDocumentError(
            "Oczekiwano dokumentu FA(3) z elementem Faktura."
        )
    _children(root, {"Naglowek", "Podmiot1", "Podmiot2", "Fa", "Stopka"})
    header = _one(root, "Naglowek")
    _children(
        header,
        {"KodFormularza", "WariantFormularza", "DataWytworzeniaFa", "SystemInfo"},
    )
    code = _one(header, "KodFormularza")
    if code.get("kodSystemowy") != "FA (3)" or code.get("wersjaSchemy") != "1-0E":
        raise UnsupportedDocumentError(
            "Obsługiwana jest wyłącznie struktura FA(3), wersja 1-0E."
        )
    if (code.text or "").strip() != "FA":
        raise UnsupportedDocumentError("Nieobsługiwana wartość KodFormularza.")
    if _text(header, "WariantFormularza") != "3":
        raise UnsupportedDocumentError("Nieobsługiwany wariant formularza.")
    _text(header, "DataWytworzeniaFa")

    seller, seller_address, seller_extra = _party(root, "Podmiot1")
    buyer, buyer_address, buyer_extra = _party(root, "Podmiot2", buyer=True)
    invoice = _one(root, "Fa")
    allowed_invoice_fields = {
        "KodWaluty",
        "P_1",
        "P_6",
        "P_2",
        *(field for rate in _VAT_RATES.values() for field in rate[1:] if field),
        "P_13_5",
        "P_14_5",
        "P_13_11",
        "P_15",
        "FaWiersz",
        "RodzajFaktury",
        "Adnotacje",
        "DodatkowyOpis",
        "Platnosc",
        "P_1M",
        "WZ",
        "WarunkiTransakcji",
        "PrzyczynaKorekty",
        "TypKorekty",
        "DaneFaKorygowanej",
        "OkresFaKorygowanej",
        "NrFaKorygowany",
        "ZaliczkaCzesciowa",
        "FakturaZaliczkowa",
        "Zamowienie",
        "Rozliczenie",
        "ZwrotAkcyzy",
    }
    _children(invoice, allowed_invoice_fields)
    invoice_type = _text(invoice, "RodzajFaktury")
    if invoice_type not in ("VAT", "KOR", "ZAL", "ROZ"):
        raise UnsupportedDocumentError(
            "Obsługiwana jest wyłącznie faktura VAT, korygująca KOR, zaliczkowa ZAL lub rozliczeniowa ROZ."
        )
    correction_tags = (
        "PrzyczynaKorekty",
        "TypKorekty",
        "DaneFaKorygowanej",
        "OkresFaKorygowanej",
        "NrFaKorygowany",
    )
    advance_tags = (
        "ZaliczkaCzesciowa",
        "FakturaZaliczkowa",
        "Zamowienie",
        "Rozliczenie",
    )
    correction: dict[str, object] | None = None
    partial_advances: list[dict[str, str]] = []
    advance_invoices: list[dict[str, object]] = []
    order: dict[str, object] | None = None
    settlement: dict[str, object] | None = None
    if invoice_type == "KOR":
        correction = _parse_correction(invoice)
    else:
        present_corr = [tag for tag in correction_tags if _present(invoice, tag)]
        if present_corr:
            raise UnsupportedDocumentError(
                f"Nieobsługiwane pola dla faktury {invoice_type}: " + ", ".join(present_corr) + "."
            )
    if invoice_type in ("ZAL", "ROZ"):
        partial_advances = _parse_partial_advances(invoice)
        advance_invoices = _parse_advance_invoices(invoice)
        order = _parse_order(invoice)
        settlement = _parse_settlement(invoice)
    else:
        present_adv = [tag for tag in advance_tags if _present(invoice, tag)]
        if present_adv:
            raise UnsupportedDocumentError(
                f"Nieobsługiwane pola dla faktury {invoice_type}: " + ", ".join(present_adv) + "."
            )
    currency = _currency_code(invoice, "KodWaluty")
    exemption, split_payment, reverse_charge, margin_procedure = _validate_annotations(
        invoice
    )
    excise_refund = False
    if _present(invoice, "ZwrotAkcyzy"):
        if _leaf(invoice, "ZwrotAkcyzy") != "1":
            raise UnsupportedDocumentError(
                "Obsługiwana jest wyłącznie wartość 1 w polu ZwrotAkcyzy."
            )
        excise_refund = True

    rows: list[dict[str, object]] = []
    observed_rates: set[str] = set()
    has_oss_lines = False
    has_margin_lines = False
    exchange_rates: list[dict[str, str]] = []
    for row in invoice.findall(_qualified(invoice, "FaWiersz")):
        _children(
            row,
            {
                "NrWierszaFa",
                "P_6A",
                "P_7",
                "Indeks",
                "GTIN",
                "PKWiU",
                "P_8A",
                "P_8B",
                "P_9A",
                "P_9B",
                "P_10",
                "P_11",
                "P_11A",
                "P_11Vat",
                "P_12",
                "P_12_XII",
                "P_12_Zal_15",
                "KwotaAkcyzy",
                "KursWaluty",
                "StanPrzed",
            },
        )
        before_correction = False
        if _present(row, "StanPrzed"):
            if invoice_type != "KOR":
                raise UnsupportedDocumentError(
                    "Pole StanPrzed jest obsługiwane wyłącznie dla faktury korygującej KOR."
                )
            if _leaf(row, "StanPrzed") != "1":
                raise UnsupportedDocumentError(
                    "Obsługiwana jest wyłącznie wartość 1 w polu StanPrzed."
                )
            before_correction = True
        has_p12 = _present(row, "P_12")
        has_p12_xii = _present(row, "P_12_XII")
        if has_p12 and has_p12_xii:
            raise UnsupportedDocumentError(
                "Pozycja faktury nie może zawierać jednocześnie P_12 i P_12_XII."
            )
        source_rate: str | None = None
        if has_p12:
            source_rate = _text(row, "P_12")
            if source_rate not in _VAT_RATES:
                raise UnsupportedDocumentError(
                    f"Nieobsługiwana stawka VAT w polu P_12: {source_rate}."
                )
            observed_rates.add(source_rate)
            tax_rate_label = _VAT_RATES[source_rate][0]
        elif has_p12_xii:
            oss_rate = _decimal(row, "P_12_XII")
            oss_rate_dec = Decimal(oss_rate)
            if oss_rate_dec < 0 or oss_rate_dec > 100:
                raise UnsupportedDocumentError(
                    f"Nieprawidłowa stawka OSS w polu P_12_XII: {oss_rate}."
                )
            has_oss_lines = True
            tax_rate_label = f"{oss_rate}% (OSS)"
        elif margin_procedure is not None:
            has_margin_lines = True
            tax_rate_label = "marża"
        else:
            raise UnsupportedDocumentError(
                "Pozycja faktury wymaga pola P_12 lub P_12_XII."
            )
        annex_15 = False
        if _present(row, "P_12_Zal_15"):
            if _leaf(row, "P_12_Zal_15") != "1":
                raise UnsupportedDocumentError(
                    "Obsługiwana jest wyłącznie wartość 1 w polu P_12_Zal_15."
                )
            annex_15 = True
        line_vat = ""
        if row.findall(_qualified(row, "P_11Vat")):
            if source_rate is None or source_rate not in _TAXABLE_PERCENT_RATES:
                raise UnsupportedDocumentError(
                    "P_11Vat jest obsługiwane tylko dla stawek procentowych 23%, 22%, 8%, 7%, 5%, 4% i 3%."
                )
            line_vat = _decimal(row, "P_11Vat")
        line_number = _text(row, "NrWierszaFa")
        line_delivery_date = (
            _fa3_date(row, "P_6A") if _present(row, "P_6A") else ""
        )
        line_exchange_rate = (
            _decimal(row, "KursWaluty") if _present(row, "KursWaluty") else ""
        )
        if line_exchange_rate or line_delivery_date:
            exchange_rates.append(
                {
                    "scope": "line",
                    "line_number": line_number,
                    "exchange_rate": line_exchange_rate,
                    "delivery_date": line_delivery_date,
                }
            )
        unit_net = _decimal(row, "P_9A") if _present(row, "P_9A") else ""
        unit_gross = _decimal(row, "P_9B") if _present(row, "P_9B") else ""
        if not unit_net and not unit_gross:
            raise UnsupportedDocumentError(
                "Pozycja faktury wymaga pola P_9A lub P_9B."
            )
        net = _decimal(row, "P_11") if _present(row, "P_11") else ""
        gross = _decimal(row, "P_11A") if _present(row, "P_11A") else ""
        if not net and not gross:
            raise UnsupportedDocumentError(
                "Pozycja faktury wymaga pola P_11 lub P_11A."
            )
        excise_amount = (
            _decimal(row, "KwotaAkcyzy") if _present(row, "KwotaAkcyzy") else ""
        )
        rows.append(
            {
                "number": line_number,
                "description": _text(row, "P_7"),
                "unit": _text(row, "P_8A", required=False),
                "quantity": _decimal(row, "P_8B"),
                "unit_net": unit_net,
                "unit_gross": unit_gross,
                "net": net,
                "gross": gross,
                "line_vat": line_vat,
                "tax_rate": tax_rate_label,
                "tax_kind": (
                    "oss"
                    if has_p12_xii
                    else ("margin" if source_rate is None else "standard")
                ),
                "identifiers": [
                    (field, value)
                    for field in ("Indeks", "GTIN", "PKWiU")
                    if (value := _optional(row, field))
                ],
                "discount": (
                    _decimal(row, "P_10") if _present(row, "P_10") else ""
                ),
                "excise": excise_amount,
                "delivery_date": line_delivery_date,
                "exchange_rate": line_exchange_rate,
                "annex_15": annex_15,
                "before_correction": before_correction,
            }
        )
    if not rows and not (invoice_type in ("ZAL", "ROZ") and order is not None):
        raise UnsupportedDocumentError(
            "Faktura musi zawierać co najmniej jedną pozycję."
        )

    issue_date = _fa3_date(invoice, "P_1")
    delivery_date = (
        _fa3_date(invoice, "P_6") if invoice.findall(_qualified(invoice, "P_6")) else ""
    )
    additional_descriptions = _additional_descriptions(
        invoice, {str(row["number"]) for row in rows}
    )
    if exemption is not None:
        if "zw" not in observed_rates:
            raise UnsupportedDocumentError("P_19 wymaga pozycji ze stawką zw.")
        additional_descriptions.insert(0, exemption)
    payment = _payment_data(invoice)
    payment_due_date = (
        str(payment["due_terms"][0]["date"])
        if payment and payment["due_terms"] and payment["due_terms"][0]["date"]
        else ""
    )
    payment_form = str(payment["form"]) if payment else ""
    bank_account = (
        str(payment["bank_accounts"][0]["number"])
        if payment and payment["bank_accounts"]
        else ""
    )
    summary: list[dict[str, str | None]] = []
    for codes, net_field, tax_field, tax_pln_field in _SUMMARY_BANDS:
        label = _summary_band_label(codes, observed_rates)
        has_net = _present(invoice, net_field)
        has_tax = bool(tax_field and _present(invoice, tax_field))
        has_tax_pln = bool(tax_pln_field and _present(invoice, tax_pln_field))
        if has_tax_pln and currency == "PLN":
            raise UnsupportedDocumentError(
                f"Pole {tax_pln_field} nie jest obsługiwane dla waluty PLN."
            )
        if has_tax_pln and not (has_net and has_tax):
            raise UnsupportedDocumentError(
                f"Pole {tax_pln_field} wymaga obecności {net_field} i {tax_field}."
            )
        if (has_net != has_tax) and tax_field:
            raise UnsupportedDocumentError(
                f"Niepełne podsumowanie VAT dla stawki {label}: wymagane pola "
                f"{net_field} i {tax_field}."
            )
        if any(code in observed_rates for code in codes) and not has_net:
            required = f"{net_field} i {tax_field}" if tax_field else net_field
            raise UnsupportedDocumentError(
                f"Brak wymaganych pól sumarycznych dla stawki {label}: {required}."
            )
        if has_net:
            summary.append(
                {
                    "rate": label,
                    "net": _decimal(invoice, net_field),
                    "vat": _decimal(invoice, tax_field)
                    if tax_field and has_tax
                    else None,
                    "vat_pln": _decimal(invoice, tax_pln_field)
                    if tax_pln_field and has_tax_pln
                    else None,
                }
            )
    has_oss_net = _present(invoice, "P_13_5")
    has_oss_tax = _present(invoice, "P_14_5")
    if has_oss_tax and not has_oss_net:
        raise UnsupportedDocumentError("Pole P_14_5 wymaga obecności P_13_5.")
    if has_oss_lines and not has_oss_net:
        raise UnsupportedDocumentError(
            "Brak wymaganego pola sumarycznego P_13_5 dla procedury OSS (P_12_XII)."
        )
    if has_oss_net:
        summary.append(
            {
                "rate": "OSS (dział XII rozdz. 6a)",
                "net": _decimal(invoice, "P_13_5"),
                "vat": _decimal(invoice, "P_14_5") if has_oss_tax else None,
                "vat_pln": None,
                "kind": "oss",
            }
        )
    has_margin_sum = _present(invoice, "P_13_11")
    if has_margin_lines and not has_margin_sum:
        raise UnsupportedDocumentError(
            "Brak wymaganego pola sumarycznego P_13_11 dla procedury marży."
        )
    if has_margin_sum and margin_procedure is None:
        raise UnsupportedDocumentError(
            "Pole P_13_11 wymaga aktywnej procedury marży (Adnotacje/PMarzy/P_PMarzy=1)."
        )
    if has_margin_sum:
        summary.append(
            {
                "rate": "Procedura marży (P_13_11)",
                "net": _decimal(invoice, "P_13_11"),
                "vat": None,
                "vat_pln": None,
                "kind": "margin",
            }
        )
    terms, contractual_rate = _transaction_terms(invoice)
    if contractual_rate is not None:
        exchange_rates.append(
            {
                "scope": "contractual",
                "exchange_rate": contractual_rate["rate"],
                "currency": contractual_rate["currency"],
            }
        )
    data: dict[str, object] = {
        "invoice_type": invoice_type,
        "correction": correction,
        "partial_advances": partial_advances,
        "advance_invoices": advance_invoices,
        "order": order,
        "settlement": settlement,
        "number": _text(invoice, "P_2"),
        "issue_date": issue_date,
        "delivery_date": delivery_date,
        "seller": seller,
        "seller_address": seller_address,
        "buyer": buyer,
        "buyer_address": buyer_address,
        "gross": _decimal(invoice, "P_15"),
        "currency": currency,
        "payment_due_date": payment_due_date,
        "payment_form": payment_form,
        "bank_account": bank_account,
        "payment": payment,
        "seller_extra": seller_extra,
        "buyer_extra": buyer_extra,
        "terms": terms,
        "contractual_rate": contractual_rate,
        "exchange_rates": exchange_rates,
        "split_payment": split_payment,
        "reverse_charge": reverse_charge,
        "oss_procedure": has_oss_lines or has_oss_net,
        "margin_procedure": margin_procedure,
        "excise_refund": excise_refund,
        "footers": _footers(root),
    }
    return data, rows, summary, additional_descriptions


def _e(value: str) -> str:
    return escape(value, quote=True)


def _rendering_metadata(template: str) -> str:
    """Build the shared technical note for an HTML invoice preview."""
    try:
        version = package_version("render-doc")
    except PackageNotFoundError:
        from render_doc import __version__

        version = __version__
    return (
        '<footer class="render-doc-technical" aria-label="Informacja techniczna">'
        f"Podgląd wygenerowano przez: render-doc {_e(version)}<br>"
        f"Szablon: {_e(template)}<br>"
        "Struktura dokumentu: KSeF FA(3)<br>"
        "Informacja techniczna — nie stanowi części faktury."
        "</footer>"
    )


def _add_rendering_metadata(html: str, template: str) -> str:
    """Append shared technical metadata and its screen/print styling."""
    style = (
        "<style>.render-doc-technical { margin: 10px 0 0; padding: 5px 0 0; "
        "border-top: 1px solid #d4d8dc; color: #687078; font-size: 9px; "
        "line-height: 1.35; overflow-wrap: anywhere; } "
        "@media print { .render-doc-technical { font-size: 8pt; "
        "break-inside: avoid; page-break-inside: avoid; } }</style>"
    )
    if "</head>" not in html or "</body>" not in html:
        raise RuntimeError("Generated invoice HTML is missing a document boundary.")
    return html.replace("</head>", style + "</head>", 1).replace(
        "</body>", _rendering_metadata(template) + "</body>", 1
    )


def _format_pl_number(value: str) -> str:
    """Format a validated source decimal for Polish display without rounding."""
    number = Decimal(value)
    precision = max(0, -number.as_tuple().exponent)
    formatted = f"{number:,.{precision}f}"
    return formatted.replace(",", "\u00a0").replace(".", ",")


def _party_id_parts(
    value: str, extra: dict[str, object] | None
) -> tuple[str, str, str]:
    """Return (name, id_label, id_value) for classic/ksef templates."""
    identity = extra.get("identity") if isinstance(extra, dict) else None
    if isinstance(identity, dict):
        kind = identity.get("kind")
        name = str(identity.get("name") or "")
        if kind == "nip":
            return name, "NIP", str(identity.get("nip") or "")
        if kind == "vat_eu":
            eu_code = str(identity.get("country_code") or "")
            vat_eu = str(identity.get("vat_eu") or "")
            return name, "VAT UE", f"{eu_code} {vat_eu}".strip()
        if kind == "other_id":
            country_code = str(identity.get("country_code") or "")
            tax_id = str(identity.get("tax_id") or "")
            label = f"ID podatkowe ({country_code})" if country_code else "ID podatkowe"
            return name, label, tax_id
        if kind == "no_id":
            return name, "Brak identyfikatora podatkowego", ""
    name, separator, nip = value.rpartition(" (NIP: ")
    if not separator or not nip.endswith(")"):
        return value, "", ""
    return name, "NIP", nip[:-1]


def _party_html(
    label: str, value: str, address: list[str], extra: dict[str, object]
) -> str:
    """Render a party identity with name, tax identifier, optional EU prefix and address."""
    name, id_label, id_value = _party_id_parts(value, extra)
    name_html = f'<p class="party-name">{_e(name)}</p>' if name else ""
    if id_label and id_value:
        id_class = "nip" if id_label == "NIP" else "party-id"
        id_html = f'<p class="{id_class}">{_e(id_label)}: {_e(id_value)}</p>'
    elif id_label:
        id_html = f'<p class="party-id">{_e(id_label)}</p>'
    else:
        id_html = ""
    tax_prefix = str(extra.get("tax_prefix") or "") if isinstance(extra, dict) else ""
    prefix_html = (
        f'<p class="tax-prefix">Prefiks VAT UE: {_e(tax_prefix)}</p>'
        if tax_prefix
        else ""
    )
    address_html = "<br>".join(_e(line) for line in address)
    return (
        f"<td><h2>{label}</h2>{name_html}"
        f'{id_html}{prefix_html}<p class="address">{address_html}</p>'
        f'{party_extra_html(extra, "address")}</td>'
    )


def _classic_item_column_widths(
    *,
    has_unit_net: bool = True,
    has_unit_gross: bool = False,
    has_net: bool = True,
    has_gross: bool = False,
    has_discount: bool,
    has_line_vat: bool,
    has_line_date: bool,
    has_line_rate: bool,
    has_before_correction: bool = False,
    has_excise: bool = False,
) -> tuple[int, ...] | None:
    """Return percentage column widths for classic items table when extra columns are active."""
    both_prices = has_unit_net and has_unit_gross
    both_values = has_net and has_gross
    has_extra_gn = both_prices or both_values
    if not (
        has_discount
        or has_line_vat
        or has_line_date
        or has_line_rate
        or has_extra_gn
        or has_before_correction
        or has_excise
    ):
        return None
    if has_discount and not (
        has_line_date or has_line_rate or has_extra_gn or has_before_correction or has_excise
    ):
        return (5, 20, 12, 13, 12, 8, 15, 15) if has_line_vat else (6, 27, 13, 15, 14, 9, 16)
    if not (has_line_date or has_line_rate or has_extra_gn or has_before_correction or has_excise):
        return None
    widths: list[int] = [5]
    if has_before_correction:
        widths.append(12)
    name_idx = len(widths)
    widths.append(0)
    widths.append(10)
    if has_unit_net:
        widths.append(10 if has_extra_gn else 12)
    if has_unit_gross:
        widths.append(10 if has_extra_gn else 12)
    if has_discount:
        widths.append(9 if has_extra_gn else 10)
    widths.append(7 if has_extra_gn else 8)
    if has_net:
        widths.append(11 if has_extra_gn else 13)
    if has_gross:
        widths.append(11 if has_extra_gn else 13)
    if has_line_vat:
        widths.append(10 if has_extra_gn else 11)
    if has_excise:
        widths.append(10 if has_extra_gn else 11)
    if has_line_date:
        widths.append(10 if has_extra_gn else 11)
    if has_line_rate:
        widths.append(9 if has_extra_gn else 10)
    widths[name_idx] = max(12, 100 - sum(widths))
    return tuple(widths)


def _render_classic_html(
    data: dict[str, object],
    rows: list[dict[str, object]],
    summary: list[dict[str, str | None]],
    additional_descriptions: list[dict[str, str]],
    ksef_number: str | None,
) -> str:
    """Render parsed invoice data with the compact accounting layout."""
    currency = str(data["currency"])
    invoice_type = str(data.get("invoice_type") or "VAT")
    is_correction = invoice_type == "KOR"
    is_advance = invoice_type in ("ZAL", "ROZ")
    doc_label, _ = document_type_labels(invoice_type)
    has_before_correction = any(row.get("before_correction") for row in rows)
    has_unit_net = any(row.get("unit_net") for row in rows)
    has_unit_gross = any(row.get("unit_gross") for row in rows)
    has_net = any(row.get("net") for row in rows)
    has_gross = any(row.get("gross") for row in rows)
    has_line_vat = any(row.get("line_vat") for row in rows)
    has_excise = any(row.get("excise") for row in rows)
    has_discount = any(row["discount"] for row in rows)
    has_line_date = any(row.get("delivery_date") for row in rows)
    has_line_rate = any(row.get("exchange_rate") for row in rows)
    has_annex_15 = any(row.get("annex_15") for row in rows)
    has_split_payment = bool(data.get("split_payment"))
    has_reverse_charge = bool(data.get("reverse_charge"))
    has_oss = bool(data.get("oss_procedure"))
    has_excise_refund = bool(data.get("excise_refund"))
    margin_procedure = str(data["margin_procedure"]) if data.get("margin_procedure") else ""
    has_margin_summary = any(item.get("kind") == "margin" for item in summary)
    has_vat_pln = any(item.get("vat_pln") is not None for item in summary)
    unit_net_header = "<th>Cena netto</th>" if has_unit_net else ""
    unit_gross_header = "<th>Cena brutto</th>" if has_unit_gross else ""
    net_header = "<th>Wartość netto</th>" if has_net else ""
    gross_header = "<th>Wartość brutto</th>" if has_gross else ""
    discount_header = f"<th>{DISCOUNT_HEADER}</th>" if has_discount else ""
    vat_header = "<th>Kwota VAT</th>" if has_line_vat else ""
    excise_header = "<th>Kwota akcyzy</th>" if has_excise else ""
    line_date_header = "<th>Data dostawy</th>" if has_line_date else ""
    line_rate_header = '<th class="number">Kurs waluty</th>' if has_line_rate else ""
    has_extra_gn = (has_unit_net and has_unit_gross) or (has_net and has_gross)
    item_class = "items line-vat-items" if has_line_vat else "items"
    if has_discount:
        item_class += " discount-items"
    if has_line_date or has_line_rate or has_extra_gn or has_before_correction or has_excise:
        item_class += " fx-items"
    extra_css = ""
    widths = _classic_item_column_widths(
        has_unit_net=has_unit_net,
        has_unit_gross=has_unit_gross,
        has_net=has_net,
        has_gross=has_gross,
        has_discount=has_discount,
        has_line_vat=has_line_vat,
        has_line_date=has_line_date,
        has_line_rate=has_line_rate,
        has_before_correction=has_before_correction,
        has_excise=has_excise,
    )
    if widths is not None:
        selector = (
            ".items.fx-items"
            if (
                has_line_date
                or has_line_rate
                or has_extra_gn
                or has_before_correction
                or has_excise
            )
            else ".items.discount-items"
        )
        extra_css = "".join(
            f"\n{selector} th:nth-child({index}) {{ width: {width}%; }}"
            for index, width in enumerate(widths, 1)
        )
        if len(widths) >= 8:
            extra_css += f"\n{selector} {{ font-size: 10px; }}"
    if (
        has_split_payment
        or has_reverse_charge
        or has_oss
        or margin_procedure
        or has_excise_refund
    ):
        extra_css += (
            "\n.split-payment, .reverse-charge, .oss-procedure, .margin-procedure, .excise-refund "
            "{ margin: 5px 0; padding: 4px 7px; border-left: 3px solid #444; "
            "background: #f4f4f4; font-size: 12px; }"
        )
    if has_annex_15:
        extra_css += (
            "\n.annex-15 { display: inline-block; margin-top: 2px; padding: 0 4px; "
            "border: 1px solid #777; background: #f4f4f4; font-weight: bold; font-size: 10px; }"
        )
    if is_correction:
        extra_css += "\n" + CORRECTION_CSS
    if is_advance or data.get("settlement"):
        extra_css += "\n" + ADVANCE_CSS
    discount_note_text = DISCOUNT_NOTE_GROSS if has_gross else DISCOUNT_NOTE
    discount_note = (
        f'<p style="font-size:11px">{discount_note_text}</p>' if has_discount else ""
    )
    correction_note = (
        f'<p class="correction-lines-note" style="font-size:11px">{CORRECTION_LINES_NOTE}</p>'
        if has_before_correction
        else ""
    )
    state_header = f"<th>{CORRECTION_STATUS_HEADER}</th>" if has_before_correction else ""
    line_html = "\n".join(
        (
            '<tr class="before-correction">'
            if row.get("before_correction")
            else ('<tr class="after-correction">' if has_before_correction else "<tr>")
        )
        + f'<td class="number">{_e(str(row["number"]))}</td>'
        + (
            f'<td class="correction-state">{correction_state_badge(row)}</td>'
            if has_before_correction
            else ""
        )
        + f"<td>{_e(str(row['description']))}{identifiers_html(row)}{annex_15_html(row)}</td>"
        f'<td class="number">{_e(_format_pl_number(str(row["quantity"])))} {_e(str(row["unit"])) if row["unit"] else "—"}</td>'
        + (
            '<td class="number">'
            + (
                _e(_format_pl_number(str(row["unit_net"]))) + " " + _e(currency)
                if row.get("unit_net")
                else "—"
            )
            + "</td>"
            if has_unit_net
            else ""
        )
        + (
            '<td class="number">'
            + (
                _e(_format_pl_number(str(row["unit_gross"]))) + " " + _e(currency)
                if row.get("unit_gross")
                else "—"
            )
            + "</td>"
            if has_unit_gross
            else ""
        )
        + (
            '<td class="number">'
            + (_e(_format_pl_number(str(row["discount"]))) + " " + _e(currency)
               if row["discount"] else "—")
            + "</td>"
            if has_discount else ""
        )
        + f'<td class="number">{_e(str(row["tax_rate"]))}</td>'
        + (
            '<td class="number">'
            + (
                _e(_format_pl_number(str(row["net"]))) + " " + _e(currency)
                if row.get("net")
                else "—"
            )
            + "</td>"
            if has_net
            else ""
        )
        + (
            '<td class="number">'
            + (
                _e(_format_pl_number(str(row["gross"]))) + " " + _e(currency)
                if row.get("gross")
                else "—"
            )
            + "</td>"
            if has_gross
            else ""
        )
        + (
            '<td class="number line-vat">'
            + (_e(_format_pl_number(str(row["line_vat"]))) + " " + _e(currency)
               if row.get("line_vat") else "—")
            + "</td>"
            if has_line_vat else ""
        )
        + (
            '<td class="number line-excise">'
            + (_e(_format_pl_number(str(row["excise"]))) + " " + _e(currency)
               if row.get("excise") else "—")
            + "</td>"
            if has_excise else ""
        )
        + (
            '<td class="line-date">'
            + (_e(str(row["delivery_date"])) if row.get("delivery_date") else "—")
            + "</td>"
            if has_line_date else ""
        )
        + (
            '<td class="number line-rate">'
            + (_e(_format_pl_number(str(row["exchange_rate"]))) if row.get("exchange_rate") else "—")
            + "</td>"
            if has_line_rate else ""
        )
        + "</tr>"
        for row in rows
    )
    vat_pln_header = '<th class="number">VAT (PLN)</th>' if has_vat_pln else ""
    vat_net_col = f"Netto ({_e(currency)})" if currency != "PLN" else "Netto"
    vat_tax_col = f"VAT ({_e(currency)})" if currency != "PLN" else "VAT"
    summary_html = "\n".join(
        "<tr>"
        f'<td>{_e(item["rate"] or "")}</td><td class="number">{_e(_format_pl_number(item["net"] or "0"))} {_e(currency)}</td>'
        f'<td class="number">{_e(_format_pl_number(item["vat"])) + " " + _e(currency) if item["vat"] is not None else "—"}</td>'
        + (
            '<td class="number vat-pln">'
            + (_e(_format_pl_number(item["vat_pln"])) + " PLN" if item.get("vat_pln") is not None else "—")
            + "</td>"
            if has_vat_pln else ""
        )
        + "</tr>"
        for item in summary
    )
    parties = "\n".join(
        _party_html(label, data[key], data[f"{key}_address"], data[f"{key}_extra"])
        for label, key in (("Sprzedawca", "seller"), ("Nabywca", "buyer"))
    )
    payment_obj = data.get("payment")
    complex_payment = not is_simple_payment(payment_obj)
    if complex_payment:
        extra_css += "\n" + COMPLEX_PAYMENT_CSS
    if not complex_payment:
        payment_fields = []
        for label, key in (
            ("Termin płatności", "payment_due_date"),
            ("Forma płatności", "payment_form"),
            ("Rachunek bankowy", "bank_account"),
        ):
            if data.get(key):
                payment_fields.append(f"<tr><th>{label}</th><td>{_e(data[key])}</td></tr>")
        payment_html = (
            '<section><h2>Płatność</h2><table class="details">'
            + "".join(payment_fields)
            + "</table></section>"
            if payment_fields
            else ""
        )
    else:
        payment_html = (
            "<section><h2>Płatność</h2>"
            + complex_payment_html(
                payment_obj,
                currency=currency,
                format_amount=_format_pl_number,
                format_date=lambda d: str(d),
                heading_tag="h3",
                table_class="details",
                label_tag="th",
            )
            + "</section>"
        )
    currency_row = (
        f"<tr><th>Waluta</th><td>{_e(currency)}</td></tr>"
        if currency != "PLN"
        else ""
    )
    delivery = (
        f"<tr><th>Data dostawy lub wykonania usługi</th><td>{_e(data['delivery_date'])}</td></tr>"
        if data["delivery_date"]
        else ""
    )
    ksef = (
        f'<p class="ksef"><strong>Numer KSeF:</strong> {_e(ksef_number)}</p>'
        if ksef_number is not None
        else ""
    )
    split_payment_html = (
        f'<p class="split-payment"><strong>{SPLIT_PAYMENT_LABEL}</strong></p>'
        if has_split_payment
        else ""
    ) + (
        f'<p class="reverse-charge"><strong>{REVERSE_CHARGE_LABEL}</strong></p>'
        if has_reverse_charge
        else ""
    ) + (
        f'<p class="oss-procedure"><strong>{OSS_PROCEDURE_LABEL}</strong></p>'
        if has_oss
        else ""
    ) + (
        f'<p class="margin-procedure"><strong>{_e(margin_procedure)}</strong></p>'
        if margin_procedure
        else ""
    ) + (
        f'<p class="excise-refund"><strong>{EXCISE_REFUND_LABEL}</strong></p>'
        if has_excise_refund
        else ""
    )
    descriptions = "".join(
        f"<tr><th>{_e(item['key'])}</th><td>{_e(item['value'])}</td></tr>"
        for item in additional_descriptions
    )
    extra = (
        f'<section><h2>Dodatkowe informacje</h2><table class="details">{descriptions}</table></section>'
        if descriptions
        else ""
    )
    all_terms = terms_with_contractual_rate(
        data["terms"],
        data.get("contractual_rate"),
        format_rate=_format_pl_number,
    )
    if all_terms:
        extra += (
            f'<section><h2>{TERMS_TITLE}</h2><table class="details">'
            f"{terms_rows_html(all_terms, 'th')}</table></section>"
        )
    if data["footers"]:
        extra += (
            f"<section><h2>{FOOTER_TITLE}</h2>{footers_html(data['footers'])}</section>"
        )
    correction_html = (
        f'<section class="correction-section"><h2>{CORRECTION_TITLE}</h2>'
        + correction_section_html(
            data["correction"],
            format_date=lambda d: str(d),
            table_class="details",
            label_tag="th",
        )
        + "</section>"
        if is_correction and data.get("correction")
        else ""
    )
    advance_html = (
        advance_section_html(
            invoice_type=invoice_type,
            partial_advances=data.get("partial_advances") or [],
            advance_invoices=data.get("advance_invoices") or [],
            order=data.get("order"),
            currency=currency,
            format_amount=_format_pl_number,
            format_date=lambda d: str(d),
            heading_tag="h2",
            sub_heading_tag="h3",
            table_class="details",
            label_tag="th",
        )
        if is_advance
        else ""
    )
    settlement_html = (
        settlement_section_html(
            data.get("settlement"),
            currency=currency,
            format_amount=_format_pl_number,
            heading_tag="h2",
            sub_heading_tag="h3",
            table_class="details",
            label_tag="th",
        )
        if data.get("settlement")
        else ""
    )
    settlement_note = (
        f'<p class="settlement-lines-note" style="font-size:11px">{SETTLEMENT_LINES_NOTE}</p>'
        if invoice_type == "ROZ"
        else ""
    )
    items_title = (
        "Pozycje faktury rozliczeniowej"
        if invoice_type == "ROZ"
        else ("Pozycje faktury zaliczkowej" if invoice_type == "ZAL" else "Pozycje faktury")
    )
    items_section = (
        f'<section><h2>{items_title}</h2><table class="{item_class}"><thead><tr><th>Nr</th>{state_header}<th>Opis</th><th>Ilość / jedn.</th>{unit_net_header}{unit_gross_header}{discount_header}<th>VAT</th>{net_header}{gross_header}{vat_header}{excise_header}{line_date_header}{line_rate_header}</tr></thead><tbody>{line_html}</tbody></table>{discount_note}{correction_note}{settlement_note}</section>'
        if rows
        else ""
    )
    margin_summary_note = (
        f'<p class="margin-note" style="font-size:11px">{MARGIN_SUMMARY_NOTE}</p>'
        if has_margin_summary
        else ""
    )
    excise_summary_note = (
        f'<p class="excise-note" style="font-size:11px">{EXCISE_NOTE}</p>'
        if has_excise
        else ""
    )
    return f"""<!doctype html>
<html lang="pl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{doc_label} {_e(data["number"])}</title><style>
* {{ box-sizing: border-box; }} body {{ margin: 10px auto; padding: 0 10px; max-width: 650px; color: #202020; background: #fff; font: 14px Arial, Helvetica, sans-serif; line-height: 1.3; }}
h1 {{ margin: 0; font-size: 20px; }} h2 {{ margin: 0 0 5px; font-size: 14px; }} p {{ margin: 3px 0; overflow-wrap: anywhere; }} section {{ margin: 8px 0; padding: 5px 0; }}
.meta, .parties, .items, .vat, .details {{ width: 100%; border-collapse: collapse; table-layout: fixed; }} .meta th, .meta td, .parties td, .items th, .items td, .vat th, .vat td, .details th, .details td {{ border-bottom: 1px solid #c7c7c7; padding: 4px 5px; vertical-align: top; overflow-wrap: anywhere; }}
.meta th, .details th {{ width: 43%; text-align: left; font-weight: normal; }} .parties {{ margin: 7px 0; }} .parties td {{ width: 50%; border-bottom: 1px solid #aaa; }} .nip, .address {{ color: #444; font-size: 12px; }} .items {{ font-size: 11px; }} .items th {{ text-align: left; border-top: 1px solid #777; background: #f4f4f4; }} .items th:nth-child(1) {{ width: 7%; }} .items th:nth-child(2) {{ width: 31%; }} .items th:nth-child(3) {{ width: 14%; }} .items th:nth-child(4) {{ width: 17%; }} .items th:nth-child(5) {{ width: 11%; }} .items th:nth-child(6) {{ width: 20%; }}
.items.line-vat-items th:nth-child(2) {{ width: 23%; }} .items.line-vat-items th:nth-child(4) {{ width: 15%; }} .items.line-vat-items th:nth-child(6) {{ width: 15%; }} .items.line-vat-items th:nth-child(7) {{ width: 15%; }}
.number {{ text-align: right; font-variant-numeric: tabular-nums; }} .vat th {{ border-top: 1px solid #777; text-align: left; background: #f4f4f4; }} .due {{ margin: 7px 0; padding: 7px 0; border-top: 2px solid #444; border-bottom: 2px solid #444; text-align: right; font-size: 17px; overflow-wrap: anywhere; }} .ksef {{ margin: 5px 0; font-size: 12px; overflow-wrap: anywhere; word-break: break-word; }}
@page {{ size: A4; margin: 12mm; }} @media print {{ body {{ max-width: none; margin: 0; padding: 0; font-size: 10pt; }} section {{ break-inside: avoid; }} }}{extra_css}
</style></head><body><h1>{doc_label} {_e(data["number"])}</h1>
<table class="meta"><tr><th>Data wystawienia</th><td>{_e(data["issue_date"])}</td></tr>{currency_row}{delivery}</table>{ksef}{split_payment_html}{correction_html}{advance_html}
<table class="parties"><tr>{parties}</tr></table>{payment_html}
{items_section}
<section><h2>Podsumowanie VAT</h2><table class="vat"><thead><tr><th>Stawka</th><th class="number">{vat_net_col}</th><th class="number">{vat_tax_col}</th>{vat_pln_header}</tr></thead><tbody>{summary_html}</tbody></table>{margin_summary_note}{excise_summary_note}</section>
<p class="due"><strong>Do zapłaty: {_e(_format_pl_number(data["gross"]))} {_e(currency)}</strong></p>{settlement_html}{extra}</body></html>
"""


def render_fa3_html(
    xml_bytes: bytes,
    *,
    ksef_number: str | None = None,
    template: str = "default",
    verification: KsefVerification | None = None,
) -> str:
    """Render a supported FA(3) XML invoice profile as HTML.

    Verification is explicit and caller-attested; no KSeF network request occurs.
    """
    if ksef_number is not None and not isinstance(ksef_number, str):
        raise TypeError("ksef_number must be str or None")
    if template not in ("default", "classic", "ksef"):
        raise ValueError("template must be 'default', 'classic' or 'ksef'")
    if verification is not None:
        if not isinstance(verification, KsefVerification):
            raise TypeError("verification must be KsefVerification or None")
        if template != "ksef":
            raise ValueError("KSeF verification requires template='ksef'")
        if ksef_number is not None and ksef_number != verification.ksef_number:
            raise ValueError("KSeF number mismatch between arguments and verification")

    data, rows, summary, additional_descriptions = _parse_invoice(xml_bytes)
    if template == "ksef":
        effective_number = (
            verification.ksef_number if verification is not None else ksef_number
        )
        panel = (
            _verification_panel(xml_bytes, data, verification)
            if verification is not None
            else ""
        )
        return _add_rendering_metadata(
            render_ksef_template(
                data,
                rows,
                summary,
                additional_descriptions,
                effective_number,
                verification_panel=panel,
            ),
            template,
        )
    if template == "classic":
        return _add_rendering_metadata(
            _render_classic_html(
                data, rows, summary, additional_descriptions, ksef_number
            ),
            template,
        )
    currency = str(data["currency"])
    invoice_type = str(data.get("invoice_type") or "VAT")
    is_correction = invoice_type == "KOR"
    is_advance = invoice_type in ("ZAL", "ROZ")
    doc_label, _ = document_type_labels(invoice_type)
    has_before_correction = any(row.get("before_correction") for row in rows)
    has_unit_net = any(row.get("unit_net") for row in rows)
    has_unit_gross = any(row.get("unit_gross") for row in rows)
    has_net = any(row.get("net") for row in rows)
    has_gross = any(row.get("gross") for row in rows)
    has_line_vat = any(row.get("line_vat") for row in rows)
    has_excise = any(row.get("excise") for row in rows)
    has_discount = any(row["discount"] for row in rows)
    has_line_date = any(row.get("delivery_date") for row in rows)
    has_line_rate = any(row.get("exchange_rate") for row in rows)
    has_annex_15 = any(row.get("annex_15") for row in rows)
    has_split_payment = bool(data.get("split_payment"))
    has_reverse_charge = bool(data.get("reverse_charge"))
    has_oss = bool(data.get("oss_procedure"))
    has_excise_refund = bool(data.get("excise_refund"))
    margin_procedure = str(data["margin_procedure"]) if data.get("margin_procedure") else ""
    has_margin_summary = any(item.get("kind") == "margin" for item in summary)
    unit_net_header = "<th>Cena netto</th>" if has_unit_net else ""
    unit_gross_header = "<th>Cena brutto</th>" if has_unit_gross else ""
    net_header = "<th>Wartość netto</th>" if has_net else ""
    gross_header = "<th>Wartość brutto</th>" if has_gross else ""
    discount_header = f"<th>{DISCOUNT_HEADER}</th>" if has_discount else ""
    discount_note_text = DISCOUNT_NOTE_GROSS if has_gross else DISCOUNT_NOTE
    discount_note = f"<p>{discount_note_text}</p>" if has_discount else ""
    correction_note = (
        f'<p class="correction-lines-note">{CORRECTION_LINES_NOTE}</p>'
        if has_before_correction
        else ""
    )
    state_header = f"<th>{CORRECTION_STATUS_HEADER}</th>" if has_before_correction else ""
    vat_header = "<th>Kwota VAT</th>" if has_line_vat else ""
    excise_header = "<th>Kwota akcyzy</th>" if has_excise else ""
    line_date_header = "<th>Data dostawy</th>" if has_line_date else ""
    line_rate_header = "<th>Kurs waluty</th>" if has_line_rate else ""
    line_html = "\n".join(
        (
            '<tr class="before-correction">'
            if row.get("before_correction")
            else ('<tr class="after-correction">' if has_before_correction else "<tr>")
        )
        + f"<td>{_e(str(row['number']))}</td>"
        + (
            f'<td class="correction-state">{correction_state_badge(row)}</td>'
            if has_before_correction
            else ""
        )
        + f"<td>{_e(str(row['description']))}{identifiers_html(row)}{annex_15_html(row)}</td>"
        f"<td>{_e(str(row['quantity']))} {_e(str(row['unit'])) if row['unit'] else '—'}</td>"
        + (
            "<td>"
            + (
                _e(str(row["unit_net"])) + " " + _e(currency)
                if row.get("unit_net")
                else "—"
            )
            + "</td>"
            if has_unit_net
            else ""
        )
        + (
            "<td>"
            + (
                _e(str(row["unit_gross"])) + " " + _e(currency)
                if row.get("unit_gross")
                else "—"
            )
            + "</td>"
            if has_unit_gross
            else ""
        )
        + (
            "<td>"
            + (_e(str(row["discount"])) + " " + _e(currency)
               if row["discount"] else "—")
            + "</td>"
            if has_discount else ""
        )
        + f"<td>{_e(str(row['tax_rate']))}</td>"
        + (
            "<td>"
            + (
                _e(str(row["net"])) + " " + _e(currency)
                if row.get("net")
                else "—"
            )
            + "</td>"
            if has_net
            else ""
        )
        + (
            "<td>"
            + (
                _e(str(row["gross"])) + " " + _e(currency)
                if row.get("gross")
                else "—"
            )
            + "</td>"
            if has_gross
            else ""
        )
        + (
            '<td class="line-vat">'
            + (_e(str(row["line_vat"])) + " " + _e(currency)
               if row.get("line_vat") else "—")
            + "</td>"
            if has_line_vat else ""
        )
        + (
            '<td class="line-excise">'
            + (_e(str(row["excise"])) + " " + _e(currency)
               if row.get("excise") else "—")
            + "</td>"
            if has_excise else ""
        )
        + (
            '<td class="line-date">'
            + (_e(str(row["delivery_date"])) if row.get("delivery_date") else "—")
            + "</td>"
            if has_line_date else ""
        )
        + (
            '<td class="line-rate">'
            + (_e(str(row["exchange_rate"])) if row.get("exchange_rate") else "—")
            + "</td>"
            if has_line_rate else ""
        )
        + "</tr>"
        for row in rows
    )
    summary_html = "\n".join(
        "<div>"
        f"<span>{'Wartość sprzedaży (procedura marży)' if item.get('kind') == 'margin' else 'Netto ' + _e(item['rate'] or '')}</span>"
        f"<strong>{_e(item['net'] or '')} {_e(currency)}</strong>"
        "</div>"
        + (
            "<div>"
            f"<span>VAT {_e(item['rate'] or '')}</span>"
            f"<strong>{_e(item['vat'])} {_e(currency)}</strong>"
            "</div>"
            if item["vat"] is not None
            else ""
        )
        + (
            '<div class="summary-vat-pln">'
            f"<span>VAT {_e(item['rate'] or '')} (PLN)</span>"
            f"<strong>{_e(item['vat_pln'])} PLN</strong>"
            "</div>"
            if item.get("vat_pln") is not None
            else ""
        )
        for item in summary
    )
    seller_address = "<br>".join(_e(value) for value in data["seller_address"])
    buyer_address = "<br>".join(_e(value) for value in data["buyer_address"])
    descriptions_html = "\n".join(
        f"<dt>{_e(item['key'])}</dt><dd>{_e(item['value'])}</dd>"
        for item in additional_descriptions
    )
    currency_html = (
        f"<br><strong>Waluta:</strong> {_e(currency)}"
        if currency != "PLN"
        else ""
    )
    delivery_date_html = (
        f"<br><strong>Data dostawy lub wykonania usługi:</strong> "
        f"{_e(data['delivery_date'])}"
        if data["delivery_date"]
        else ""
    )
    split_payment_html = (
        f'<p class="split-payment"><strong>{SPLIT_PAYMENT_LABEL}</strong></p>'
        if has_split_payment
        else ""
    ) + (
        f'<p class="reverse-charge"><strong>{REVERSE_CHARGE_LABEL}</strong></p>'
        if has_reverse_charge
        else ""
    ) + (
        f'<p class="oss-procedure"><strong>{OSS_PROCEDURE_LABEL}</strong></p>'
        if has_oss
        else ""
    ) + (
        f'<p class="margin-procedure"><strong>{_e(margin_procedure)}</strong></p>'
        if margin_procedure
        else ""
    ) + (
        f'<p class="excise-refund"><strong>{EXCISE_REFUND_LABEL}</strong></p>'
        if has_excise_refund
        else ""
    )
    default_extra_css = ""
    if (
        has_split_payment
        or has_reverse_charge
        or has_oss
        or margin_procedure
        or has_excise_refund
    ):
        default_extra_css += (
            "\n.split-payment, .reverse-charge, .oss-procedure, .margin-procedure, .excise-refund "
            "{ display: inline-block; margin: .5rem .5rem 0 0; "
            "padding: .25rem .6rem; border: 1px solid #17324d; "
            "border-radius: .25rem; background: #eef2f5; color: #17324d; }"
        )
    if has_annex_15:
        default_extra_css += (
            "\n.annex-15 { display: inline-block; margin-top: 2px; padding: 1px 5px; "
            "border: 1px solid #17324d; border-radius: 3px; background: #eef2f5; "
            "color: #17324d; font-weight: 600; }"
        )
    if is_correction:
        default_extra_css += "\n" + CORRECTION_CSS
    if is_advance or data.get("settlement"):
        default_extra_css += "\n" + ADVANCE_CSS
    correction_html = (
        f'\n<section class="correction-section"><h2>{CORRECTION_TITLE}</h2>'
        + correction_section_html(
            data["correction"],
            format_date=lambda d: str(d),
            table_class="details",
            label_tag="th",
        )
        + "</section>"
        if is_correction and data.get("correction")
        else ""
    )
    advance_html = (
        "\n"
        + advance_section_html(
            invoice_type=invoice_type,
            partial_advances=data.get("partial_advances") or [],
            advance_invoices=data.get("advance_invoices") or [],
            order=data.get("order"),
            currency=currency,
            format_amount=lambda v: str(v),
            format_date=lambda d: str(d),
            heading_tag="h2",
            sub_heading_tag="h3",
            table_class="details",
            label_tag="th",
        )
        if is_advance
        else ""
    )
    settlement_html = (
        "\n"
        + settlement_section_html(
            data.get("settlement"),
            currency=currency,
            format_amount=lambda v: str(v),
            heading_tag="h2",
            sub_heading_tag="h3",
            table_class="details",
            label_tag="th",
        )
        if data.get("settlement")
        else ""
    )
    settlement_note = (
        f'<p class="settlement-lines-note">{SETTLEMENT_LINES_NOTE}</p>'
        if invoice_type == "ROZ"
        else ""
    )
    items_title = (
        "Pozycje faktury rozliczeniowej"
        if invoice_type == "ROZ"
        else ("Pozycje faktury zaliczkowej" if invoice_type == "ZAL" else "Pozycje faktury")
    )
    items_section = (
        f'<section><h2>{items_title}</h2><table><thead><tr><th>Nr wiersza</th>{state_header}<th>Opis</th><th>Ilość i jednostka</th>{unit_net_header}{unit_gross_header}{discount_header}<th>VAT</th>{net_header}{gross_header}{vat_header}{excise_header}{line_date_header}{line_rate_header}</tr></thead><tbody>{line_html}</tbody></table>{discount_note}{correction_note}{settlement_note}</section>'
        if rows
        else ""
    )
    ksef_number_html = (
        "\n<section><h2>Identyfikacja KSeF</h2><p><strong>Numer KSeF:</strong> "
        f"{_e(ksef_number)}</p></section>"
        if ksef_number is not None
        else ""
    )
    payment_obj = data.get("payment")
    complex_payment = not is_simple_payment(payment_obj)
    if not complex_payment:
        payment_fields = [
            f"<strong>{label}:</strong> {_e(data[key])}"
            for label, key in (
                ("Termin płatności", "payment_due_date"),
                ("Forma płatności", "payment_form"),
                ("Rachunek bankowy", "bank_account"),
            )
            if data.get(key)
        ]
        payment_html = (
            "\n<section><h2>Płatność</h2><p>"
            + "<br>".join(payment_fields)
            + "</p></section>"
            if payment_fields
            else ""
        )
    else:
        payment_html = (
            "\n<section><h2>Płatność</h2>"
            + complex_payment_html(
                payment_obj,
                currency=currency,
                format_amount=lambda v: str(v),
                format_date=lambda d: str(d),
                heading_tag="h3",
                table_class="details",
                label_tag="th",
            )
            + "</section>"
        )
    if complex_payment:
        default_extra_css += "\n" + COMPLEX_PAYMENT_CSS
    seller_prefix = (
        f"<br>Prefiks VAT UE: {_e(data['seller_extra']['tax_prefix'])}"
        if data["seller_extra"].get("tax_prefix")
        else ""
    )
    seller_extra = party_extra_html(data["seller_extra"])
    buyer_extra = party_extra_html(data["buyer_extra"])
    closing_html = ""
    all_terms = terms_with_contractual_rate(
        data["terms"],
        data.get("contractual_rate"),
    )
    if all_terms:
        closing_html += (
            f"<section><h2>{TERMS_TITLE}</h2><table>"
            f"{terms_rows_html(all_terms, 'th')}</table></section>"
        )
    if data["footers"]:
        closing_html += (
            f"<section><h2>{FOOTER_TITLE}</h2>{footers_html(data['footers'])}</section>"
        )
    html = f"""<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{doc_label} {_e(data["number"])}</title>
<style>
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #20252b; margin: 2rem auto; max-width: 960px; padding: 0 1rem; }}
h1, h2 {{ color: #17324d; }}
.parties {{ display: grid; grid-template-columns: 1fr 1fr; gap: 1.5rem; margin: 2rem 0; }}
section {{ border: 1px solid #ccd4dc; border-radius: .35rem; padding: 1rem; }}
table {{ border-collapse: collapse; width: 100%; }}
th, td {{ border-bottom: 1px solid #ccd4dc; padding: .65rem; text-align: left; }}
th {{ background: #eef2f5; }}
.summary {{ margin: 1.5rem 0 0 auto; max-width: 24rem; }}
.summary div {{ display: flex; justify-content: space-between; padding: .35rem 0; }}
@media print {{ body {{ margin: 0; max-width: none; }} }}
@media (max-width: 600px) {{ .parties {{ grid-template-columns: 1fr; }} table {{ font-size: .85rem; }} th, td {{ padding: .4rem; }} }}{default_extra_css}
</style>
</head>
<body>
<header><h1>{doc_label}</h1><p><strong>Numer:</strong> {_e(data["number"])}<br><strong>Data wystawienia:</strong> {_e(data["issue_date"])}{currency_html}{delivery_date_html}</p>{split_payment_html}</header>{ksef_number_html}{correction_html}{advance_html}{payment_html}
<div class="parties">
<section><h2>Sprzedawca</h2><p>{_e(data["seller"])}{seller_prefix}<br>{seller_address}</p>{seller_extra}</section>
<section><h2>Nabywca</h2><p>{_e(data["buyer"])}<br>{buyer_address}</p>{buyer_extra}</section>
</div>
{items_section}
{"<section><h2>Dodatkowe informacje</h2><dl>" + descriptions_html + "</dl></section>" if descriptions_html else ""}
<section class="summary" aria-label="Podsumowanie faktury"><h2>Podsumowanie</h2>{summary_html}<div><span>Kwota należności ogółem</span><strong>{_e(data["gross"])} {_e(currency)}</strong></div>{f'<p class="margin-note"><small>{MARGIN_SUMMARY_NOTE}</small></p>' if has_margin_summary else ""}{f'<p class="excise-note"><small>{EXCISE_NOTE}</small></p>' if has_excise else ""}</section>{settlement_html}{closing_html}
</body>
</html>
"""
    return _add_rendering_metadata(html, template)
