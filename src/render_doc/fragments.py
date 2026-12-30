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
DISCOUNT_NOTE_GROSS = (
    "Rabat lub obniżka (P_10) pochodzi ze źródła i nie jest ponownie "
    "odejmowana od wartości pozycji."
)
TERMS_TITLE = "Dokumenty i warunki transakcji"
FOOTER_TITLE = "Stopka faktury"
CORRECTION_TITLE = "Dane faktury korygowanej"
CORRECTION_STATUS_HEADER = "Stan"
BEFORE_CORRECTION_LABEL = "Przed korektą"
AFTER_CORRECTION_LABEL = "Po korekcie"
CORRECTION_LINES_NOTE = (
    "Wiersze oznaczone jako „Przed korektą” (StanPrzed=1) przedstawiają stan "
    "pierwotny sprzed korekty i nie stanowią wartości aktualnych. "
    "Kwoty w podsumowaniu pochodzą bezpośrednio z XML faktury korygującej."
)
SPLIT_PAYMENT_LABEL = "Mechanizm podzielonej płatności"
REVERSE_CHARGE_LABEL = "Odwrotne obciążenie"
OSS_PROCEDURE_LABEL = "Procedura OSS (dział XII rozdz. 6a ustawy o VAT)"
MARGIN_PROCEDURE_LABELS: dict[str, str] = {
    "P_PMarzy_2": "Procedura marży dla biur podróży",
    "P_PMarzy_3_1": "Procedura marży - towary używane",
    "P_PMarzy_3_2": "Procedura marży - dzieła sztuki",
    "P_PMarzy_3_3": "Procedura marży - przedmioty kolekcjonerskie i antyki",
}
MARGIN_SUMMARY_NOTE = (
    "Kwota w pozycji Procedura marży (P_13_11) oznacza sumę wartości sprzedaży "
    "w procedurze marży (art. 119 i art. 120 ustawy o VAT), a nie standardową "
    "podstawę opodatkowania netto; kwota VAT nie jest wyodrębniana."
)
EXCISE_REFUND_LABEL = "Zwrot podatku akcyzowego"
EXCISE_NOTE = (
    "Kwota akcyzy (KwotaAkcyzy) jest zawarta w cenie towaru i pochodzi "
    "bezpośrednio z XML — nie jest ponownie doliczana do podstawy "
    "opodatkowania VAT, kwoty VAT ani kwoty należności ogółem (P_15)."
)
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


def is_simple_payment(payment: dict | None) -> bool:
    """Return True when payment fits the legacy compact 1-term/1-form/1-account view."""
    if not payment:
        return True
    if payment.get("paid") or payment.get("partial_payments") or payment.get("other_form"):
        return False
    due_terms = payment.get("due_terms") or []
    if len(due_terms) > 1 or any(term.get("description") is not None for term in due_terms):
        return False
    bank_accounts = payment.get("bank_accounts") or []
    if len(bank_accounts) > 1 or any(
        acc.get("swift")
        or acc.get("own_bank_account")
        or acc.get("bank_name")
        or acc.get("description")
        for acc in bank_accounts
    ):
        return False
    return not (payment.get("factor_accounts") or [])


def _account_cards_html(accounts: list[dict], card_class: str) -> str:
    cards = []
    for acc in accounts:
        parts = [
            f'<p class="account-number"><strong>Nr rachunku:</strong> <span>{_e(acc["number"])}</span></p>'
        ]
        if acc.get("swift"):
            parts.append(
                f'<p class="account-swift"><strong>SWIFT:</strong> <span>{_e(acc["swift"])}</span></p>'
            )
        if acc.get("bank_name"):
            parts.append(
                f'<p class="account-bank"><strong>Nazwa banku:</strong> <span>{_e(acc["bank_name"])}</span></p>'
            )
        if acc.get("own_bank_account_label"):
            parts.append(
                f'<p class="account-own"><strong>Rachunek własny banku:</strong> <span>{_e(acc["own_bank_account_label"])}</span></p>'
            )
        if acc.get("description"):
            parts.append(
                f'<p class="account-desc"><strong>Opis rachunku:</strong> <span>{_e(acc["description"])}</span></p>'
            )
        cards.append(f'<div class="{card_class}">' + "".join(parts) + "</div>")
    return "".join(cards)


