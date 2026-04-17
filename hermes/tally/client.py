"""HTTP/XML client for Tally Prime / Tally ERP 9 gateway."""

from __future__ import annotations

import logging
from typing import Optional

import requests
from lxml import etree
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from . import schemas

log = logging.getLogger(__name__)


class TallyError(RuntimeError):
    """Raised for any error talking to the Tally gateway."""


class TallyClient:
    def __init__(self, host: str = "127.0.0.1", port: int = 9000, timeout: int = 30) -> None:
        self.base_url = f"http://{host}:{port}/"
        self.timeout = timeout

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout)),
        reraise=True,
    )
    def _post(self, payload: bytes) -> bytes:
        try:
            resp = requests.post(
                self.base_url,
                data=payload,
                headers={"Content-Type": "text/xml; charset=UTF-8"},
                timeout=self.timeout,
            )
        except requests.ConnectionError as exc:
            raise TallyError(
                f"Cannot connect to Tally at {self.base_url}. "
                "Is Tally Prime running and configured as Client/Server on this port?"
            ) from exc
        if resp.status_code != 200:
            raise TallyError(f"Tally returned HTTP {resp.status_code}: {resp.text[:200]}")
        if not resp.content:
            raise TallyError("Tally returned an empty response. Is a company open?")
        return resp.content

    def ping(self) -> bool:
        """Return True if the gateway answers. Never raises."""
        try:
            self._post(schemas.current_company_request())
            return True
        except TallyError:
            return False

    def current_company(self) -> Optional[str]:
        data = self._post(schemas.current_company_request())
        root = etree.fromstring(data)
        node = root.find(".//CURRENTCOMPANY")
        if node is None or not (node.text or "").strip():
            return None
        return node.text.strip()

    def list_ledgers(self, company: Optional[str] = None) -> list[str]:
        data = self._post(schemas.list_ledgers_request(company))
        root = etree.fromstring(data)
        return [el.get("NAME", "").strip() for el in root.iter("LEDGER") if el.get("NAME")]

    def trial_balance(self, from_date: str, to_date: str, company: Optional[str] = None) -> bytes:
        return self._post(schemas.trial_balance_request(from_date, to_date, company))

    def post_voucher(self, voucher_xml: bytes, company: Optional[str] = None) -> dict:
        data = self._post(schemas.post_voucher_request(voucher_xml, company))
        root = etree.fromstring(data)
        created = int((root.findtext(".//CREATED") or "0").strip() or 0)
        errors = int((root.findtext(".//ERRORS") or "0").strip() or 0)
        if errors:
            msg = (root.findtext(".//LINEERROR") or "Unknown Tally import error").strip()
            raise TallyError(f"Tally rejected voucher: {msg}")
        return {"created": created, "errors": errors}
