"""BUG-001 (Voice AI Bugs, High, Security): SSRF via user-supplied sheet_url.

Any authenticated user (even the low-privileged `agent`) could make the backend
GET an arbitrary URL -- `GET /calls/sheet-status?sheet_url=http://127.0.0.1:8000/docs`
returned the internal page as 32 parsed rows -- because normalize_sheet_url()
accepted any http(s) URL and get_csv_url() returned it verbatim to requests.get()
(redirects followed). Only Google Sheets links / bare IDs may be fetched now.
"""

import unittest
from unittest.mock import MagicMock, patch

from fastapi import HTTPException

from app.api.call import run_sheet, sheet_status
from app.schemas.call import SheetCallRequest
from app.services import google_sheets_service as sheets

EVIL_URLS = [
    "http://127.0.0.1:8000/docs",  # the audit's live repro
    "http://127.0.0.1:8000/this-path-does-not-exist",
    "https://127.0.0.1/",
    "http://localhost/admin",
    "http://169.254.169.254/latest/meta-data/",  # cloud metadata
    "https://169.254.169.254/latest/meta-data/iam/security-credentials/",
    "http://10.0.0.5:8080/internal",
    "https://[::1]/",
    "file:///etc/passwd",
    "ftp://docs.google.com/spreadsheets/d/abc",
    "https://evil.example/spreadsheets/d/abc123",
    "https://docs.google.com.evil.example/spreadsheets/d/abc123",  # look-alike host
    "https://docs.google.com@evil.example/spreadsheets/d/abc123",  # userinfo trick
    "https://evil.example@docs.google.com/spreadsheets/d/abc123",  # userinfo on the real host
    "http://docs.google.com/spreadsheets/d/abc123/edit",  # plain http
    "https://docs.google.com:8443/spreadsheets/d/abc123/edit",  # other port
    "https://docs.google.com/some/other/path",  # not a spreadsheet
    "//docs.google.com/spreadsheets/d/abc123",  # scheme-relative
    "",
    "   ",
]


class SheetUrlValidationTests(unittest.TestCase):
    def test_every_evil_url_is_rejected_before_any_request(self):
        for url in EVIL_URLS:
            with self.subTest(url=url), patch.object(sheets.requests, "get") as get:
                with self.assertRaises(sheets.InvalidSheetUrlError):
                    sheets.get_csv_url(url)
                with self.assertRaises(sheets.InvalidSheetUrlError):
                    sheets.normalize_sheet_url(url)
                get.assert_not_called()

    def test_read_sheet_data_never_fetches_a_rejected_url(self):
        for url in EVIL_URLS[:6]:
            with self.subTest(url=url), patch.object(sheets.requests, "get") as get:
                with self.assertRaises(sheets.InvalidSheetUrlError):
                    sheets.read_sheet_data(url, tenant_id=1)
                get.assert_not_called()

    def test_real_google_sheet_links_and_bare_ids_still_work(self):
        cases = {
            "1AbC_dEf-123": "1AbC_dEf-123",
            "https://docs.google.com/spreadsheets/d/1AbC_dEf-123/edit#gid=0": "1AbC_dEf-123",
            "https://docs.google.com/spreadsheets/d/1AbC_dEf-123": "1AbC_dEf-123",
            "  https://docs.google.com/spreadsheets/d/1AbC_dEf-123/edit?usp=sharing  ": "1AbC_dEf-123",
            "https://DOCS.GOOGLE.COM/spreadsheets/d/1AbC_dEf-123/edit": "1AbC_dEf-123",
        }
        for url, spreadsheet_id in cases.items():
            with self.subTest(url=url):
                self.assertEqual(spreadsheet_id, sheets.extract_spreadsheet_id(url))
                self.assertEqual(
                    f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/export?format=csv",
                    sheets.get_csv_url(url),
                )

    def test_the_csv_url_is_rebuilt_from_the_id_not_taken_from_the_input(self):
        for url in (
            "https://docs.google.com/spreadsheets/d/abc123/edit?next=http://127.0.0.1/",
            "https://docs.google.com/spreadsheets/d/abc123/../../../etc",  # anything after the ID is ignored
        ):
            with self.subTest(url=url):
                self.assertEqual("https://docs.google.com/spreadsheets/d/abc123/export?format=csv", sheets.get_csv_url(url))


