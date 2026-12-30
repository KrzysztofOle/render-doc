"""Unit tests for complex FA(3) Platnosc parser and model (CP01).

Features (EN):
- Verifies single/multiple due terms, TerminOpis, bank accounts, factor accounts,
  paid status, partial payments, other payment descriptions and missing fields.
- Verifies order preservation, duplicates, exact Decimal scale and XSD limits.
- Verifies controlled UnsupportedDocumentError rejections for invalid structures/out-of-scope fields.

Funkcje (PL):
- Weryfikuje pojedyncze i wielokrotne terminy, TerminOpis, rachunki bankowe i faktora,
  status zapłaty, płatności częściowe, inne formy płatności oraz braki pól.
- Weryfikuje zachowanie kolejności, duplikatów, skali Decimal i limitów XSD.
- Weryfikuje kontrolowane odmowy UnsupportedDocumentError dla błędnych struktur i pól poza zakresem.

File: tests/test_payment_parser.py
"""

from __future__ import annotations

import pytest

from render_doc import UnsupportedDocumentError
from render_doc.renderer import _parse_invoice

NS = "http://crd.gov.pl/wzor/2025/06/25/13775/"


def _build_payment_xml(
    payment_xml: str = "",
    *,
    currency: str = "PLN",
    p_18a: str = "2",
    totals: str = "<P_13_1>1000.00</P_13_1><P_14_1>230.00</P_14_1><P_15>1230.00</P_15>",
    rows: str = (
        "<FaWiersz><NrWierszaFa>1</NrWierszaFa><P_7>Usługa konsultingowa</P_7>"
        "<P_8A>szt.</P_8A><P_8B>1</P_8B><P_9A>1000.00</P_9A><P_11>1000.00</P_11>"
        "<P_12>23</P_12></FaWiersz>"
    ),
) -> bytes:
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<Faktura xmlns="{NS}">'
        "<Naglowek>"
        '<KodFormularza kodSystemowy="FA (3)" wersjaSchemy="1-0E">FA</KodFormularza>'
        "<WariantFormularza>3</WariantFormularza>"
        "<DataWytworzeniaFa>2026-12-30T10:00:00Z</DataWytworzeniaFa>"
        "</Naglowek>"
        "<Podmiot1>"
        "<DaneIdentyfikacyjne><NIP>1111111111</NIP><Nazwa>Sprzedawca Sp. z o.o.</Nazwa></DaneIdentyfikacyjne>"
        "<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Testowa 1, 00-001 Warszawa</AdresL1></Adres>"
        "</Podmiot1>"
        "<Podmiot2>"
        "<DaneIdentyfikacyjne><NIP>2222222222</NIP><Nazwa>Nabywca Sp. z o.o.</Nazwa></DaneIdentyfikacyjne>"
        "<Adres><KodKraju>PL</KodKraju><AdresL1>ul. Kliencka 2, 00-002 Kraków</AdresL1></Adres>"
        "<JST>2</JST><GV>2</GV>"
        "</Podmiot2>"
        "<Fa>"
        f"<KodWaluty>{currency}</KodWaluty>"
        "<P_1>2026-12-30</P_1>"
        "<P_2>FV/PAY/2026/1</P_2>"
        f"{totals}"
        "<Adnotacje>"
        f"<P_16>2</P_16><P_17>2</P_17><P_18>2</P_18><P_18A>{p_18a}</P_18A>"
        "<Zwolnienie><P_19N>1</P_19N></Zwolnienie>"
        "<NoweSrodkiTransportu><P_22N>1</P_22N></NoweSrodkiTransportu>"
        "<P_23>2</P_23><PMarzy><P_PMarzyN>1</P_PMarzyN></PMarzy>"
        "</Adnotacje>"
        "<RodzajFaktury>VAT</RodzajFaktury>"
        f"{rows}"
        f"{payment_xml}"
        "</Fa>"
        "</Faktura>"
    ).encode()


def test_parse_no_payment_section_and_empty_payment_section() -> None:
    data, _, _, _ = _parse_invoice(_build_payment_xml(""))
    assert data["payment"] is None
    assert data["payment_due_date"] == ""
    assert data["payment_form"] == ""
    assert data["bank_account"] == ""

    data_empty, _, _, _ = _parse_invoice(_build_payment_xml("<Platnosc></Platnosc>"))
    assert data_empty["payment"] is None


