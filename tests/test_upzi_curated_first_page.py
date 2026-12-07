"""Upzi's page 1 is a curated block, so an empty page must not end the incremental window.

Measured 07/12/2026: page 1 returned 16 cards and none newer than the watermark, page 2 returned 50
and still held postings. The crawler stopped at page 2 and reported SUCCESS, so the night's new jobs
never reached Bronze.

The other half of the rule matters just as much: `run()` refuses an empty result unless the crawler
confirms the source is genuinely quiet, so a night with nothing new must still set that flag — once,
after the whole window.
"""
import unittest
from unittest.mock import patch

from src.crawlers.upzi_crawler import UpziCrawler


def card(job_id, approved, title="Developer"):
    return {
        "job_id": job_id, "approved_iso": approved, "posted_iso": approved,
        "job_title": title, "company_name": "Công ty", "salary": "",
        "job_location": "Hà Nội", "job_url": "https://upzi.vn/jobs/%s" % job_id,
        "deadline_iso": "", "industries": [], "company_id": "", "company_url": "",
        "company_logo": "", "location_structured": "", "skills": "",
        "employment_type": "",
    }


CURATED_FIRST_PAGE = {
    1: [card("900", "2025-01-05"), card("901", "2024-09-11")],   # curated block, all old
    2: [card("1900", "2026-12-07"), card("1901", "2026-12-07")],
    3: [],
}
ALL_OLD = {1: [card("900", "2025-01-05")], 2: [card("901", "2024-09-11")], 3: []}


class TestUpziCuratedFirstPage(unittest.TestCase):
    def setUp(self):
        self.crawler = UpziCrawler()

    def _run(self, listing, pages=3):
        def fake_request(url, *args, **kwargs):
            return "page:%d" % (int(url.split("page=")[-1]) if "page=" in url else 1)

        def fake_parse(_self, html):
            page = int(html.split(":")[1])
            return {"jobs": [{"id": c["job_id"]} for c in listing[page]],
                    "pagination": {"total": 260}, "total": 260}

        def fake_normalize(_self, item):
            for cards in listing.values():
                for c in cards:
                    if c["job_id"] == item["id"]:
                        return dict(c)
            raise AssertionError("unknown card")

        self.crawler._make_request = fake_request
        with patch.object(UpziCrawler, "_parse_listing_page", fake_parse), \
             patch.object(UpziCrawler, "_normalize_job_card", fake_normalize), \
             patch.object(UpziCrawler, "heartbeat", lambda self: None), \
             patch.object(UpziCrawler, "_parse_job_detail_raw",
                          lambda self, html, c: {"job_id": c["job_id"]}), \
             patch("src.crawlers.upzi_crawler.incremental_scan_pages",
                   lambda mode, max_pages, source: pages), \
             patch("src.crawlers.upzi_crawler.time.sleep", lambda *_: None):
            return list(self.crawler.fetch_jobs(
                mode="incremental", max_pages=pages,
                watermark_ts="2026-12-06T00:00:00Z", last_record_id="899"))

    def test_scans_past_a_stale_first_page(self):
        jobs = self._run(CURATED_FIRST_PAGE)
        self.assertEqual([j["job_id"] for j in jobs], ["1900", "1901"],
                         "page 2 holds the only fresh postings")

    def test_a_quiet_night_is_still_confirmed_to_run(self):
        jobs = self._run(ALL_OLD)
        self.assertEqual(jobs, [])
        self.assertTrue(self.crawler._empty_result_confirmed,
                        "run() raises on an empty result unless the source confirms it")


if __name__ == "__main__":
    unittest.main()
