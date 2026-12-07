import abc
import re
import json
import os
import uuid
import inspect
from datetime import datetime
from typing import Dict, Any, Optional, Iterable

from src.storage.state_manager import StateManager
from src.storage.atomic_writer import AtomicWriter
from src.storage.metadata_envelope import MetadataEnvelope
from src.storage.raw_capture import RawCapture
from src.utils.operational import append_failure_event, classify_failure


class CrawlerSourceError(RuntimeError):
    """A source request or parser failure that must fail the ingestion run."""




def element_text(element) -> str:
    """Text of one element with child-node boundaries kept as spaces.

    `get_text(strip=True)` concatenates sibling nodes with no separator, which is how
    "trợ lý dự án" + "công nghệ thông tin" became "dự áncông nghệ" and "thực tập sinh" +
    "qc (travel tech)" became "sinhqc". The separator must be an explicit space.
    """
    if element is None:
        return ""
    text = element.get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def incremental_scan_pages(mode: str, max_pages: int, source_name: str = "source") -> int:
    """How many listing pages an incremental run may examine.

    The old crawlers stopped at the first card that matched the last-seen job id or was older
    than the date watermark. That assumes the listing is ordered newest-first, which is false on
    sites that sort by relevance or push paid listings to the top: the boundary card sat near the
    top, the crawl stopped on page 1, and every job posted that day was skipped while the run
    still reported SUCCESS. Scanning a small window instead keeps the cost bounded and the miss
    impossible. Override with LAKEHOUSE_INCREMENTAL_SCAN_PAGES.
    """
    if mode != "incremental":
        return max(1, max_pages)
    window = int(os.getenv("LAKEHOUSE_INCREMENTAL_SCAN_PAGES", "2"))
    return max(1, min(max_pages, window))



def require_listing_data(
    source: str,
    item_count: int,
    *,
    reported_total: Optional[int] = None,
    total_known: bool = False,
) -> None:
    """Reject parser-empty listings unless the source explicitly confirms zero."""
    if item_count > 0:
        return
    if total_known and reported_total == 0:
        return
    detail = (
        f"source total is {reported_total}"
        if total_known
        else "source total is unavailable"
    )
    raise CrawlerSourceError(
        f"{source} parser returned no listing data while {detail}"
    )


