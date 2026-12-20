"""A blocked retry must not take a published Gold release offline.

The Gold release id is derived deterministically from the snapshot date and the
Silver release id. Re-running the DAG for an unchanged Silver release therefore
recomputes the very release that is already serving traffic; when DQ-24 fails on
the second pass, the retry used to overwrite that release's control rows and every
web endpoint gated on them returned 503 while the data itself was intact.
"""

from __future__ import annotations

import unittest
from unittest.mock import MagicMock, patch

from src.gold import release_controller
from src.gold.data_quality import run_checks, summarize
from src.gold.pipeline import build_bundle


CUTOFF = "2026-12-19T04:45:15+07:00"


class _Bundle:
    gold_release_id = "gold_20261219_release_x"
    silver_release_id = "release_x"
    snapshot_date = "2026-12-19"
    cutoff_at = CUTOFF
    manifest_fingerprint = "f" * 64
    taxonomy_versions: dict[str, str] = {}
    evidence_window_days = 30
    row_counts = staticmethod(lambda: {})


class _Cursor:
    def __init__(self, existing):
        self.existing = existing
        self.executed: list[tuple[str, tuple]] = []

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, statement, params=None):
        self.executed.append((statement, params or ()))

    def fetchone(self):
        return self.existing


class _Connection:
    def __init__(self, existing):
        self.cursor_instance = _Cursor(existing)
        self.committed = 0
        self.rolled_back = 0

    def cursor(self):
        return self.cursor_instance

    def commit(self):
        self.committed += 1

    def rollback(self):
        self.rolled_back += 1


class TestRecordLoadRunKeepsServedRelease(unittest.TestCase):
    def test_failed_retry_does_not_overwrite_success(self):
        connection = _Connection(("SUCCESS",))
        release_controller.record_load_run(
            connection, _Bundle(), "FAILED", {}, CUTOFF, error_message="blocked by DQ-24"
        )
        self.assertEqual(connection.committed, 0)
        self.assertFalse(any("INSERT INTO gold_control.load_run" in sql
                             for sql, _ in connection.cursor_instance.executed))

    def test_running_marker_does_not_overwrite_success(self):
        connection = _Connection(("SUCCESS",))
        release_controller.record_load_run(connection, _Bundle(), "RUNNING", {}, CUTOFF,
                                           finished=False)
        self.assertEqual(connection.committed, 0)

    def test_a_new_release_is_recorded_normally(self):
        connection = _Connection(None)
        release_controller.record_load_run(connection, _Bundle(), "RUNNING", {}, CUTOFF,
                                           finished=False)
        self.assertEqual(connection.committed, 1)


class TestDq24ReadsSealedVerdict(unittest.TestCase):
    def _bundle(self, verdict):
        entities = [{
            "unified_job_id": "uj_a", "canonical_title": "Backend Engineer",
            "canonical_company": "acme", "canonical_location": "Hồ Chí Minh",
            "canonical_salary_min_vnd": 1000, "canonical_salary_max_vnd": 2000,
            "entity_status": "NEW", "canonical_description": "d", "is_duplicate": False,
            "platforms": ["topcv"], "source_job_ids": ["1"],
        }]
        links = [{
            "observation_id": "obs_a1", "unified_job_id": "uj_a", "platform": "topcv",
            "source_job_id": "1", "matched_at": "2026-11-20T00:30:00Z",
            "match_method": "EXACT", "match_score": 1.0, "is_primary": True,
        }]
        observations = [{
            "observation_id": "obs_a1", "platform": "topcv", "source_job_id": "1",
            "observed_at": "2026-11-20T00:30:00Z", "unified_job_id": "uj_a",
            "canonical_title": "Backend Engineer", "canonical_company": "acme",
            "city": "Hồ Chí Minh", "job_domain": "E-commerce", "skills": ["sql"],
            "accepted_for_gold": True,
        }]
        # registry moved on after the seal: every field differs now
        registry = [dict(entities[0], canonical_title="Moved On",
                         entity_status="UPDATED", canonical_job_level="Senior",
                         canonical_work_mode="Hybrid")]
        return build_bundle(entities=entities, links=links, observations=observations,
                            registry_entities=registry, cutoff_at=CUTOFF,
                            silver_release_id="release_x", manifest_fingerprint="f" * 64,
                            release=None)

    def test_moved_registry_does_not_block_when_verdict_is_clean(self):
        bundle = self._bundle({"checked": 1, "divergent": 0, "description_only": 0,
                               "missing_in_registry": 0, "sample": []})
        bundle.registry_divergence = {"checked": 1, "divergent": 0, "description_only": 0,
                                      "missing_in_registry": 0, "sample": []}
        results = {row["check_code"]: row for row in run_checks(bundle)}
        self.assertTrue(results["DQ-24"]["passed"])
        self.assertEqual(str(results["DQ-24"]["actual"]), "0")

    def test_verdict_with_divergence_still_blocks(self):
        bundle = self._bundle(None)
        bundle.registry_divergence = {"checked": 1, "divergent": 1, "description_only": 0,
                                      "missing_in_registry": 0, "sample": ["uj_a"]}
        results = {row["check_code"]: row for row in run_checks(bundle)}
        self.assertFalse(results["DQ-24"]["passed"])
        self.assertEqual(str(results["DQ-24"]["actual"]), "1")

    def test_without_verdict_behaves_as_before(self):
        bundle = self._bundle(None)
        bundle.registry_divergence = None
        results = {row["check_code"]: row for row in run_checks(bundle)}
        self.assertFalse(results["DQ-24"]["passed"])