def complex_payment_html(
    payment: dict,
    *,
    currency: str,
    format_amount,
    format_date,
    heading_tag: str = "h3",
    table_class: str = "payments",
    label_tag: str = "td",
) -> str:
    """Render structured multi-term, multi-account and partial payment details."""
    blocks: list[str] = []

    meta_rows: list[str] = []
    if payment.get("paid"):
        meta_rows.append(
            f'<tr class="payment-status"><{label_tag}>Status zapłaty</{label_tag}>'
            "<td>Zapłacono</td></tr>"
        )
        meta_rows.append(
            f'<tr class="payment-paid-date"><{label_tag}>Data zapłaty</{label_tag}>'
            f"<td>{_e(format_date(payment['paid_date']))}</td></tr>"
        )
    elif payment.get("partial_marker_label"):
        meta_rows.append(
            f'<tr class="payment-status"><{label_tag}>Status zapłaty</{label_tag}>'
            f"<td>{_e(payment['partial_marker_label'])}</td></tr>"
        )

    if payment.get("form"):
        meta_rows.append(
            f'<tr class="payment-method"><{label_tag}>Forma płatności</{label_tag}>'
            f"<td>{_e(payment['form'])}</td></tr>"
        )
    elif payment.get("other_form"):
        meta_rows.append(
            f'<tr class="payment-method"><{label_tag}>Forma płatności</{label_tag}>'
            f"<td>Inna: {_e(payment['other_description'])}</td></tr>"
        )

    if meta_rows:
        blocks.append(
            f'<table class="{table_class}"><tbody>' + "".join(meta_rows) + "</tbody></table>"
        )

    due_terms = payment.get("due_terms") or []
    if due_terms:
        items_html = []
        for term in due_terms:
            parts = []
            if term.get("date"):
                parts.append(
                    f'<span class="term-date">{_e(format_date(term["date"]))}</span>'
                )
            desc = term.get("description")
            if desc:
                parts.append(
                    f'<span class="term-desc">{_e(desc["quantity"])} {_e(desc["unit"])} '
                    f'({_e(desc["event"])})</span>'
                )
            items_html.append(
                '<li class="payment-term-item">' + " — ".join(parts) + "</li>"
            )
        blocks.append(
            f'<div class="payment-group payment-terms"><{heading_tag}>Terminy płatności</{heading_tag}>'
            '<ol class="payment-terms-list">' + "".join(items_html) + "</ol></div>"
        )

    partial_payments = payment.get("partial_payments") or []
    if partial_payments:
        p_rows = []
        for idx, item in enumerate(partial_payments, start=1):
            if item.get("form"):
                method_text = str(item["form"])
            elif item.get("other_form"):
                method_text = f"Inna: {item['other_description']}"
            else:
                method_text = "—"
            p_rows.append(
                '<tr class="payment-partial-row">'
                f"<td>{idx}</td>"
                f'<td class="partial-date">{_e(format_date(item["date"]))}</td>'
                f'<td class="number partial-amount">{_e(format_amount(str(item["amount"])))} {_e(currency)}</td>'
                f'<td class="partial-method">{_e(method_text)}</td>'
                "</tr>"
            )
        blocks.append(
            f'<div class="payment-group payment-partials"><{heading_tag}>Płatności częściowe</{heading_tag}>'
            '<table class="payment-partials-table">'
            '<thead><tr><th>Lp.</th><th>Data zapłaty</th><th class="number">Kwota</th><th>Forma płatności</th></tr></thead>'
            "<tbody>" + "".join(p_rows) + "</tbody></table></div>"
        )

    bank_accounts = payment.get("bank_accounts") or []
    if bank_accounts:
        title = "Rachunek bankowy" if len(bank_accounts) == 1 else "Rachunki bankowe"
        blocks.append(
            f'<div class="payment-group payment-accounts"><{heading_tag}>{title}</{heading_tag}>'
            + _account_cards_html(bank_accounts, "bank-account-card")
            + "</div>"
        )

    factor_accounts = payment.get("factor_accounts") or []
    if factor_accounts:
        title = (
            "Rachunek bankowy faktora"
            if len(factor_accounts) == 1
            else "Rachunki bankowe faktora"
        )
        blocks.append(
            f'<div class="payment-group payment-factor-accounts"><{heading_tag}>{title}</{heading_tag}>'
            + _account_cards_html(factor_accounts, "factor-account-card")
            + "</div>"
        )

    return "".join(blocks)