def test_parse_multiple_due_terms_with_descriptions_order_and_duplicates() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<TerminPlatnosci><Termin>2027-01-15</Termin></TerminPlatnosci>"
        "<TerminPlatnosci><TerminOpis>"
        "<Ilosc>14</Ilosc><Jednostka>dni</Jednostka>"
        "<ZdarzeniePoczatkowe>od daty wystawienia faktury</ZdarzeniePoczatkowe>"
        "</TerminOpis></TerminPlatnosci>"
        "<TerminPlatnosci><Termin>2027-01-15</Termin><TerminOpis>"
        "<Ilosc>30</Ilosc><Jednostka>dni</Jednostka>"
        "<ZdarzeniePoczatkowe>od dostawy</ZdarzeniePoczatkowe>"
        "</TerminOpis></TerminPlatnosci>"
        "</Platnosc>"
    )
    data, _, _, _ = _parse_invoice(xml)
    pay = data["payment"]
    assert pay is not None
    assert pay["due_terms"] == [
        {"date": "2027-01-15", "description": None},
        {
            "date": "",
            "description": {
                "quantity": "14",
                "unit": "dni",
                "event": "od daty wystawienia faktury",
            },
        },
        {
            "date": "2027-01-15",
            "description": {
                "quantity": "30",
                "unit": "dni",
                "event": "od dostawy",
            },
        },
    ]
    assert pay["form"] == ""
    assert pay["bank_accounts"] == []


def test_parse_multiple_bank_accounts_and_factor_accounts_with_all_fields() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<RachunekBankowy>"
        "<NrRB>PL61109010140000071219812874</NrRB>"
        "<SWIFT>WBKPPLPP</SWIFT>"
        "<RachunekWlasnyBanku>1</RachunekWlasnyBanku>"
        "<NazwaBanku>Bank Pierwszy S.A.</NazwaBanku>"
        "<OpisRachunku>Rachunek PLN</OpisRachunku>"
        "</RachunekBankowy>"
        "<RachunekBankowy>"
        "<NrRB>PL61109010140000071219812874</NrRB>"
        "<NazwaBanku>Bank Drugi S.A.</NazwaBanku>"
        "</RachunekBankowy>"
        "<RachunekBankowyFaktora>"
        "<NrRB>PL27114020040000300201355387</NrRB>"
        "<SWIFT>BREXPLPW</SWIFT>"
        "<RachunekWlasnyBanku>2</RachunekWlasnyBanku>"
        "<NazwaBanku>Faktor Bank S.A.</NazwaBanku>"
        "<OpisRachunku>Cesja wierzytelności</OpisRachunku>"
        "</RachunekBankowyFaktora>"
        "</Platnosc>"
    )
    data, _, _, _ = _parse_invoice(xml)
    pay = data["payment"]
    assert pay is not None
    # Account alone does NOT infer payment_form="Przelew"
    assert pay["form"] == ""
    assert pay["due_terms"] == []
    assert len(pay["bank_accounts"]) == 2
    assert pay["bank_accounts"][0]["number"] == "PL61109010140000071219812874"
    assert pay["bank_accounts"][0]["swift"] == "WBKPPLPP"
    assert pay["bank_accounts"][0]["own_bank_account"] == "1"
    assert pay["bank_accounts"][0]["bank_name"] == "Bank Pierwszy S.A."
    assert pay["bank_accounts"][0]["description"] == "Rachunek PLN"
    # Duplicate account number preserved in source order
    assert pay["bank_accounts"][1]["number"] == "PL61109010140000071219812874"
    assert pay["bank_accounts"][1]["bank_name"] == "Bank Drugi S.A."
    assert pay["bank_accounts"][1]["swift"] == ""
    assert len(pay["factor_accounts"]) == 1
    assert pay["factor_accounts"][0]["number"] == "PL27114020040000300201355387"
    assert pay["factor_accounts"][0]["own_bank_account"] == "2"


def test_parse_other_payment_method_and_paid_status() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<Zaplacono>1</Zaplacono>"
        "<DataZaplaty>2026-12-29</DataZaplaty>"
        "<PlatnoscInna>1</PlatnoscInna>"
        "<OpisPlatnosci>Kompensata wzajemnych należności</OpisPlatnosci>"
        "</Platnosc>"
    )
    data, _, _, _ = _parse_invoice(xml)
    pay = data["payment"]
    assert pay is not None
    assert pay["paid"] is True
    assert pay["paid_date"] == "2026-12-29"
    assert pay["partial_payments"] == []
    assert pay["form"] == ""
    assert pay["other_form"] is True
    assert pay["other_description"] == "Kompensata wzajemnych należności"


