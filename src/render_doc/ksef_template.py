"""Render a KSeF-inspired, printable FA(3) HTML view.

Features (EN):
- Presents the existing validated FA(3) data model in a standalone A4 layout.
- Accepts an optional local QR KOD I panel without changing legacy HTML.

Funkcje (PL):
- Prezentuje istniejący, zwalidowany model FA(3) w samodzielnym układzie A4.
- W R2 może dołączyć lokalnie wygenerowany QR KOD I i link MF.

File: src/render_doc/ksef_template.py
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from html import escape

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


def _e(value: object) -> str:
    """Escape untrusted text from XML and caller-provided metadata."""
    return escape(str(value), quote=True)


def _pl_decimal(value: str) -> str:
    """Format an original decimal without rounding or discarding precision."""
    number = Decimal(value)
    precision = max(0, -number.as_tuple().exponent)
    text = f"{number:,.{precision}f}"
    return text.replace(",", "\u00a0").replace(".", ",")


def _pl_date(value: object) -> str:
    """Format parser-validated ISO dates for human-readable Polish output."""
    if not value:
        return ""
    return date.fromisoformat(str(value)).strftime("%d.%m.%Y")


def _identity(value: object) -> tuple[str, str]:
    """Split the existing renderer's validated name/NIP presentation value."""
    name, sep, suffix = str(value).rpartition(" (NIP: ")
    if sep and suffix.endswith(")"):
        return name, suffix[:-1]
    return str(value), ""


# Applied only when a line carries P_10, so other documents keep their layout.
_DISCOUNT_CSS = """
.items.discount-items .col-name { width: 21%; }
.items.discount-items .col-quantity { width: 9%; }
.items.discount-items .col-unit { width: 8%; }
.items.discount-items .col-price { width: 12%; }
.items.discount-items .col-discount { width: 12%; }
.items.discount-items .col-vat { width: 9%; }
.items.discount-items .col-net { width: 13%; }
.items.discount-items.line-vat-items .col-name { width: 19%; }
.items.discount-items.line-vat-items .col-unit { width: 6%; }
.items.discount-items.line-vat-items .col-price { width: 11%; }
.items.discount-items.line-vat-items .col-discount { width: 11%; }
.items.discount-items.line-vat-items .col-net { width: 12%; }
.items.discount-items.line-vat-items .col-line-vat { width: 12%; }
"""


def _party_card(
    heading: str, identity: object, address: object, extra: dict | None
) -> str:
    meta = extra.get("identity") if isinstance(extra, dict) else None
    if isinstance(meta, dict) and meta.get("kind") in {"nip", "vat_eu", "other_id", "no_id"}:
        kind = meta["kind"]
        name = str(meta.get("name") or "")
        if kind == "nip":
            id_html = f'<p class="party-nip"><strong>NIP:</strong> {_e(meta.get("nip") or "")}</p>'
        elif kind == "vat_eu":
            eu_code = str(meta.get("country_code") or "")
            vat_eu = str(meta.get("vat_eu") or "")
            id_html = (
                f'<p class="party-id"><strong>VAT UE:</strong> '
                f'{_e(f"{eu_code} {vat_eu}".strip())}</p>'
            )
        elif kind == "other_id":
            country_code = str(meta.get("country_code") or "")
            tax_id = str(meta.get("tax_id") or "")
            label = f"ID podatkowe ({country_code})" if country_code else "ID podatkowe"
            id_html = (
                f'<p class="party-id"><strong>{_e(label)}:</strong> {_e(tax_id)}</p>'
            )
        else:
            id_html = '<p class="party-id">Brak identyfikatora podatkowego</p>'
    else:
        name, nip = _identity(identity)
        id_html = f'<p class="party-nip"><strong>NIP:</strong> {_e(nip)}</p>' if nip else ""
    tax_prefix = str(extra.get("tax_prefix") or "") if isinstance(extra, dict) else ""
    prefix_html = (
        f'<p class="party-tax-prefix"><strong>Prefiks VAT UE:</strong> {_e(tax_prefix)}</p>'
        if tax_prefix
        else ""
    )
    name_html = f'<p class="party-name">{_e(name)}</p>' if name else ""
    lines = "".join(f'<p class="party-address">{_e(line)}</p>' for line in address)
    return (
        '<div class="party-card">'
        f"<h2>{_e(heading)}</h2>"
        f"{name_html}"
        + id_html
        + prefix_html
        + lines
        + (party_extra_html(extra, "party-contact") if extra else "")
        + "</div>"
    )