COMPLEX_PAYMENT_CSS = (
    ".payment-group { margin-top: 8px; } "
    ".payment-group h3 { margin: 0 0 4px; font-size: 12px; } "
    ".payment-terms-list { margin: 0; padding-left: 18px; } "
    ".payment-term-item { margin: 2px 0; overflow-wrap: anywhere; } "
    ".payment-partials-table { width: 100%; border-collapse: collapse; table-layout: fixed; } "
    ".payment-partials-table th, .payment-partials-table td { "
    "border: 1px solid #c7c7c7; padding: 4px 5px; overflow-wrap: anywhere; } "
    ".payment-partials-table th { background: #f4f4f4; text-align: left; } "
    ".bank-account-card, .factor-account-card { "
    "margin: 5px 0; padding: 6px 8px; border: 1px solid #c7c7c7; border-radius: 3px; "
    "background: #fafafa; break-inside: avoid; page-break-inside: avoid; } "
    ".bank-account-card p, .factor-account-card p { "
    "margin: 2px 0; overflow-wrap: anywhere; word-break: break-word; } "
    ".factor-account-card { border-left: 3px solid #687078; }"
)


CORRECTION_CSS = (
    ".correction-section { margin-top: 8px; } "
    ".correction-meta { width: 100%; border-collapse: collapse; margin-bottom: 6px; } "
    ".correction-invoices { width: 100%; border-collapse: collapse; table-layout: fixed; } "
    ".correction-invoices th, .correction-invoices td { "
    "border: 1px solid #c7c7c7; padding: 4px 5px; vertical-align: top; overflow-wrap: anywhere; } "
    ".correction-invoices th { background: #f4f4f4; text-align: left; } "
    "tr.before-correction { background: #f8f9fa; color: #555; } "
    ".correction-badge-before, .correction-badge-after { "
    "display: inline-block; padding: 1px 4px; border-radius: 2px; font-size: 9px; font-weight: 700; } "
    ".correction-badge-before { border: 1px solid #8a949e; background: #eef1f4; color: #495057; } "
    ".correction-badge-after { border: 1px solid #17324d; background: #e8f0f8; color: #17324d; }"
)


def correction_state_badge(row: dict) -> str:
    """Return the HTML cell badge distinguishing before-correction and after-correction lines."""
    if row.get("before_correction"):
        return f'<span class="correction-badge-before">{BEFORE_CORRECTION_LABEL}</span>'
    return f'<span class="correction-badge-after">{AFTER_CORRECTION_LABEL}</span>'


def correction_section_html(
    correction: dict,
    *,
    format_date,
    table_class: str = "correction-meta",
    label_tag: str = "th",
) -> str:
    """Render structured FA(3) KOR correction metadata and corrected invoice references."""
    meta_rows: list[str] = []
    if correction.get("reason"):
        meta_rows.append(
            f'<tr class="correction-reason"><{label_tag}>Przyczyna korekty</{label_tag}>'
            f"<td>{_e(correction['reason'])}</td></tr>"
        )
    if correction.get("correction_kind_label"):
        kind_code = correction.get("correction_kind", "")
        meta_rows.append(
            f'<tr class="correction-kind"><{label_tag}>Typ korekty</{label_tag}>'
            f"<td>{_e(kind_code)} — {_e(correction['correction_kind_label'])}</td></tr>"
        )
    if correction.get("corrected_period"):
        meta_rows.append(
            f'<tr class="correction-period"><{label_tag}>Okres faktury korygowanej</{label_tag}>'
            f"<td>{_e(correction['corrected_period'])}</td></tr>"
        )
    if correction.get("corrected_invoice_number"):
        meta_rows.append(
            f'<tr class="correction-corrected-number"><{label_tag}>Poprawny numer faktury korygowanej</{label_tag}>'
            f"<td>{_e(correction['corrected_invoice_number'])}</td></tr>"
        )

    meta_html = (
        f'<table class="{table_class} correction-meta"><tbody>'
        + "".join(meta_rows)
        + "</tbody></table>"
        if meta_rows
        else ""
    )

    ref_rows: list[str] = []
    for ref in correction.get("corrected_invoices") or []:
        if ref.get("outside_ksef"):
            ksef_cell = '<span class="corrected-ksef-status">Poza KSeF</span>'
        else:
            ksef_cell = (
                '<span class="corrected-ksef-status">Nr KSeF: '
                f'<span class="corrected-ksef-number">{_e(ref["ksef_number"])}</span></span>'
            )
        ref_rows.append(
            '<tr class="corrected-invoice-row">'
            f'<td class="corrected-invoice-date">{_e(format_date(ref["issue_date"]))}</td>'
            f'<td class="corrected-invoice-number">{_e(ref["invoice_number"])}</td>'
            f"<td>{ksef_cell}</td>"
            "</tr>"
        )

    refs_html = (
        '<table class="correction-invoices">'
        "<thead><tr><th>Data wystawienia</th><th>Nr faktury korygowanej</th><th>KSeF</th></tr></thead>"
        "<tbody>" + "".join(ref_rows) + "</tbody></table>"
    )
    return meta_html + refs_html


