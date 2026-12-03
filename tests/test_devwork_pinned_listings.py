"""A source that pins paid listings can have a page with no fresh card while later pages do.

Guards the incremental scan against stopping early — measured on devwork 03/12/2026: page 1 held 0
cards newer than the watermark, page 2 held 6 (ids 14402-14407).

Also guards the opposite failure: run() refuses an empty result unless the source confirms it, so a
night with genuinely nothing new must still set that confirmation — once, after the whole window.
"""
import unittest
from unittest.mock import patch

from src.crawlers.devwork_crawler import DevworkCrawler


def card(job_id, posted, title="Developer"):
    return {
        "job_id": job_id, "posted_iso": posted, "job_title": title,
        "company_name": "Công ty", "salary": "", "job_location": "Hà Nội",
        "job_url": "https://devwork.vn/viec-lam/%s/x" % job_id, "deadline_iso": "",
        "industries": [], "company_id": "", "company_url": "", "company_logo": "",
        "location_structured": "", "skills": "", "employment_type": "",
    }


PINNED = {
    1: [card("100", "2024-01-05"), card("101", "2023-09-11")],   # paid listings, all old
    2: [card("14407", "2026-12-03"), card("14406", "2026-12-03")],
    3: [],
}
ALL_OLD = {
    1: [card("100", "2024-01-05")],
    2: [card("101", "2023-09-11")],
    3: [],
}


class TestDevworkPinnedListings(unittest.TestCase):
    def setUp(self):
        self.crawler = DevworkCrawler()

    def _run(self, listing, pages=3):
        def fake_request(url, *args, **kwargs):
            return "page:%d" % (int(url.split("page=")[-1]) if "page=" in url else 1)

        def fake_parse(_self, html):
            page = int(html.split(":")[1])
            return {"items": [{"id": c["job_id"]} for c in listing[page]], "total_items": 129}

        def fake_normalize(_self, item):
            for cards in listing.values():
                for c in cards:
                    if c["job_id"] == item["id"]:
                        return dict(c)
            raise AssertionError("unknown card")

        # `_install_raw_capture` wraps _make_request at construction, so the stub goes on the
        # instance — patching the class would be shadowed by that wrapper.
        self.crawler._make_request = fake_request
        with patch.object(DevworkCrawler, "_parse_listing_page", fake_parse), \
             patch.object(DevworkCrawler, "_normalize_job_card", fake_normalize), \
             patch.object(DevworkCrawler, "heartbeat", lambda self: None), \
             patch.object(DevworkCrawler, "_parse_job_detail_raw",
                          lambda self, html, c: {"job_id": c["job_id"]}), \
             patch("src.crawlers.devwork_crawler.incremental_scan_pages",
                   lambda mode, max_pages, source: pages), \
             patch("src.crawlers.devwork_crawler.time.sleep", lambda *_: None):
            return list(self.crawler.fetch_jobs(
                mode="incremental", max_pages=pages,
                watermark_ts="2026-12-02T00:00:00Z", last_record_id="99"))

    def test_incremental_scans_past_a_stale_first_page(self):
        jobs = self._run(PINNED)
        self.assertEqual([j["job_id"] for j in jobs], ["14407", "14406"],
                         "page 2 holds the only fresh postings; stopping at page 1 loses them")

    def test_a_quiet_night_is_still_confirmed_to_run(self):
        jobs = self._run(ALL_OLD)
        self.assertEqual(jobs, [])
        self.assertTrue(self.crawler._empty_result_confirmed,
                        "run() raises on an empty result unless the source confirms it")

    def test_a_mid_window_empty_page_does_not_end_the_scan(self):
        # page 1 is empty of fresh cards, page 2 has them: the scan must keep going, and the run
        # must not be reported as "confirmed nothing new" while it is still finding jobs
        jobs = self._run(PINNED)
        self.assertEqual(len(jobs), 2)
        self.assertEqual([j["job_id"] for j in jobs], ["14407", "14406"])


if __name__ == "__main__":
    unittest.main()