def _gross_by_rate(entry: dict[str, str | None]) -> str:
    """Provide informative tax-band gross from source net/VAT, not from rows."""
    net = entry["net"]
    tax = entry["vat"]
    if net is None:
        return "—"
    if tax is None:
        if entry.get("kind") == "oss":
            # Optional P_14_5 is missing; do not display net amount as gross.
            return "—"
        # Missing tax occurs only for 0%, exempt, non-taxable, reverse charge, or margin.
        return _pl_decimal(net)
    precision = max(
        0,
        -Decimal(net).as_tuple().exponent,
        -Decimal(tax).as_tuple().exponent,
    )
    return _pl_decimal(f"{Decimal(net) + Decimal(tax):.{precision}f}")


_CSS = """
* { box-sizing: border-box; }
html { background: #fff; }
body { margin: 0 auto; padding: 24px 28px 18px; max-width: 900px;
       color: #343a40; font: 12px/1.42 Arial, Helvetica, sans-serif; }
h1, h2, h3, p { margin-top: 0; }
h1 { font-size: 24px; line-height: 1.1; margin-bottom: 3px; color: #343a40; }
h2 { font-size: 13px; margin-bottom: 9px; }
h3 { font-size: 12px; margin: 0 0 7px; }
.ksef-brand { display: flex; flex-direction: column; justify-content: flex-start; }
.ksef-word { font-size: 25px; font-weight: 700; letter-spacing: -.04em; }
.ksef-red { color: #c51a29; }
.ksef-subtitle { font-size: 9px; color: #657078; }
.document-header { display: flex; justify-content: space-between; gap: 25px;
                   align-items: flex-start; border-bottom: 2px solid #343a40;
                   padding-bottom: 14px; margin-bottom: 15px; }
.invoice-meta { max-width: 70%; text-align: right; overflow-wrap: anywhere; }
.invoice-meta .label { display: block; font-size: 9px; color: #687078; }
.invoice-number { font-size: 17px; font-weight: 700; line-height: 1.2; overflow-wrap: anywhere; }
.invoice-type { font-size: 11px; font-weight: 700; }
.ksef-number { font-size: 10px; margin-top: 5px; overflow-wrap: anywhere; }
.ksef-number strong { color: #343a40; }
.section { margin: 12px 0 15px; }
.section-title { border-top: 1px solid #afb6bc; padding-top: 9px; margin: 0 0 9px;
                 font-size: 12px; font-weight: 700; }
.parties { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 20px; }
.party-card { min-width: 0; overflow-wrap: anywhere; }
.party-card h2 { font-size: 11px; color: #343a40; }
.party-card p { margin: 0 0 3px; }
.party-name { font-weight: 700; }
.party-nip, .party-address { font-size: 10px; }
.details { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px 20px; }
.detail-label { display: block; color: #657078; font-size: 10px; }
.detail-value { display: block; font-weight: 700; }
.table-wrap { width: 100%; }
table { width: 100%; border-collapse: collapse; border-spacing: 0; table-layout: fixed; }
th, td { border: 1px solid #c3c7cc; padding: 6px 5px; vertical-align: top;
         overflow-wrap: anywhere; }
th { background: #f6f7fa; text-align: left; font-size: 10px; font-weight: 700; }
td { font-size: 10px; }
.number { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
.description { white-space: pre-wrap; }
.line-index { text-align: center; }
.items .col-nr { width: 6%; }
.items .col-name { width: 32%; }
.items .col-quantity { width: 10%; }
.items .col-unit { width: 9%; }
.items .col-price { width: 16%; }
.items .col-vat { width: 9%; }
.items .col-net { width: 18%; }
.items.line-vat-items .col-name { width: 24%; }
.items.line-vat-items .col-price { width: 14%; }
.items.line-vat-items .col-net { width: 14%; }
.items .col-line-vat { width: 14%; }
.vat-summary { margin-top: 13px; }
.vat-summary .col-rate { width: 25%; }
.vat-summary .col-net, .vat-summary .col-vat, .vat-summary .col-gross { width: 25%; }
.amount-due { display: flex; justify-content: flex-end; align-items: baseline;
              gap: 12px; margin: 13px 0 7px; font-size: 12px; }
.amount-due strong { font-size: 17px; white-space: nowrap; color: #202830; }
.payments td:first-child, .extra td:first-child { width: 35%; font-weight: 700; }
/* R2: self-contained, printable KSeF KOD I section. */
.verification { border-top: 1px solid #c3c7cc; padding-top: 9px; }
.verification-grid { display: flex; gap: 20px; align-items: flex-start; }
.verification-qr { text-align: center; flex: 0 0 40mm; min-width: 0; }
.qr-image { display: block; width: 36mm; height: 36mm; margin: 0 auto;
            image-rendering: pixelated; }
.qr-label { font-weight: 700; font-size: 9px; overflow-wrap: anywhere; padding-top: 6px; }
.verification-info { flex: 1; min-width: 0; overflow-wrap: anywhere; }
.verification-info p { margin-bottom: 8px; }
.verification-info a { display: block; color: #174a8b; overflow-wrap: anywhere; }
.verification-hint { font-size: 9px; color: #657078; margin-top: 11px; }
.verification-environment { color: #a3192d; font-weight: 700; }
.paper-footer { border-top: 1px solid #afb6bc; padding-top: 6px;
                color: #657078; font-size: 9px; margin-top: 20px; }
.verification + .paper-footer { margin-top: 8px; }
@page { size: A4; margin: 12mm;
        @bottom-right { content: counter(page) " / " counter(pages); color: #657078;
                        font: 9pt Arial, Helvetica, sans-serif; } }
@media print {
  html, body { width: auto; max-width: none; margin: 0; padding: 0; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; page-break-inside: avoid; }
  .document-header, .parties, .details, .amount-due, .paper-footer, .verification {
    break-inside: avoid; page-break-inside: avoid; }
  .section { margin-top: 10px; }
}
@media screen and (max-width: 640px) {
  body { padding: 15px; }
  .document-header { gap: 10px; }
  .invoice-meta { max-width: 60%; }
  .parties, .details { grid-template-columns: 1fr; }
  .verification-grid { flex-direction: column; }
  .table-wrap { overflow-x: auto; }
  .items { min-width: 700px; }
}
""".strip()