ADVANCE_TITLE = "Dane zaliczki i wpłaty częściowe"
SETTLEMENT_INVOICE_TITLE = "Rozliczone faktury zaliczkowe"
ORDER_TITLE = "Zamówienie lub umowa"
SETTLEMENT_TITLE = "Rozliczenie"
SETTLEMENT_LINES_NOTE = (
    "Wartości pozycji odzwierciedlają dane zamówienia/usługi z XML; podsumowanie VAT "
    "i kwota P_15 obejmują wyłącznie rozliczaną kwotę po uwzględnieniu wcześniejszych zaliczek."
)

ADVANCE_CSS = (
    ".advance-section, .settlement-section { margin-top: 8px; } "
    ".advance-section h3, .settlement-section h3 { margin: 8px 0 4px; font-size: 12px; } "
    ".advance-payments, .advance-invoices, .order-lines, .settlement-items { "
    "width: 100%; border-collapse: collapse; table-layout: fixed; margin-bottom: 6px; } "
    ".advance-payments th, .advance-payments td, .advance-invoices th, .advance-invoices td, "
    ".order-lines th, .order-lines td, .settlement-items th, .settlement-items td { "
    "border: 1px solid #c7c7c7; padding: 4px 5px; vertical-align: top; overflow-wrap: anywhere; } "
    ".advance-payments th, .advance-invoices th, .order-lines th, .settlement-items th { "
    "background: #f4f4f4; text-align: left; } "
    ".order-value-row, .settlement-result-row { font-weight: 700; }"
)


def document_type_labels(invoice_type: str) -> tuple[str, str]:
    """Return (display_label, uppercase_badge) for supported FA(3) RodzajFaktury values."""
    if invoice_type == "KOR":
        return "Faktura korygująca", "FAKTURA KORYGUJĄCA"
    if invoice_type == "ZAL":
        return "Faktura zaliczkowa", "FAKTURA ZALICZKOWA"
    if invoice_type == "ROZ":
        return "Faktura rozliczeniowa", "FAKTURA ROZLICZENIOWA"
    return "Faktura", "FAKTURA VAT"


