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
    """Stands in for AtomicWriter, remembering every batch and the key it was written to.

    `write_atomic` derives the object key from the run id, so the stub does the same — a stub that
    invents a unique key per call would hide the overwrite bug this test exists to catch.
    """

    def __init__(self):
        self.batches = []
        self.keys = []

    def write_atomic(self, source, records, run_id=None, target_bronze_key=None):
        rows = list(records)
        self.batches.append(len(rows))
        key = target_bronze_key or "%s/part_%s.jsonl.gz" % (source, run_id)
        self.keys.append(key)
        return {
            "records_count": len(rows),
            "bronze_key": key,
            "bronze_s3_uri": "s3://bronze/" + key,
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
    def _run(self, crawler, batch_size, expect_error=False):
        """Run inside the patch block — returning from inside `with` ends the patch too early."""
        writer, state = RecordingWriter(), RecordingState()
        crawler.writer = writer
        crawler.state_manager = state
        crawler.raw_capture = type("R", (), {"capture": lambda self, **k: None})()
        result = None
        with patch.dict("os.environ", {"LAKEHOUSE_BRONZE_BATCH_RECORDS": str(batch_size)}), \
             patch("src.crawlers.base_crawler.append_failure_event", lambda *a, **k: None):
            if expect_error:
                with self.assertRaises(CrawlerSourceError):
                    crawler.run(mode="incremental", max_pages=1)
            else:
                result = crawler.run(mode="incremental", max_pages=1)
        return result, writer, state

    def test_records_before_the_block_are_written(self):
        _, writer, state = self._run(FakeCrawler(count=30, fail_at=14), batch_size=5,
                                     expect_error=True)

        written = sum(writer.batches)
        self.assertEqual(written, 14, "the 14 pages fetched before the 403 must reach Bronze")
        self.assertEqual(len(state.objects), len(writer.batches),
                         "every written batch needs a manifest row, or Silver never reads it")

    def test_a_clean_run_writes_everything(self):
        result, writer, state = self._run(FakeCrawler(count=30), batch_size=5)
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(sum(writer.batches), 30)
        self.assertEqual(result["records_ingested"], 30)

    def test_batching_off_keeps_the_old_single_write(self):
        result, writer, state = self._run(FakeCrawler(count=10), batch_size=0)
        self.assertEqual(len(writer.batches), 1, "0 disables batching")
        self.assertEqual(result["records_ingested"], 10)

    def test_no_batch_overwrites_another(self):
        """The regression that shipped on 08/12: every batch reused the run id as its object key.

        `write_atomic` builds the key from the run id, so all batches landed on one path and each
        overwrote the last. The night reported 204 records while Bronze held 44.
        """
        result, writer, state = self._run(FakeCrawler(count=30), batch_size=5)

        self.assertEqual(len(writer.keys), 6, "30 records at 5 per batch = 6 objects")
        self.assertEqual(len(set(writer.keys)), 6,
                         "duplicate keys mean each batch overwrote the previous one")
        self.assertEqual(result["records_ingested"], sum(writer.batches))

    def test_manifest_keys_are_the_keys_actually_written(self):
        _, writer, state = self._run(FakeCrawler(count=30), batch_size=5)

        self.assertEqual(len(state.objects), len(writer.keys),
                         "Silver reads by manifest; a missing row orphans the object")
        self.assertEqual(sorted(o["object_key"] for o in state.objects), sorted(writer.keys))


if __name__ == "__main__":
    unittest.main()