def _ksef_fx_items_css(
    *,
    has_unit_net: bool = True,
    has_unit_gross: bool = False,
    has_net: bool = True,
    has_gross: bool = False,
    has_discount: bool,
    has_line_vat: bool,
    has_line_date: bool,
    has_line_rate: bool,
    has_excise: bool = False,
) -> str:
    """Build conditional column-width rules when extra FX or dual net/gross columns are present."""
    has_extra_gn = (has_unit_net and has_unit_gross) or (has_net and has_gross)
    if not (has_line_date or has_line_rate or has_extra_gn or has_excise):
        return ""
    widths: dict[str, int] = {
        ".col-nr": 5,
        ".col-quantity": 7 if has_extra_gn else 8,
        ".col-unit": 5 if has_extra_gn else 6,
        ".col-vat": 7 if has_extra_gn else 8,
    }
    if has_unit_net:
        widths[".col-price"] = 10 if has_extra_gn else 11
    if has_unit_gross:
        widths[".col-price-gross"] = 10 if has_extra_gn else 11
    if has_discount:
        widths[".col-discount"] = 9 if has_extra_gn else 10
    if has_net:
        widths[".col-net"] = 10 if has_extra_gn else 12
    if has_gross:
        widths[".col-gross-val"] = 10 if has_extra_gn else 12
    if has_line_vat:
        widths[".col-line-vat"] = 9 if has_extra_gn else 10
    if has_excise:
        widths[".col-line-excise"] = 9 if has_extra_gn else 11
    if has_line_date:
        widths[".col-line-date"] = 10 if has_extra_gn else 11
    if has_line_rate:
        widths[".col-line-rate"] = 9 if has_extra_gn else 10
    widths[".col-name"] = max(14, 100 - sum(widths.values()))
    rules = [
        f".items.fx-items {col} {{ width: {pct}%; }}"
        for col, pct in widths.items()
    ]
    rules.append(".items.fx-items th, .items.fx-items td { padding: 5px 4px; font-size: 9.5px; }")
    return "\n" + "\n".join(rules)