def advance_section_html(
    *,
    invoice_type: str,
    partial_advances: list[dict[str, str]],
    advance_invoices: list[dict[str, object]],
    order: dict[str, object] | None,
    currency: str,
    format_amount,
    format_date,
    heading_tag: str = "h2",
    sub_heading_tag: str = "h3",
    heading_class: str = "",
    table_class: str = "details",
    label_tag: str = "th",
) -> str:
    """Render structured FA(3) ZAL/ROZ advance references, partial payments, and order details."""
    blocks: list[str] = []
    h_attr = f' class="{heading_class}"' if heading_class else ""

    if advance_invoices:
        inv_rows: list[str] = []
        for idx, ref in enumerate(advance_invoices, start=1):
            if ref.get("outside_ksef"):
                num_html = f'<span class="advance-invoice-number">{_e(str(ref["invoice_number"]))}</span>'
                ksef_html = '<span class="advance-ksef-status">Poza KSeF</span>'
            else:
                ksef_num = str(ref["ksef_number"])
                num_html = f'<span class="advance-ksef-number">{_e(ksef_num)}</span>'
                ksef_html = '<span class="advance-ksef-status">Wystawiona w KSeF</span>'
            inv_rows.append(
                '<tr class="advance-invoice-row">'
                f"<td>{idx}</td>"
                f"<td>{num_html}</td>"
                f"<td>{ksef_html}</td>"
                "</tr>"
            )
        blocks.append(
            f'<div class="advance-group advance-invoices-group">'
            f"<{sub_heading_tag}>Powiązane faktury zaliczkowe</{sub_heading_tag}>"
            '<table class="advance-invoices">'
            "<thead><tr><th>Lp.</th><th>Numer faktury zaliczkowej / KSeF</th><th>Status KSeF</th></tr></thead>"
            "<tbody>" + "".join(inv_rows) + "</tbody></table></div>"
        )

    if partial_advances:
        has_rate = any(item.get("exchange_rate") for item in partial_advances)
        rate_header = '<th class="number">Kurs waluty</th>' if has_rate else ""
        p_rows: list[str] = []
        for idx, item in enumerate(partial_advances, start=1):
            rate_cell = (
                f'<td class="number advance-rate">{_e(format_amount(str(item["exchange_rate"]))) if item.get("exchange_rate") else "—"}</td>'
                if has_rate
                else ""
            )
            p_rows.append(
                '<tr class="advance-payment-row">'
                f"<td>{idx}</td>"
                f'<td class="advance-payment-date">{_e(format_date(str(item["payment_date"])))}</td>'
                f'<td class="number advance-payment-amount">{_e(format_amount(str(item["amount"])))} {_e(currency)}</td>'
                f"{rate_cell}"
                "</tr>"
            )
        blocks.append(
            f'<div class="advance-group advance-payments-group">'
            f"<{sub_heading_tag}>Otrzymane wpłaty zaliczkowe</{sub_heading_tag}>"
            '<table class="advance-payments">'
            f'<thead><tr><th>Lp.</th><th>Data otrzymania</th><th class="number">Kwota</th>{rate_header}</tr></thead>'
            "<tbody>" + "".join(p_rows) + "</tbody></table></div>"
        )

    if order:
        order_value = str(order.get("value") or "")
        order_lines = order.get("lines") or []
        order_meta = (
            f'<table class="{table_class} order-meta"><tbody>'
            f'<tr class="order-value-row"><{label_tag}>Wartość zamówienia (brutto)</{label_tag}>'
            f'<td class="order-value">{_e(format_amount(order_value))} {_e(currency)}</td></tr>'
            "</tbody></table>"
        )
        o_rows: list[str] = []
        for line in order_lines:
            qty_unit = " ".join(
                part
                for part in (
                    format_amount(str(line["quantity"])) if line.get("quantity") else "",
                    str(line.get("unit") or ""),
                )
                if part
            ) or "—"
            o_rows.append(
                '<tr class="order-line-row">'
                f'<td>{_e(str(line.get("number") or ""))}</td>'
                f'<td>{_e(str(line.get("description") or "—"))}</td>'
                f'<td class="number">{_e(qty_unit)}</td>'
                f'<td class="number">{_e(format_amount(str(line["unit_net"])) + " " + currency) if line.get("unit_net") else "—"}</td>'
                f'<td>{_e(str(line.get("tax_rate") or "—"))}</td>'
                f'<td class="number">{_e(format_amount(str(line["net"])) + " " + currency) if line.get("net") else "—"}</td>'
                f'<td class="number">{_e(format_amount(str(line["vat"])) + " " + currency) if line.get("vat") else "—"}</td>'
                "</tr>"
            )
        order_table = (
            '<table class="order-lines">'
            '<thead><tr><th>Nr</th><th>Opis</th><th class="number">Ilość / j.m.</th>'
            '<th class="number">Cena netto</th><th>VAT</th><th class="number">Wartość netto</th>'
            '<th class="number">Kwota VAT</th></tr></thead>'
            "<tbody>" + "".join(o_rows) + "</tbody></table>"
            if o_rows
            else ""
        )
        blocks.append(
            f'<div class="advance-group order-section">'
            f"<{sub_heading_tag}>{ORDER_TITLE}</{sub_heading_tag}>"
            + order_meta
            + order_table
            + "</div>"
        )

    if not blocks:
        return ""
    title = SETTLEMENT_INVOICE_TITLE if invoice_type == "ROZ" else ADVANCE_TITLE
    return (
        f'<section class="section advance-section"><{heading_tag}{h_attr}>{title}</{heading_tag}>'
        + "".join(blocks)
        + "</section>"
    )


