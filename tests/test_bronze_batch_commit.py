"""A crawl cut short must keep the records it already fetched.

Measured on TopCV 08/12/2026: 14 detail pages parsed, HTTP 403 on the 15th raised inside the record
generator, the temp file was discarded and the run committed `records_ingested=0`. The pages were
fetched and paid for; only the write was missing.

`LAKEHOUSE_BRONZE_BATCH_RECORDS=20` makes the writer commit while the crawl runs, and the failure
path flushes whatever is still buffered before re-raising. This test fails the crawl mid-way and
asserts the fetched records survived.
"""
import unittest
from unittest.mock import patch

from src.crawlers.base_crawler import BaseCrawler, CrawlerSourceError


class FakeCrawler(BaseCrawler):
    """Minimal crawler: yields `count` jobs, then raises if `fail_at` is reached."""

    def _make_request(self, url, *args, **kwargs):  # must exist before super().__init__
        return "<html/>"

    def __init__(self, count=30, fail_at=None):
        super().__init__(source_name="fake")
        self.count = count
        self.fail_at = fail_at

    def fetch_jobs(self, mode="incremental", max_pages=1, watermark_ts=None, last_record_id=None):
        for index in range(self.count):
            if self.fail_at is not None and index == self.fail_at:
                raise CrawlerSourceError("fake request returned HTTP 403")
            yield {"job_id": "job-%03d" % index, "job_title": "Developer %d" % index}


class RecordingWriter:
    """Stands in for AtomicWriter, remembering every batch it was handed."""

    def __init__(self):
        self.batches = []

    def write_atomic(self, source, records, run_id=None, target_bronze_key=None):
        rows = list(records)
        self.batches.append(len(rows))
        return {
            "records_count": len(rows),
            "bronze_key": "fake/key-%d.jsonl.gz" % len(self.batches),
            "bronze_s3_uri": "s3://bronze/fake/key-%d" % len(self.batches),
            "compressed_size_bytes": 100,
            "file_checksum_sha256": "0" * 64,
        }


class RecordingState:
    def __init__(self):
        self.objects = []
        self.success = None

    def acquire_run_lock(self, source_name, run_id=None, mode=None):
        return run_id

    def heartbeat(self, run_id=None):
        return None

    def get_watermark(self, source_name):
        return {"last_watermark_ts": None, "last_record_id": None}

    def register_ingestion_object(self, **kwargs):
        self.objects.append(kwargs)

    def commit_success(self, **kwargs):
        self.success = kwargs

    def mark_failure(self, *args, **kwargs):
        return None


class TestBatchCommitKeepsPartialCrawl(unittest.TestCase):
    def _run(self, crawler, batch_size):
        writer, state = RecordingWriter(), RecordingState()
        crawler.writer = writer
        crawler.state_manager = state
        crawler.raw_capture = type("R", (), {"capture": lambda self, **k: None})()
        with patch.dict("os.environ", {"LAKEHOUSE_BRONZE_BATCH_RECORDS": str(batch_size)}), \
             patch("src.crawlers.base_crawler.append_failure_event", lambda **k: None):
            return crawler, writer, state

    def test_records_before_the_block_are_written(self):
        crawler, writer, state = self._run(FakeCrawler(count=30, fail_at=14), batch_size=5)
        with self.assertRaises(CrawlerSourceError):
            crawler.run(mode="incremental", max_pages=1)

        written = sum(writer.batches)
        self.assertEqual(written, 14, "the 14 pages fetched before the 403 must reach Bronze")
        self.assertEqual(len(state.objects), len(writer.batches),
                         "every written batch needs a manifest row, or Silver never reads it")

    def test_a_clean_run_writes_everything(self):
        crawler, writer, state = self._run(FakeCrawler(count=30), batch_size=5)
        result = crawler.run(mode="incremental", max_pages=1)
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(sum(writer.batches), 30)
        self.assertEqual(result["records_ingested"], 30)

    def test_batching_off_keeps_the_old_single_write(self):
        crawler, writer, state = self._run(FakeCrawler(count=10), batch_size=0)
        result = crawler.run(mode="incremental", max_pages=1)
        self.assertEqual(len(writer.batches), 1, "0 disables batching")
        self.assertEqual(result["records_ingested"], 10)


if __name__ == "__main__":
    unittest.main()
