"""XML request builders for Tally.

Tally's HTTP gateway takes an ``ENVELOPE`` XML document and returns XML.  We
build requests using lxml so that proper escaping happens automatically — no
hand-rolled string templating.
"""

from __future__ import annotations

from lxml import etree


def _envelope(header: dict[str, str], body: etree._Element) -> bytes:
    env = etree.Element("ENVELOPE")
    hdr = etree.SubElement(env, "HEADER")
    for tag, text in header.items():
        el = etree.SubElement(hdr, tag)
        el.text = text
    env.append(body)
    return etree.tostring(env, xml_declaration=True, encoding="UTF-8")


def current_company_request() -> bytes:
    body = etree.fromstring(
        b"<BODY><DESC><STATICVARIABLES>"
        b"<SVCURRENTCOMPANY></SVCURRENTCOMPANY>"
        b"</STATICVARIABLES></DESC></BODY>"
    )
    return _envelope(
        {"VERSION": "1", "TALLYREQUEST": "Export", "TYPE": "Function",
         "ID": "$$CurrentCompany"},
        body,
    )


def list_ledgers_request(company: str | None = None) -> bytes:
    body = etree.fromstring(
        b"<BODY><DESC><STATICVARIABLES>"
        b"<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>"
        b"</STATICVARIABLES></DESC></BODY>"
    )
    if company:
        sv = body.find("./DESC/STATICVARIABLES")
        el = etree.SubElement(sv, "SVCURRENTCOMPANY")
        el.text = company
    return _envelope(
        {"VERSION": "1", "TALLYREQUEST": "Export", "TYPE": "Collection",
         "ID": "List of Ledgers"},
        body,
    )


def trial_balance_request(from_date: str, to_date: str, company: str | None = None) -> bytes:
    """Dates in ``YYYYMMDD`` format (Tally's preferred)."""
    sv = (
        b"<STATICVARIABLES>"
        b"<SVFROMDATE>" + from_date.encode() + b"</SVFROMDATE>"
        b"<SVTODATE>" + to_date.encode() + b"</SVTODATE>"
        b"<SVEXPORTFORMAT>$$SysName:XML</SVEXPORTFORMAT>"
    )
    if company:
        sv += b"<SVCURRENTCOMPANY>" + company.encode() + b"</SVCURRENTCOMPANY>"
    sv += b"</STATICVARIABLES>"
    body = etree.fromstring(b"<BODY><DESC>" + sv + b"</DESC></BODY>")
    return _envelope(
        {"VERSION": "1", "TALLYREQUEST": "Export", "TYPE": "Report",
         "ID": "Trial Balance"},
        body,
    )


def post_voucher_request(voucher_xml: bytes, company: str | None = None) -> bytes:
    """Wrap a pre-built <VOUCHER> fragment into an import envelope."""
    body_xml = b"<BODY><DESC>"
    if company:
        body_xml += (
            b"<STATICVARIABLES><SVCURRENTCOMPANY>"
            + company.encode()
            + b"</SVCURRENTCOMPANY></STATICVARIABLES>"
        )
    body_xml += b"</DESC><DATA><TALLYMESSAGE>" + voucher_xml + b"</TALLYMESSAGE></DATA></BODY>"
    body = etree.fromstring(body_xml)
    return _envelope(
        {"VERSION": "1", "TALLYREQUEST": "Import", "TYPE": "Data",
         "ID": "All Masters"},
        body,
    )