def settlement_section_html(
    settlement: dict[str, object] | None,
    *,
    currency: str,
    format_amount,
    heading_tag: str = "h2",
    sub_heading_tag: str = "h3",
    heading_class: str = "",
    table_class: str = "details",
    label_tag: str = "th",
) -> str:
    """Render structured FA(3) Rozliczenie charges, deductions, and remaining amounts."""
    if not settlement:
        return ""
    h_attr = f' class="{heading_class}"' if heading_class else ""
    blocks: list[str] = []

    charges = settlement.get("charges") or []
    if charges:
        c_rows = "".join(
            '<tr class="settlement-charge-row">'
            f"<td>{idx}</td>"
            f'<td>{_e(str(item["reason"]))}</td>'
            f'<td class="number">{_e(format_amount(str(item["amount"])))} {_e(currency)}</td>'
            "</tr>"
            for idx, item in enumerate(charges, start=1)
        )
        blocks.append(
            f'<div class="settlement-group"><{sub_heading_tag}>Obciążenia</{sub_heading_tag}>'
            '<table class="settlement-items settlement-charges">'
            '<thead><tr><th>Lp.</th><th>Powód obciążenia</th><th class="number">Kwota</th></tr></thead>'
            f"<tbody>{c_rows}</tbody></table></div>"
        )

    deductions = settlement.get("deductions") or []
    if deductions:
        d_rows = "".join(
            '<tr class="settlement-deduction-row">'
            f"<td>{idx}</td>"
            f'<td>{_e(str(item["reason"]))}</td>'
            f'<td class="number">{_e(format_amount(str(item["amount"])))} {_e(currency)}</td>'
            "</tr>"
            for idx, item in enumerate(deductions, start=1)
        )
        blocks.append(
            f'<div class="settlement-group"><{sub_heading_tag}>Odliczenia</{sub_heading_tag}>'
            '<table class="settlement-items settlement-deductions">'
            '<thead><tr><th>Lp.</th><th>Powód odliczenia</th><th class="number">Kwota</th></tr></thead>'
            f"<tbody>{d_rows}</tbody></table></div>"
        )

    totals_rows: list[str] = []
    if settlement.get("charges_total"):
        totals_rows.append(
            f'<tr class="settlement-charges-total"><{label_tag}>Suma obciążeń</{label_tag}>'
            f'<td class="number">{_e(format_amount(str(settlement["charges_total"])))} {_e(currency)}</td></tr>'
        )
    if settlement.get("deductions_total"):
        totals_rows.append(
            f'<tr class="settlement-deductions-total"><{label_tag}>Suma odliczeń</{label_tag}>'
            f'<td class="number">{_e(format_amount(str(settlement["deductions_total"])))} {_e(currency)}</td></tr>'
        )
    if settlement.get("amount_due"):
        totals_rows.append(
            f'<tr class="settlement-result-row settlement-amount-due"><{label_tag}>Do zapłaty</{label_tag}>'
            f'<td class="number">{_e(format_amount(str(settlement["amount_due"])))} {_e(currency)}</td></tr>'
        )
    if settlement.get("amount_to_settle"):
        totals_rows.append(
            f'<tr class="settlement-result-row settlement-amount-to-settle"><{label_tag}>Do rozliczenia / zwrotu</{label_tag}>'
            f'<td class="number">{_e(format_amount(str(settlement["amount_to_settle"])))} {_e(currency)}</td></tr>'
        )
    if totals_rows:
        blocks.append(
            f'<table class="{table_class} settlement-summary"><tbody>'
            + "".join(totals_rows)
            + "</tbody></table>"
        )

    if not blocks:
        return ""
    return (
        f'<section class="section settlement-section"><{heading_tag}{h_attr}>{SETTLEMENT_TITLE}</{heading_tag}>'
        + "".join(blocks)
        + "</section>"
    )
