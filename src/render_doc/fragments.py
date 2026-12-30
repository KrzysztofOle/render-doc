"""Build escaped HTML fragments shared by the invoice templates.

Features (EN):
- Presents optional FA(3) line identifiers, contacts, references and footers.
- Returns an empty string for absent data, so other documents stay unchanged.

Funkcje (PL):
- Prezentuje opcjonalne identyfikatory pozycji, kontakty, odwołania i stopki FA(3).
- Dla braku danych zwraca pusty tekst, więc pozostałe dokumenty się nie zmieniają.

File: src/render_doc/fragments.py
"""

from __future__ import annotations

from html import escape

DISCOUNT_HEADER = "Rabat / obniżka"
DISCOUNT_NOTE = (
    "Rabat lub obniżka (P_10) pochodzi ze źródła i nie jest ponownie "
    "odejmowana od wartości netto."
)
TERMS_TITLE = "Dokumenty i warunki transakcji"
FOOTER_TITLE = "Stopka faktury"
SPLIT_PAYMENT_LABEL = "Mechanizm podzielonej płatności"
ANNEX_15_LABEL = "Załącznik nr 15"


def _e(value: object) -> str:
    return escape(str(value), quote=True)


def identifiers_html(row: dict) -> str:
    """List the source line identifiers, each under its own name."""
    return "".join(
        f"<br><small>{_e(label)}: {_e(value)}</small>"
        for label, value in row.get("identifiers", ())
    )


def annex_15_html(row: dict) -> str:
    """Render the per-line Annex 15 marker when FaWiersz/P_12_Zal_15=1 is present."""
    if not row.get("annex_15"):
        return ""
    return f'<br><small class="annex-15">{ANNEX_15_LABEL}</small>'


def party_extra_html(party: dict, css_class: str = "") -> str:
    """Show the correspondence address and contact entries of one party."""
    attribute = f' class="{css_class}"' if css_class else ""
    blocks = []
    if party["correspondence"]:
        lines = "<br>".join(_e(line) for line in party["correspondence"])
        blocks.append(f"Adres korespondencyjny:<br>{lines}")
    blocks.extend(
        "<br>".join(f"{_e(label)}: {_e(value)}" for label, value in contact)
        for contact in party["contacts"]
    )
    return "".join(f"<p{attribute}>{block}</p>" for block in blocks)


def terms_rows_html(terms: list, label_tag: str = "td") -> str:
    """Render reference rows, keeping the source order of repeated values."""
    return "".join(
        f"<tr><{label_tag}>{_e(label)}</{label_tag}>"
        f"<td>{'<br>'.join(_e(value) for value in values)}</td></tr>"
        for label, values in terms
    )


def terms_with_contractual_rate(
    terms: list[tuple[str, list[str]]],
    contractual_rate: dict[str, str] | None,
    *,
    format_rate=None,
) -> list[tuple[str, list[str]]]:
    """Return terms rows with optional WarunkiTransakcji contractual rate appended."""
    if not contractual_rate:
        return terms
    rate_text = (
        format_rate(contractual_rate["rate"])
        if format_rate is not None
        else contractual_rate["rate"]
    )
    return [
        *terms,
        ("Kurs umowny", [f"{rate_text} ({contractual_rate['currency']})"]),
    ]


def footers_html(footers: list) -> str:
    """Render each footer text as its own paragraph."""
    return "".join(
        f'<p style="white-space:pre-wrap;overflow-wrap:anywhere">{_e(text)}</p>'
        for text in footers
    )