def test_parse_partial_payments_multiple_with_duplicates_and_methods() -> None:
    xml = _build_payment_xml(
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
        "<OpisPlatnosci>Potrącenie</OpisPlatnosci>"
        "</ZaplataCzesciowa>"
        "<ZaplataCzesciowa>"
        "<KwotaZaplatyCzesciowej>200.50</KwotaZaplatyCzesciowej>"
        "<DataZaplatyCzesciowej>2026-12-28</DataZaplatyCzesciowej>"
        "</ZaplataCzesciowa>"
        "</Platnosc>"
    )
    data, _, _, _ = _parse_invoice(xml)
    pay = data["payment"]
    assert pay is not None
    assert pay["paid"] is False
    assert pay["partial_marker"] == "1"
    assert pay["partial_marker_label"] == "Zapłacono w części"
    assert pay["partial_payments"] == [
        {
            "amount": "300.00",
            "date": "2026-12-20",
            "form": "Przelew",
            "other_form": False,
            "other_description": "",
        },
        {
            "amount": "300.00",
            "date": "2026-12-20",
            "form": "",
            "other_form": True,
            "other_description": "Potrącenie",
        },
        {
            "amount": "200.50",
            "date": "2026-12-28",
            "form": "",
            "other_form": False,
            "other_description": "",
        },
    ]


def test_parse_partial_payments_full_marker_2() -> None:
    xml = _build_payment_xml(
        "<Platnosc>"
        "<ZnacznikZaplatyCzesciowej>2</ZnacznikZaplatyCzesciowej>"
        "<ZaplataCzesciowa>"
        "<KwotaZaplatyCzesciowej>1230.00</KwotaZaplatyCzesciowej>"
        "<DataZaplatyCzesciowej>2026-12-30</DataZaplatyCzesciowej>"
        "</ZaplataCzesciowa>"
        "</Platnosc>"
    )
    data, _, _, _ = _parse_invoice(xml)
    pay = data["payment"]
    assert pay is not None
    assert pay["partial_marker"] == "2"
    assert pay["partial_marker_label"] == "Zapłacono w całości (płatności częściowe)"


def test_parse_xsd_max_cardinalities_accepted_and_exceeding_rejected() -> None:
    terms_100 = "".join(
        "<TerminPlatnosci><Termin>2027-01-15</Termin></TerminPlatnosci>"
        for _ in range(100)
    )
    accounts_100 = "".join(
        f"<RachunekBankowy><NrRB>PL0000000000000000000000{i:04d}</NrRB></RachunekBankowy>"
        for i in range(100)
    )
    factor_20 = "".join(
        f"<RachunekBankowyFaktora><NrRB>PL9900000000000000000000{i:04d}</NrRB></RachunekBankowyFaktora>"
        for i in range(20)
    )
    partial_100 = "<ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej>" + "".join(
        "<ZaplataCzesciowa><KwotaZaplatyCzesciowej>1.00</KwotaZaplatyCzesciowej>"
        "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej></ZaplataCzesciowa>"
        for _ in range(100)
    )
    data, _, _, _ = _parse_invoice(
        _build_payment_xml(
            f"<Platnosc>{partial_100}{terms_100}{accounts_100}{factor_20}</Platnosc>"
        )
    )
    pay = data["payment"]
    assert pay is not None
    assert len(pay["partial_payments"]) == 100
    assert len(pay["due_terms"]) == 100
    assert len(pay["bank_accounts"]) == 100
    assert len(pay["factor_accounts"]) == 20

    # Exceeding each XSD maxOccurs must fail cleanly
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(
            _build_payment_xml(
                f"<Platnosc>{terms_100}<TerminPlatnosci><Termin>2027-01-16</Termin></TerminPlatnosci></Platnosc>"
            )
        )
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(
            _build_payment_xml(
                f"<Platnosc>{accounts_100}<RachunekBankowy><NrRB>PL11</NrRB></RachunekBankowy></Platnosc>"
            )
        )
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(
            _build_payment_xml(
                f"<Platnosc>{factor_20}<RachunekBankowyFaktora><NrRB>PL22</NrRB></RachunekBankowyFaktora></Platnosc>"
            )
        )
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(
            _build_payment_xml(
                f"<Platnosc>{partial_100}<ZaplataCzesciowa><KwotaZaplatyCzesciowej>1.00</KwotaZaplatyCzesciowej>"
                "<DataZaplatyCzesciowej>2026-12-20</DataZaplatyCzesciowej></ZaplataCzesciowa></Platnosc>"
            )
        )


