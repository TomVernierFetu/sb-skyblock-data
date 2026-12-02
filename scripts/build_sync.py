import hashlib
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


def sha256_short(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def main() -> int:
    if len(sys.argv) < 5:
        print("Usage: build_sync.py <upstream_items_dir> <out_repo_dir> <upstream_sha> <out_zip_path>")
        return 2

    upstream_items = Path(sys.argv[1])
    out_repo = Path(sys.argv[2])
    upstream_sha = sys.argv[3].strip()
    out_zip = Path(sys.argv[4])

    if not upstream_items.is_dir():
        print(f"Missing upstream items dir: {upstream_items}")
        return 1

    target_items = out_repo / "items"
    target_items.mkdir(parents=True, exist_ok=True)

    upstream_files = {
        p.name: p
        for p in sorted(upstream_items.iterdir(), key=lambda x: x.name)
        if p.is_file() and p.name.endswith(".json")
    }

    # Supprime les anciens items retires en amont
    for existing in list(target_items.iterdir()):
        if existing.is_file() and existing.name.endswith(".json") and existing.name not in upstream_files:
            existing.unlink()

    manifest_files: dict[str, str] = {}
    for name, src in upstream_files.items():
        dst = target_items / name
        shutil.copy2(src, dst)
        manifest_files[name] = sha256_short(dst)

    manifest = {
        "schemaVersion": 1,
        "upstreamSha": upstream_sha,
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "totalItems": len(manifest_files),
        "files": manifest_files,
    }
    (out_repo / "manifest.json").write_text(
        json.dumps(manifest, separators=(",", ":"), ensure_ascii=False),
        encoding="utf-8",
    )

    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in sorted(manifest_files):
            zf.write(target_items / name, arcname=f"items/{name}")

    print(f"Synced {len(manifest_files)} items (upstream {upstream_sha}) -> {out_zip}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