class BaseCrawler(abc.ABC):
    """
    Lớp cơ sở chuẩn hóa cho toàn bộ Crawler sàn việc làm IT.
    - Quản lý vòng đời Ingestion qua State Store.
    - Cơ chế Concurrency Lock chống chạy đè giữa các tiến trình.
    - Kích hoạt Heartbeat định kỳ theo từng batch dữ liệu.
    - Tách biệt rõ ràng source_watermark và ingestion_watermark.
    """

    def __init__(self, source_name: str):
        self.source_name = source_name.lower().strip()
        self.state_manager = StateManager()
        self.writer = AtomicWriter()
        self._current_run_id: Optional[str] = None
        self.raw_capture = RawCapture()
        self._install_raw_capture()
        self._empty_result_confirmed = False

    def _install_raw_capture(self) -> None:
        """Wrap the subclass request method so every response is archived before parsing.

        Doing it here instead of in nine crawlers means a new crawler gets raw capture for free
        and cannot forget it. Capture errors are swallowed inside RawCapture, never here.
        """
        impl = self._make_request

        def wrapped(url, *args, **kwargs):
            response = impl(url, *args, **kwargs)
            if response:
                lowered = str(url)
                kind = "listing" if any(tok in lowered for tok in ("page=", "/page/", "?p=")) else "detail"
                self.raw_capture.capture(
                    source=getattr(self, "source_name", "unknown"),
                    url=lowered,
                    body=response,
                    kind=kind,
                    run_id=self._current_run_id,
                )
            return response

        self._make_request = wrapped  # type: ignore[assignment]

    def heartbeat(self) -> bool:
        """Refresh the active run lease during fetch or write progress."""
        if not self._current_run_id:
            return False
        return self.state_manager.heartbeat(self._current_run_id)

    @abc.abstractmethod
    def fetch_jobs(
        self,
        mode: str,
        max_pages: int,
        watermark_ts: Optional[str] = None,
        last_record_id: Optional[str] = None
    ) -> Iterable[Dict[str, Any]]:
        pass

    def run(self, mode: str = "incremental", max_pages: int = 5) -> Dict[str, Any]:
        run_id = f"{self.source_name}_{mode}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:4]}"
        print("=" * 75)
        print(f"🚀 BẮT ĐẦU PHIÊN CÀO [{self.source_name.upper()}] - CHẾ ĐỘ: {mode.upper()}")
        print(f"   - Mã phiên chạy: {run_id}")
        print(f"   - Quét tối đa   : {max_pages} trang")
        print("=" * 75)

        acquired_run_id = self.state_manager.acquire_run_lock(self.source_name, run_id=run_id, mode=mode)
        if not acquired_run_id:
            print(f"\n[⚠️] CHẶN TIẾN TRÌNH TRÙNG LẶP (CONCURRENCY LOCK):")
            print(f"   Sàn [{self.source_name.upper()}] đang có một phiên cào khác đang chạy (RUNNING).")
            print("   Tiến trình hiện tại tự động dừng để bảo toàn tính nhất quán.")
            return {
                "status": "LOCKED",
                "message": f"Concurrent run active for source {self.source_name}",
                "records_ingested": 0
            }

        self._current_run_id = run_id
        self.heartbeat()

        watermark_info = self.state_manager.get_watermark(self.source_name)
        watermark_ts = watermark_info.get("last_watermark_ts") if watermark_info else None
        last_record_id = watermark_info.get("last_record_id") if watermark_info else None

        if mode == "incremental":
            print(f"[*] Mốc Watermark ghi nhận: Timestamp = {watermark_ts or 'None'} | Last Job ID = {last_record_id or 'None'}")
        else:
            print("[*] Chế độ FULL: Bỏ qua Watermark, cào toàn diện.")

        try:
            self._empty_result_confirmed = False
            fetch_kwargs = {"mode": mode, "max_pages": max_pages, "watermark_ts": watermark_ts}
            sig = inspect.signature(self.fetch_jobs)
            if "last_record_id" in sig.parameters:
                fetch_kwargs["last_record_id"] = last_record_id

            jobs_iterable = self.fetch_jobs(**fetch_kwargs)
            jobs_iter = iter(jobs_iterable)

            first_job = next(jobs_iter, None)

            if first_job is None:
                if not getattr(self, "_empty_result_confirmed", False):
                    raise CrawlerSourceError(
                        f"{self.source_name} returned no records without explicit source confirmation"
                    )
                now_utc = datetime.utcnow().isoformat() + "Z"
                self.state_manager.commit_success(
                    source_name=self.source_name,
                    watermark_ts=now_utc,
                    last_record_id=last_record_id,
                    records_ingested=0,
                    run_id=run_id
                )
                print("\n[🎉] Không có tin việc làm mới nào hôm nay! Dữ liệu đã đồng bộ 100%.")
                return {"status": "SUCCESS", "records_ingested": 0, "run_id": run_id}

            newest_job_id = first_job.get("job_id") or last_record_id

            # 2. Generator Stream bọc Envelope & Schema Drift kèm Heartbeat định kỳ
            def enveloped_generator():
                yield MetadataEnvelope.wrap(source=self.source_name, raw_payload=first_job, run_id=run_id)
                self.state_manager.heartbeat(run_id)
                count = 1
                for job in jobs_iter:
                    count += 1
                    if count % 10 == 0:
                        self.state_manager.heartbeat(run_id)
                    yield MetadataEnvelope.wrap(source=self.source_name, raw_payload=job, run_id=run_id)
                self.state_manager.heartbeat(run_id)

            # 2. Generator Stream bọc Envelope & Schema Drift kèm Heartbeat định kỳ.
            #
            # Records are committed to Bronze in batches while the crawl is still running. A single
            # write after the loop loses everything the crawl already fetched when the source cuts
            # the run short — measured on TopCV 08/12/2026: 14 job pages parsed, then HTTP 403 on
            # the 15th raised inside the generator, the temp file was discarded and the run
            # committed 0 records. The pages were fetched and paid for.
            batch_size = int(os.getenv("LAKEHOUSE_BRONZE_BATCH_RECORDS", "0"))
            batches_written = 0
            records_written = 0

            if batch_size > 0:
                def commit_batch(records: list[Dict[str, Any]]) -> None:
                    """Write one batch and register its manifest row.

                    Each batch needs its own object key. `write_atomic` derives the key from the
                    run id, so reusing the run id made every batch overwrite the previous one at
                    the same path — the run reported 30 records while Bronze held only the last
                    batch. The batch suffix keeps one object per batch.
                    """
                    nonlocal records_written, batches_written
                    batch_run_id = f"{run_id}_b{batches_written + 1:03d}"
                    result = self.writer.write_atomic(
                        source=self.source_name, records=records, run_id=batch_run_id)
                    try:
                        self.state_manager.register_ingestion_object(
                            object_key=result["bronze_key"], run_id=run_id,
                            source_name=self.source_name,
                            file_size_bytes=result["compressed_size_bytes"],
                            records_count=result["records_count"],
                            checksum_sha256=result.get("file_checksum_sha256"))
                    except Exception as manifest_err:
                        raise RuntimeError(
                            f"Ghi nhận Manifest thất bại cho {result['bronze_key']}: {manifest_err}")
                    records_written += result["records_count"]
                    batches_written += 1

                pending: list[Dict[str, Any]] = [
                    MetadataEnvelope.wrap(source=self.source_name, raw_payload=first_job,
                                          run_id=run_id)
                ]
                self.state_manager.heartbeat(run_id)
                try:
                    for job in jobs_iter:
                        pending.append(MetadataEnvelope.wrap(source=self.source_name,
                                                             raw_payload=job, run_id=run_id))
                        if len(pending) % 10 == 0:
                            self.state_manager.heartbeat(run_id)
                        if len(pending) >= batch_size:
                            commit_batch(pending)
                            print(f"   [+] Đã ghi lô {batches_written}: "
                                  f"{len(pending)} tin → {batches_written} tệp")
                            pending = []
                except Exception:
                    # Keep what was already fetched, then surface the failure. The emergency
                    # flush is best effort: a manifest error here must not hide the crawl error.
                    if pending:
                        try:
                            commit_batch(pending)
                            print(f"   [!] Cào gián đoạn — đã giữ lô cuối "
                                  f"({records_written} tin đã ghi)")
                        except Exception as flush_err:
                            print(f"   [!] Không ghi được lô cuối: {flush_err}")
                    print(f"   [!] Đã giữ {records_written} tin trong {batches_written} tệp "
                          f"trước khi lỗi")
                    raise
                if pending:
                    commit_batch(pending)
                write_result = {
                    "records_count": records_written,
                    "bronze_key": f"{batches_written} lô",
                    "bronze_s3_uri": f"s3://bronze/{self.source_name}/ ({batches_written} tệp)",
                    "compressed_size_bytes": 0,
                    "file_checksum_sha256": None,
                }
            else:
                write_result = self.writer.write_atomic(
                    source=self.source_name, records=enveloped_generator(), run_id=run_id)

                # 4. Ghi nhận Manifest tệp vào State Store
                try:
                    self.state_manager.register_ingestion_object(
                        object_key=write_result["bronze_key"],
                        run_id=run_id,
                        source_name=self.source_name,
                        file_size_bytes=write_result["compressed_size_bytes"],
                        records_count=write_result["records_count"],
                        checksum_sha256=write_result.get("file_checksum_sha256")
                    )
                except Exception as manifest_err:
                    raise RuntimeError(f"Ghi nhận Manifest thất bại cho {write_result['bronze_key']}: {manifest_err}")

            # 5. Cập nhật Watermark mới (Tách rõ source-watermark và ingestion-watermark)
            new_watermark = datetime.utcnow().isoformat() + "Z"
            source_watermark = (
                first_job.get("posted_date_iso")
                or first_job.get("approvedOn")
                or first_job.get("posted_date")
                or first_job.get("scraped_at")
            )

            self.state_manager.commit_success(
                source_name=self.source_name,
                watermark_ts=new_watermark,
                last_record_id=newest_job_id,
                records_ingested=write_result["records_count"],
                run_id=run_id,
                bronze_uri=write_result['bronze_s3_uri'],
                source_watermark=str(source_watermark) if source_watermark else None,
                watermark_strategy="datetime_cursor" if source_watermark else "id_cursor"
            )

            print("\n" + "=" * 75)
            print(f"✅ HOÀN TẤT PHIÊN CÀO [{self.source_name.upper()}] THÀNH CÔNG:")
            print(f"   - Số tin đã nạp vào Bronze: {write_result['records_count']} tin")
            print(f"   - MinIO Bronze URI        : {write_result['bronze_s3_uri']}")
            print(f"   - Mã băm SHA-256 tệp     : {write_result.get('file_checksum_sha256')}")
            print(f"   - Dung lượng nén (.gz)    : {write_result['compressed_size_bytes']} bytes")
            print(f"   - Ingestion Watermark     : {new_watermark}")
            print(f"   - Source Watermark        : {source_watermark or newest_job_id}")
            print("=" * 75)

            return {
                "status": "SUCCESS",
                "run_id": run_id,
                "records_ingested": write_result["records_count"],
                "bronze_uri": write_result['bronze_s3_uri']
            }

        except Exception as e:
            self.state_manager.mark_failure(self.source_name, run_id=run_id, error_message=str(e))
            append_failure_event(
                os.getenv("LAKEHOUSE_FAILURE_LEDGER", "data/operational/source_failures.jsonl"),
                dag_id=os.getenv("AIRFLOW_CTX_DAG_ID", "standalone_crawler"),
                run_id=run_id,
                task_id=os.getenv("AIRFLOW_CTX_TASK_ID", f"crawl_{self.source_name}"),
                source=self.source_name,
                failure_class=classify_failure(e),
                attempt=int(os.getenv("AIRFLOW_CTX_TRY_NUMBER", "1")),
                message=str(e),
            )
            print(f"\n❌ LỖI TRONG QUÁ TRÌNH CÀO [{self.source_name.upper()}]: {e}")
            raise
        finally:
            self._current_run_id = None


def exit_code_for_result(result: Dict[str, Any]) -> int:
    """Return the CLI contract: only a committed SUCCESS may exit zero."""
    return 0 if result.get("status") == "SUCCESS" else 1


def emit_cli_result(result: Dict[str, Any]) -> int:
    """Print one machine-readable final line and return the process exit code."""
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return exit_code_for_result(result)