@pytest.mark.parametrize(
    "payment_xml",
    [
        # Out-of-scope elements
        "<Platnosc><Skonto><WarunkiSkonta>7 dni</WarunkiSkonta><WysokoscSkonta>2%</WysokoscSkonta></Skonto></Platnosc>",
        "<Platnosc><LinkDoPlatnosci>https://example.test/pay</LinkDoPlatnosci></Platnosc>",
        "<Platnosc><IPKSeF>ID-123</IPKSeF></Platnosc>",
        # Incomplete paid pair or invalid value
        "<Platnosc><Zaplacono>1</Zaplacono></Platnosc>",
        "<Platnosc><DataZaplaty>2026-12-30</DataZaplaty></Platnosc>",
        "<Platnosc><Zaplacono>2</Zaplacono><DataZaplaty>2026-12-30</DataZaplaty></Platnosc>",
        "<Platnosc><Zaplacono>1</Zaplacono><DataZaplaty>2026-99-99</DataZaplaty></Platnosc>",
        # Mixing paid with partial
        (
            "<Platnosc><Zaplacono>1</Zaplacono><DataZaplaty>2026-12-30</DataZaplaty>"
            "<ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej>"
            "<ZaplataCzesciowa><KwotaZaplatyCzesciowej>10.00</KwotaZaplatyCzesciowej>"
            "<DataZaplatyCzesciowej>2026-12-30</DataZaplatyCzesciowej></ZaplataCzesciowa></Platnosc>"
        ),
        # Partial marker without entries or entries without marker
        "<Platnosc><ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej></Platnosc>",
        "<Platnosc><ZaplataCzesciowa><KwotaZaplatyCzesciowej>10.00</KwotaZaplatyCzesciowej><DataZaplatyCzesciowej>2026-12-30</DataZaplatyCzesciowej></ZaplataCzesciowa></Platnosc>",
        "<Platnosc><ZnacznikZaplatyCzesciowej>3</ZnacznikZaplatyCzesciowej><ZaplataCzesciowa><KwotaZaplatyCzesciowej>10.00</KwotaZaplatyCzesciowej><DataZaplatyCzesciowej>2026-12-30</DataZaplatyCzesciowej></ZaplataCzesciowa></Platnosc>",
        # Partial payment missing required fields or invalid decimal
        "<Platnosc><ZnacznikZaplatyCzesciowej>1</ZnacznikZaplatyCzesciowej><ZaplataCzesciowa><KwotaZaplatyCzesciowej>abc</KwotaZaplatyCzesciowej><DataZaplatyCzesciowej>2026-12-30</DataZaplatyCzesciowej></ZaplataCzesciowa></Platnosc>",
        # Mixing FormaPlatnosci with PlatnoscInna
        "<Platnosc><FormaPlatnosci>6</FormaPlatnosci><PlatnoscInna>1</PlatnoscInna><OpisPlatnosci>Inna</OpisPlatnosci></Platnosc>",
        "<Platnosc><PlatnoscInna>1</PlatnoscInna></Platnosc>",
        "<Platnosc><OpisPlatnosci>Inna</OpisPlatnosci></Platnosc>",
        "<Platnosc><PlatnoscInna>2</PlatnoscInna><OpisPlatnosci>Inna</OpisPlatnosci></Platnosc>",
        # Repeated singleton FormaPlatnosci
        "<Platnosc><FormaPlatnosci>6</FormaPlatnosci><FormaPlatnosci>1</FormaPlatnosci></Platnosc>",
        # Wrong section order
        "<Platnosc><RachunekBankowy><NrRB>PL001</NrRB></RachunekBankowy><TerminPlatnosci><Termin>2027-01-10</Termin></TerminPlatnosci></Platnosc>",
        "<Platnosc><RachunekBankowyFaktora><NrRB>PL002</NrRB></RachunekBankowyFaktora><RachunekBankowy><NrRB>PL001</NrRB></RachunekBankowy></Platnosc>",
        # Invalid TerminOpis
        "<Platnosc><TerminPlatnosci><TerminOpis><Ilosc>abc</Ilosc><Jednostka>dni</Jednostka><ZdarzeniePoczatkowe>od wystawienia</ZdarzeniePoczatkowe></TerminOpis></TerminPlatnosci></Platnosc>",
        "<Platnosc><TerminPlatnosci><TerminOpis><Ilosc>14</Ilosc><Jednostka>dni</Jednostka></TerminOpis></TerminPlatnosci></Platnosc>",
        # Invalid bank account (missing NrRB, invalid RachunekWlasnyBanku, wrong order)
        "<Platnosc><RachunekBankowy><NazwaBanku>Bank</NazwaBanku></RachunekBankowy></Platnosc>",
        "<Platnosc><RachunekBankowy><NrRB>PL001</NrRB><RachunekWlasnyBanku>9</RachunekWlasnyBanku></RachunekBankowy></Platnosc>",
        "<Platnosc><RachunekBankowy><NazwaBanku>Bank</NazwaBanku><NrRB>PL001</NrRB></RachunekBankowy></Platnosc>",
        # Repeated Platnosc
        "<Platnosc><FormaPlatnosci>1</FormaPlatnosci></Platnosc><Platnosc><FormaPlatnosci>6</FormaPlatnosci></Platnosc>",
    ],
)
def test_parse_rejects_invalid_or_out_of_scope_payment_structures(payment_xml: str) -> None:
    with pytest.raises(UnsupportedDocumentError):
        _parse_invoice(_build_payment_xml(payment_xml))