class RedirectHandlingTests(unittest.TestCase):
    @staticmethod
    def _response(status, location=None):
        response = MagicMock()
        response.status_code = status
        response.headers = {"Location": location} if location else {}
        return response

    def test_redirect_to_an_internal_host_is_refused(self):
        hops = [self._response(302, "http://169.254.169.254/latest/meta-data/")]
        with patch.object(sheets.requests, "get", side_effect=hops) as get:
            with self.assertRaises(RuntimeError):
                sheets._download_public_csv("https://docs.google.com/spreadsheets/d/abc/export?format=csv")
        self.assertEqual(1, get.call_count, "the internal URL must never be requested")
        self.assertFalse(get.call_args.kwargs.get("allow_redirects", True), "redirects are followed by hand")

    def test_redirect_to_google_download_hosts_is_followed(self):
        final = self._response(200)
        hops = [self._response(307, "https://doc-0c-8k-sheets.googleusercontent.com/export/abc?format=csv"), final]
        with patch.object(sheets.requests, "get", side_effect=hops) as get:
            result = sheets._download_public_csv("https://docs.google.com/spreadsheets/d/abc/export?format=csv")
        self.assertIs(final, result)
        self.assertEqual(2, get.call_count)

    def test_redirect_to_a_look_alike_google_host_is_refused(self):
        for target in (
            "https://evil-google.com/x",
            "https://google.com.evil.example/x",
            "https://googleusercontent.com.evil.example/x",
            "http://docs.google.com/x",
        ):
            with self.subTest(target=target), patch.object(sheets.requests, "get", side_effect=[self._response(302, target)]):
                with self.assertRaises(RuntimeError):
                    sheets._download_public_csv("https://docs.google.com/spreadsheets/d/abc/export?format=csv")

    def test_redirect_loops_are_bounded(self):
        loop = [self._response(302, "https://docs.google.com/spreadsheets/d/abc/export?format=csv")] * 20
        with patch.object(sheets.requests, "get", side_effect=loop) as get:
            with self.assertRaises(RuntimeError):
                sheets._download_public_csv("https://docs.google.com/spreadsheets/d/abc/export?format=csv")
        self.assertLessEqual(get.call_count, 6)


class SheetEndpointTests(unittest.TestCase):
    def test_sheet_status_returns_400_and_makes_no_outbound_request(self):
        for url in ("http://127.0.0.1:8000/docs", "http://169.254.169.254/latest/meta-data/"):
            with self.subTest(url=url), patch.object(sheets.requests, "get") as get:
                with self.assertRaises(HTTPException) as raised:
                    sheet_status(url, user={"tenant_id": 1})
                self.assertEqual(400, raised.exception.status_code)
                self.assertIn("Google Sheets link", raised.exception.detail)
                get.assert_not_called()

    def test_run_sheet_rejects_it_the_same_way(self):
        db = MagicMock()
        with patch("app.api.call.campaign_service.get_campaign_by_id", return_value={"id": 1}), \
             patch.object(sheets.requests, "get") as get:
            with self.assertRaises(HTTPException) as raised:
                run_sheet(
                    SheetCallRequest(campaign_id=1, sheet_url="http://127.0.0.1:8000/docs"),
                    admin={"tenant_id": 1}, db=db,
                )
        self.assertEqual(400, raised.exception.status_code)
        get.assert_not_called()

    def test_a_valid_sheet_link_is_still_read(self):
        rows = [{"row_number": 2, "name": "A", "phone": "9384283226", "language": "english", "status": ""}]
        with patch.object(sheets, "read_sheet_data", return_value=rows):
            result = sheet_status("https://docs.google.com/spreadsheets/d/abc123/edit", user={"tenant_id": 1})
        self.assertEqual("9384283226", result["rows"][0]["phone"])


if __name__ == "__main__":
    unittest.main()
