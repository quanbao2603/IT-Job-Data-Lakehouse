#!/usr/bin/env python3
"""Restore Bronze/Silver objects into MinIO from a lakes backup bundle.

The bundle layout (produced by the backup export):

    blobs/<sha2>/<sha256>          file body, content-addressed
    manifest_bronze.jsonl          {"path","sha256","size","bucket"}
    manifest_silver.jsonl          ...

Every object in the manifests is uploaded back to its bucket at the exact
path. Bodies are read from ``blobs/`` so duplicate files are only stored once
in git while MinIO gets back one full object per path.

Usage:
    python scripts/restore_lakes.py --lakes-dir /tmp/lakes \
        --endpoint localhost:9000 --access-key ... --secret-key ... --secure false
"""
from __future__ import annotations

import argparse
import io
import json
import os
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lakes-dir", required=True, help="directory with blobs/ + manifests")
    parser.add_argument("--endpoint", required=True)
    parser.add_argument("--access-key", required=True)
    parser.add_argument("--secret-key", required=True)
    parser.add_argument("--secure", default="false", choices=["true", "false"])
    parser.add_argument("--manifest", action="append", default=[],
                        help="manifest file(s) to replay (default: all manifest_*.jsonl)")
    parser.add_argument("--bucket", action="append", default=[],
                        help="restrict to these buckets")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    from minio import Minio

    client = Minio(args.endpoint, access_key=args.access_key,
                   secret_key=args.secret_key, secure=args.secure == "true")

    runs = args.manifest
    if not runs:
        runs = sorted(f for f in os.listdir(args.lakes_dir) if f.startswith("manifest_") and f.endswith(".jsonl"))

    restored = 0
    for name in runs:
        path = name if os.path.isabs(name) else os.path.join(args.lakes_dir, name)
        with open(path, encoding="utf-8") as fh:
            rows = [json.loads(line) for line in fh if line.strip()]
        for row in rows:
            bucket = row.get("bucket") or name.removeprefix("manifest_").removesuffix(".jsonl")
            if args.bucket and bucket not in args.bucket:
                continue
            blob = os.path.join(args.lakes_dir, "blobs", row["sha256"][:2], row["sha256"])
            if not os.path.exists(blob):
                raise FileNotFoundError(f"missing blob {row['sha256']} for {row['path']}")
            if args.dry_run:
                restored += 1
                continue
            if not client.bucket_exists(bucket):
                client.make_bucket(bucket)
            data = open(blob, "rb").read()
            client.put_object(bucket, row["path"], io.BytesIO(data), length=len(data))
            restored += 1
            if restored % 2000 == 0:
                print(f"restored {restored} objects...", flush=True)
    print(f"restored {restored} objects" + (" (dry-run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