def render_ksef_template(
    data: dict[str, object],
    rows: list[dict[str, object]],
    summary: list[dict[str, str | None]],
    additional_descriptions: list[dict[str, str]],
    ksef_number: str | None,
    *,
    verification_panel: str = "",
) -> str:
    """Make an offline, KSeF-inspired HTML document from validated FA(3) data."""
    number = _e(data["number"])
    raw_currency = str(data["currency"])
    currency = _e(raw_currency)
    is_fx = raw_currency != "PLN"
    invoice_type = str(data.get("invoice_type") or "VAT")
    is_correction = invoice_type == "KOR"
    is_advance = invoice_type in ("ZAL", "ROZ")
    doc_label, doc_type_badge = document_type_labels(invoice_type)
    ksef_line = (
        f'<p class="ksef-number"><strong>Numer KSeF:</strong> {_e(ksef_number)}</p>'
        if ksef_number is not None
        else ""
    )
    header = (
        '<header class="document-header">'
        '<div class="ksef-brand"><div class="ksef-word">KSe<span class="ksef-red">F</span></div>'
        '<div class="ksef-subtitle">Krajowy System e-Faktur</div></div>'
        '<div class="invoice-meta">'
        '<span class="label">Numer faktury</span>'
        f'<div class="invoice-number">{number}</div>'
        f'<div class="invoice-type">{doc_type_badge}</div>'
        f"{ksef_line}</div></header>"
    )
    correction_section = (
        f'<section class="section correction-section"><h2 class="section-title">{CORRECTION_TITLE}</h2>'
        + correction_section_html(
            data["correction"],
            format_date=_pl_date,
            table_class="extra",
            label_tag="td",
        )
        + "</section>"
        if is_correction and data.get("correction")
        else ""
    )
    advance_section = (
        advance_section_html(
            invoice_type=invoice_type,
            partial_advances=data.get("partial_advances") or [],
            advance_invoices=data.get("advance_invoices") or [],
            order=data.get("order"),
            currency=raw_currency,
            format_amount=_pl_decimal,
            format_date=_pl_date,
            heading_tag="h2",
            sub_heading_tag="h3",
            heading_class="section-title",
            table_class="extra",
            label_tag="td",
        )
        if is_advance
        else ""
    )
    settlement_section = (
        settlement_section_html(
            data.get("settlement"),
            currency=raw_currency,
            format_amount=_pl_decimal,
            heading_tag="h2",
            sub_heading_tag="h3",
            heading_class="section-title",
            table_class="extra",
            label_tag="td",
        )
        if data.get("settlement")
        else ""
    )
    parties = (
        '<section class="section" aria-label="Dane kontrahentów">'
        '<div class="parties">'
        + _party_card(
            "Sprzedawca", data["seller"], data["seller_address"], data.get("seller_extra")
        )
        + _party_card(
            "Nabywca", data["buyer"], data["buyer_address"], data.get("buyer_extra")
        )
        + "</div></section>"
    )
    has_split_payment = bool(data.get("split_payment"))
    has_reverse_charge = bool(data.get("reverse_charge"))
    has_oss = bool(data.get("oss_procedure"))
    has_excise_refund = bool(data.get("excise_refund"))
    margin_procedure = str(data["margin_procedure"]) if data.get("margin_procedure") else ""
    has_margin_summary = any(item.get("kind") == "margin" for item in summary)
    details = (
        '<section class="section"><h2 class="section-title">Szczegóły faktury</h2>'
        '<div class="details">'
        '<div><span class="detail-label">Data wystawienia</span>'
        f'<span class="detail-value">{_pl_date(data["issue_date"])}</span></div>'
        '<div><span class="detail-label">Waluta</span>'
        f'<span class="detail-value">{currency}</span></div>'
        + (
            '<div><span class="detail-label">Data dostawy lub wykonania usługi</span>'
            f'<span class="detail-value">{_pl_date(data["delivery_date"])}</span></div>'
            if data["delivery_date"]
            else ""
        )
        + (
            '<div><span class="detail-label">Adnotacje</span>'
            + (
                f'<span class="detail-value split-payment">{SPLIT_PAYMENT_LABEL}</span>'
                if has_split_payment
                else ""
            )
            + (
                f'<span class="detail-value reverse-charge">{REVERSE_CHARGE_LABEL}</span>'
                if has_reverse_charge
                else ""
            )
            + (
                f'<span class="detail-value oss-procedure">{OSS_PROCEDURE_LABEL}</span>'
                if has_oss
                else ""
            )
            + (
                f'<span class="detail-value margin-procedure">{_e(margin_procedure)}</span>'
                if margin_procedure
                else ""
            )
            + (
                f'<span class="detail-value excise-refund">{EXCISE_REFUND_LABEL}</span>'
                if has_excise_refund
                else ""
            )
            + "</div>"
            if (
                has_split_payment
                or has_reverse_charge
                or has_oss
                or margin_procedure
                or has_excise_refund
            )
            else ""
        )
        + "</div></section>"
    )
    has_before_correction = any(row.get("before_correction") for row in rows)
    has_unit_net = any(row.get("unit_net") for row in rows)
    has_unit_gross = any(row.get("unit_gross") for row in rows)
    has_net = any(row.get("net") for row in rows)
    has_gross = any(row.get("gross") for row in rows)
    has_line_vat = any(row.get("line_vat") for row in rows)
    has_excise = any(row.get("excise") for row in rows)
    has_discount = any(row.get("discount") for row in rows)
    has_line_date = any(row.get("delivery_date") for row in rows)
    has_line_rate = any(row.get("exchange_rate") for row in rows)
    has_annex_15 = any(row.get("annex_15") for row in rows)
    has_vat_pln = any(item.get("vat_pln") is not None for item in summary)
    has_extra_gn = (has_unit_net and has_unit_gross) or (has_net and has_gross)
    cur_suffix = f" ({currency})" if is_fx else ""
    unit_net_header = (
        f'<th class="col-price number">Cena netto{cur_suffix}</th>'
        if has_unit_net
        else ""
    )
    unit_gross_header = (
        f'<th class="{"col-price-gross" if has_unit_net else "col-price"} number">Cena brutto{cur_suffix}</th>'
        if has_unit_gross
        else ""
    )
    net_header = (
        f'<th class="col-net number">Wartość netto{cur_suffix}</th>'
        if has_net
        else ""
    )
    gross_header = (
        f'<th class="{"col-gross-val" if has_net else "col-net"} number">Wartość brutto{cur_suffix}</th>'
        if has_gross
        else ""
    )
    vat_header = (
        f'<th class="col-line-vat number">Kwota VAT{cur_suffix}</th>'
        if has_line_vat
        else ""
    )
    excise_header = (
        f'<th class="col-line-excise number">Kwota akcyzy{cur_suffix}</th>'
        if has_excise
        else ""
    )
    item_class = "items line-vat-items" if has_line_vat else "items"
    if has_discount:
        item_class += " discount-items"
    if has_line_date or has_line_rate or has_extra_gn or has_excise or has_before_correction:
        item_class += " fx-items"
    discount_header = (
        f'<th class="col-discount number">{DISCOUNT_HEADER}{cur_suffix}</th>'
        if has_discount
        else ""
    )
    line_date_header = (
        '<th class="col-line-date">Data dostawy</th>' if has_line_date else ""
    )
    line_rate_header = (
        '<th class="col-line-rate number">Kurs waluty</th>' if has_line_rate else ""
    )
    discount_note_text = DISCOUNT_NOTE_GROSS if has_gross else DISCOUNT_NOTE
    discount_note = (
        f'<p class="footnote" style="font-size:9px">{discount_note_text}</p>'
        if has_discount
        else ""
    )
    all_terms = terms_with_contractual_rate(
        data.get("terms") or [],
        data.get("contractual_rate"),
        format_rate=_pl_decimal,
    )
    # Conditional rules keep documents without these fields byte-identical.
    style = _CSS + ("\n" + _DISCOUNT_CSS.strip() if has_discount else "")
    style += _ksef_fx_items_css(
        has_unit_net=has_unit_net,
        has_unit_gross=has_unit_gross,
        has_net=has_net,
        has_gross=has_gross,
        has_discount=has_discount,
        has_line_vat=has_line_vat,
        has_line_date=has_line_date,
        has_line_rate=has_line_rate,
        has_excise=has_excise,
    )
    if has_vat_pln:
        style += (
            "\n.vat-summary.has-vat-pln .col-rate, "
            ".vat-summary.has-vat-pln .col-net, "
            ".vat-summary.has-vat-pln .col-vat, "
            ".vat-summary.has-vat-pln .col-vat-pln, "
            ".vat-summary.has-vat-pln .col-gross { width: 20%; }"
        )
    if any(
        party and (party["correspondence"] or party["contacts"])
        for party in (data.get("seller_extra"), data.get("buyer_extra"))
    ):
        style += "\n.party-contact { font-size: 10px; }"
    if all_terms:
        style += "\n.terms td:first-child { width: 35%; font-weight: 700; }"
    if has_annex_15:
        style += (
            "\n.annex-15 { display: inline-block; margin-top: 2px; padding: 1px 4px; "
            "border: 1px solid #8a949e; border-radius: 2px; background: #f6f7fa; "
            "color: #343a40; font-size: 9px; font-weight: 700; }"
        )
    if is_correction:
        style += "\n" + CORRECTION_CSS
    if is_advance or data.get("settlement"):
        style += "\n" + ADVANCE_CSS
    if has_before_correction:
        style += "\n.items .col-state { width: 11%; }"
    payment_obj = data.get("payment")
    complex_payment = not is_simple_payment(payment_obj)
    if complex_payment:
        style += "\n" + COMPLEX_PAYMENT_CSS
    state_header = (
        f'<th class="col-state">{CORRECTION_STATUS_HEADER}</th>'
        if has_before_correction
        else ""
    )
    correction_note = (
        f'<p class="footnote correction-lines-note" style="font-size:9px">{CORRECTION_LINES_NOTE}</p>'
        if has_before_correction
        else ""
    )
    line_rows = "".join(
        (
            '<tr class="before-correction">'
            if row.get("before_correction")
            else ('<tr class="after-correction">' if has_before_correction else "<tr>")
        )
        + f'<td class="line-index">{_e(row["number"])}</td>'
        + (
            f'<td class="correction-state">{correction_state_badge(row)}</td>'
            if has_before_correction
            else ""
        )
        + f'<td class="description">{_e(row["description"])}{identifiers_html(row)}{annex_15_html(row)}</td>'
        f'<td class="number">{_e(_pl_decimal(str(row["quantity"])))}</td>'
        f"<td>{_e(row['unit']) if row['unit'] else '—'}</td>"
        + (
            '<td class="number">'
            + (_e(_pl_decimal(str(row["unit_net"]))) if row.get("unit_net") else "—")
            + "</td>"
            if has_unit_net
            else ""
        )
        + (
            '<td class="number">'
            + (_e(_pl_decimal(str(row["unit_gross"]))) if row.get("unit_gross") else "—")
            + "</td>"
            if has_unit_gross
            else ""
        )
        + (
            '<td class="number">'
            + (_e(_pl_decimal(str(row["discount"]))) if row.get("discount") else "—")
            + "</td>"
            if has_discount else ""
        )
        + f"<td>{_e(row['tax_rate'])}</td>"
        + (
            '<td class="number">'
            + (_e(_pl_decimal(str(row["net"]))) if row.get("net") else "—")
            + "</td>"
            if has_net
            else ""
        )
        + (
            '<td class="number">'
            + (_e(_pl_decimal(str(row["gross"]))) if row.get("gross") else "—")
            + "</td>"
            if has_gross
            else ""
        )
        + (
            '<td class="number line-vat">'
            + (_e(_pl_decimal(str(row["line_vat"]))) if row.get("line_vat") else "—")
            + "</td>"
            if has_line_vat else ""
        )
        + (
            '<td class="number line-excise">'
            + (_e(_pl_decimal(str(row["excise"]))) if row.get("excise") else "—")
            + "</td>"
            if has_excise else ""
        )
        + (
            '<td class="line-date">'
            + (_e(_pl_date(row["delivery_date"])) if row.get("delivery_date") else "—")
            + "</td>"
            if has_line_date else ""
        )
        + (
            '<td class="number line-rate">'
            + (_e(_pl_decimal(str(row["exchange_rate"]))) if row.get("exchange_rate") else "—")
            + "</td>"
            if has_line_rate else ""
        )
        + "</tr>"
        for row in rows
    )
    settlement_note = (
        f'<p class="footnote settlement-lines-note" style="font-size:9px">{SETTLEMENT_LINES_NOTE}</p>'
        if invoice_type == "ROZ"
        else ""
    )
    items_title = (
        "Pozycje faktury rozliczeniowej"
        if invoice_type == "ROZ"
        else ("Pozycje faktury zaliczkowej" if invoice_type == "ZAL" else "Pozycje faktury")
    )
    items = (
        f'<section class="section"><h2 class="section-title">{items_title}</h2>'
        f'<div class="table-wrap"><table class="{item_class}">'
        f'<thead><tr><th class="col-nr">Lp.</th>{state_header}<th class="col-name">Nazwa towaru lub usługi</th>'
        '<th class="col-quantity number">Ilość</th><th class="col-unit">J.m.</th>'
        f'{unit_net_header}{unit_gross_header}{discount_header}<th class="col-vat">VAT</th>'
        f'{net_header}{gross_header}{vat_header}{excise_header}{line_date_header}{line_rate_header}</tr></thead>'
        f"<tbody>{line_rows}</tbody></table></div>{discount_note}{correction_note}{settlement_note}</section>"
        if rows
        else ""
    )
    vat_table_class = "vat-summary has-vat-pln" if has_vat_pln else "vat-summary"
    vat_pln_header = (
        '<th class="col-vat-pln number">VAT (PLN)</th>' if has_vat_pln else ""
    )
    vat_rows = "".join(
        "<tr>"
        f"<td>{_e(item['rate'] or '')}</td>"
        f'<td class="number">{_e(_pl_decimal(item["net"])) if item["net"] is not None else "—"}</td>'
        f'<td class="number">{_e(_pl_decimal(item["vat"])) if item["vat"] is not None else "—"}</td>'
        + (
            '<td class="number vat-pln">'
            + (_e(_pl_decimal(item["vat_pln"])) if item.get("vat_pln") is not None else "—")
            + "</td>"
            if has_vat_pln else ""
        )
        + f'<td class="number">{_e(_gross_by_rate(item))}</td>'
        "</tr>"
        for item in summary
    )
    vat_pln_note = (
        " Kwoty VAT (PLN) pochodzą bezpośrednio z pól źródłowych P_14_*W bez przeliczania."
        if has_vat_pln
        else ""
    )
    margin_note = f" {MARGIN_SUMMARY_NOTE}" if has_margin_summary else ""
    excise_note = f" {EXCISE_NOTE}" if has_excise else ""
    tax = (
        '<section class="section"><h2 class="section-title">Podsumowanie stawek VAT</h2>'
        f'<div class="table-wrap"><table class="{vat_table_class}">'
        '<thead><tr><th class="col-rate">Stawka</th>'
        f'<th class="col-net number">Netto{cur_suffix}</th><th class="col-vat number">VAT{cur_suffix}</th>'
        f'{vat_pln_header}<th class="col-gross number">Brutto*{cur_suffix}</th></tr></thead>'
        f"<tbody>{vat_rows}</tbody></table></div>"
        '<p class="footnote" style="font-size:9px">'
        "* Brutto według stawki obliczono informacyjnie z wartości netto i VAT z XML; "
        "dla stawek 0%, zw, nie podlega, odwrotne obciążenie i procedury marży pokazuje wartość z XML; "
        "dla OSS bez opcjonalnego P_14_5 wyświetla „—” (nie traktuje netto jako brutto i nie wylicza brakującego VAT). "
        f"Suma należności pochodzi bezpośrednio z P_15.{vat_pln_note}{margin_note}{excise_note}"
        "</p>"
        '<div class="amount-due"><span>Kwota należności ogółem:</span>'
        f"<strong>{_e(_pl_decimal(str(data['gross'])))} {currency}</strong></div>"
        "</section>"
    )
    if not complex_payment:
        payment_fields = (
            ("Termin płatności", "payment_due_date"),
            ("Forma płatności", "payment_form"),
            ("Rachunek bankowy", "bank_account"),
        )
        payment_rows = "".join(
            f"<tr><td>{_e(label)}</td><td>{_e(_pl_date(data[key]) if key == 'payment_due_date' else data[key])}</td></tr>"
            for label, key in payment_fields
            if data.get(key)
        )
        payment = (
            '<section class="section"><h2 class="section-title">Płatność</h2>'
            f'<table class="payments"><tbody>{payment_rows}</tbody></table></section>'
            if payment_rows
            else ""
        )
    else:
        payment = (
            '<section class="section"><h2 class="section-title">Płatność</h2>'
            + complex_payment_html(
                payment_obj,
                currency=raw_currency,
                format_amount=_pl_decimal,
                format_date=_pl_date,
                heading_tag="h3",
                table_class="payments",
                label_tag="td",
            )
            + "</section>"
        )
    extra_rows = "".join(
        f"<tr><td>{_e(item['key'])}</td><td>{_e(item['value'])}</td></tr>"
        for item in additional_descriptions
    )
    extra = (
        '<section class="section"><h2 class="section-title">Dodatkowe informacje</h2>'
        f'<table class="extra"><tbody>{extra_rows}</tbody></table></section>'
        if extra_rows
        else ""
    )
    if all_terms:
        extra += (
            f'<section class="section"><h2 class="section-title">{TERMS_TITLE}</h2>'
            f'<table class="terms"><tbody>{terms_rows_html(all_terms)}'
            "</tbody></table></section>"
        )
    if data.get("footers"):
        extra += (
            '<section class="section invoice-footer">'
            f'<h2 class="section-title">{FOOTER_TITLE}</h2>'
            f"{footers_html(data['footers'])}</section>"
        )
    footer = (
        '<footer class="paper-footer">Podgląd danych faktury ustrukturyzowanej FA(3). '
        "Sam podgląd nie potwierdza autentyczności faktury w KSeF."
        "</footer>"
    )
    return (
        '<!doctype html>\n<html lang="pl"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{doc_label} {number}</title><style>{style}</style></head><body>"
        + header
        + parties
        + details
        + correction_section
        + advance_section
        + items
        + tax
        + settlement_section
        + payment
        + extra
        + verification_panel
        + footer
        + "</body></html>\n"
    )
