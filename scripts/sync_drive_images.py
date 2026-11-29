#!/usr/bin/env python3
"""Download a shared Google Drive image library without modifying Drive."""

import argparse
import hashlib
import json
import os
import re
import shutil
from pathlib import Path

FOLDER_MIME = "application/vnd.google-apps.folder"
READ_ONLY_SCOPE = "https://www.googleapis.com/auth/drive.readonly"
SAFE_SEGMENT = re.compile(r"[\\/\x00]")
LIBRARY_SECTION_NAMES = {"ppriders", "pictureriders", "equipment"}


def safe_name(name: str) -> str:
    candidate = SAFE_SEGMENT.sub("_", (name or "").strip())
    if candidate in {"", ".", ".."}:
        raise ValueError(f"Unsafe or empty Drive filename: {name!r}")
    return candidate


def safe_output(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    forbidden = {Path("/").resolve(), Path.home().resolve(), Path.cwd().resolve()}
    if resolved in forbidden or len(resolved.parts) < 3:
        raise ValueError(f"Unsafe synchronization target: {resolved}")
    return resolved


def safe_public_mirror(path: Path) -> Path:
    resolved = path.expanduser().resolve()
    if tuple(part.casefold() for part in resolved.parts[-3:]) != (
        "assets", "img", "drive-library"
    ):
        raise ValueError(f"Drive mirror must end with assets/img/drive-library: {resolved}")
    return resolved


def credentials_from_environment():
    from google.oauth2 import service_account

    raw = os.environ.get("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON", "").strip()
    if not raw:
        raise RuntimeError("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON is required")
    try:
        info = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON is not valid JSON") from exc
    if info.get("type") != "service_account":
        raise RuntimeError("Google Drive credentials must describe a service account")
    return service_account.Credentials.from_service_account_info(
        info,
        scopes=[READ_ONLY_SCOPE],
    )


def list_children(service, folder_id: str):
    token = None
    while True:
        response = service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken,files(id,name,mimeType,modifiedTime,md5Checksum,size)",
            pageSize=1000,
            pageToken=token,
            orderBy="folder,name",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute()
        yield from response.get("files", [])
        token = response.get("nextPageToken")
        if not token:
            return


def download_file(service, file_id: str, destination: Path):
    from googleapiclient.http import MediaIoBaseDownload

    destination.parent.mkdir(parents=True, exist_ok=True)
    request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
    with destination.open("wb") as handle:
        downloader = MediaIoBaseDownload(handle, request, chunksize=8 * 1024 * 1024)
        done = False
        while not done:
            _status, done = downloader.next_chunk(num_retries=3)


def inventory_folder(service, folder_id: str, relative=Path(".")):
    """Return a deterministic, download-free inventory of supported images."""
    records = []
    seen_names = set()
    for item in list_children(service, folder_id):
        name = safe_name(item.get("name"))
        folded = name.casefold()
        if folded in seen_names:
            path = Path(name)
            suffix = f"--{item['id'][:8]}"
            name = f"{path.stem}{suffix}{path.suffix}"
            folded = name.casefold()
            counter = 2
            while folded in seen_names:
                name = f"{path.stem}{suffix}-{counter}{path.suffix}"
                folded = name.casefold()
                counter += 1
        seen_names.add(folded)
        child_relative = relative / name
        mime = item.get("mimeType")
        if mime == FOLDER_MIME:
            records.extend(inventory_folder(service, item["id"], child_relative))
        elif isinstance(mime, str) and mime.startswith("image/"):
            records.append({
                "path": child_relative.as_posix(),
                "drive_id": item["id"],
                "mime_type": mime,
                "modified_time": item.get("modifiedTime"),
                "drive_md5": item.get("md5Checksum"),
                "size": int(item.get("size") or 0),
            })
    return records


def source_version(records) -> str:
    normalized = sorted(records, key=lambda row: (row["path"].casefold(), row["drive_id"]))
    payload = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_cache_index(cache_dir, cache_manifest):
    """Index a previous synchronization by Drive path for incremental reuse."""
    if not cache_dir or not cache_manifest:
        return {}
    cache_dir, cache_manifest = Path(cache_dir), Path(cache_manifest)
    if not cache_dir.is_dir() or not cache_manifest.is_file():
        return {}
    try:
        manifest = json.loads(cache_manifest.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    index = {}
    for row in manifest.get("files") or []:
        path = row.get("path")
        if isinstance(path, str) and path:
            index[path] = {**row, "_cached_file": cache_dir / path}
    return index


def reusable_cache_entry(record, cached):
    """Return True only when the cached copy is byte-identical in Drive terms."""
    if not cached or cached.get("drive_id") != record["drive_id"]:
        return False
    cached_file = cached["_cached_file"]
    if not cached_file.is_file():
        return False
    if record.get("size") and cached_file.stat().st_size != record["size"]:
        return False
    if record.get("drive_md5"):
        return cached.get("drive_md5") == record["drive_md5"]
    # Drive only omits md5 for exotic files; fall back to the edit timestamp.
    return bool(record.get("modified_time")) and cached.get("modified_time") == record["modified_time"]


def sync_records(service_factory, records, destination: Path, cache_index=None, workers=8):
    """Materialize an inventory: reuse unchanged cached files, download the rest."""
    from concurrent.futures import ThreadPoolExecutor
    import threading

    cache_index = cache_index or {}
    local = threading.local()

    def service():
        if not hasattr(local, "service"):
            # googleapiclient/httplib2 objects are not thread safe.
            local.service = service_factory()
        return local.service

    def materialize(record):
        target = destination / record["path"]
        target.parent.mkdir(parents=True, exist_ok=True)
        cached = cache_index.get(record["path"])
        reused = reusable_cache_entry(record, cached)
        if reused:
            shutil.copy2(cached["_cached_file"], target)
        else:
            download_file(service(), record["drive_id"], target)
        digest = cached.get("sha256") if reused and cached.get("sha256") else None
        if not digest:
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
        row = {key: record[key] for key in ("path", "drive_id", "mime_type", "modified_time", "drive_md5")}
        row["sha256"] = digest
        row["size"] = target.stat().st_size
        return row, reused

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        results = list(pool.map(materialize, records))
    reused_count = sum(1 for _row, reused in results if reused)
    return [row for row, _reused in results], reused_count


def main():
    from googleapiclient.discovery import build

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--folder-id",
        default=os.environ.get("GOOGLE_DRIVE_IMAGE_FOLDER_ID", "").strip(),
    )
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--public-mirror", type=Path)
    parser.add_argument("--source-version", type=Path)
    parser.add_argument("--inventory-only", action="store_true")
    parser.add_argument("--cache-dir", type=Path,
                        help="Previous synchronized library to reuse unchanged files from")
    parser.add_argument("--cache-manifest", type=Path,
                        help="Manifest written by the previous synchronization of --cache-dir")
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if not args.folder_id:
        raise SystemExit("GOOGLE_DRIVE_IMAGE_FOLDER_ID is required")

    output = safe_output(args.output)
    if args.cache_dir:
        cache_root = args.cache_dir.expanduser().resolve()
        protected = {output}
        if args.public_mirror:
            protected.add(args.public_mirror.expanduser().resolve())
        if cache_root in protected:
            raise SystemExit("--cache-dir must differ from --output and --public-mirror")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)

    credentials = credentials_from_environment()

    def service_factory():
        return build("drive", "v3", credentials=credentials, cache_discovery=False)

    service = service_factory()
    metadata = service.files().get(
        fileId=args.folder_id,
        fields="id,name,mimeType,modifiedTime",
        supportsAllDrives=True,
    ).execute()
    if metadata.get("mimeType") != FOLDER_MIME:
        raise SystemExit("GOOGLE_DRIVE_IMAGE_FOLDER_ID must identify a folder")

    root_name = safe_name(metadata.get("name"))
    if root_name.casefold() in LIBRARY_SECTION_NAMES:
        (output / root_name).mkdir()
        relative_root = Path(root_name)
    else:
        relative_root = Path(".")

    inventory = inventory_folder(service, args.folder_id, relative_root)
    if not inventory:
        raise SystemExit("No supported images were found in the Google Drive folder")
    version = source_version(inventory)
    if args.source_version:
        args.source_version.parent.mkdir(parents=True, exist_ok=True)
        args.source_version.write_text(version + "\n", encoding="utf-8")
    if args.inventory_only:
        print(f"Inventoried {len(inventory)} Drive images without downloading them")
        return

    cache_index = load_cache_index(args.cache_dir, args.cache_manifest)
    records, reused = sync_records(service_factory, inventory, output, cache_index, args.workers)
    if not records:
        raise SystemExit("No supported images were found in the Google Drive folder")

    if args.public_mirror:
        public_mirror = safe_public_mirror(args.public_mirror)
        if public_mirror.exists():
            shutil.rmtree(public_mirror)
        shutil.copytree(output, public_mirror)

    manifest = {
        "source_folder_id": args.folder_id,
        "source_folder_name": metadata.get("name"),
        "access_scope": READ_ONLY_SCOPE,
        "image_count": len(records),
        "files": sorted(records, key=lambda row: row["path"].casefold()),
    }
    args.manifest.parent.mkdir(parents=True, exist_ok=True)
    args.manifest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        f"Synchronized {len(records)} Drive images from {metadata.get('name')!r} into {output}: "
        f"{len(records) - reused} downloaded, {reused} reused from the previous snapshot"
    )
    if args.public_mirror:
        print(f"Mirrored every synchronized Drive image into {public_mirror}")
    if args.public_mirror:
        print(f"Mirrored every downloaded Drive image into {public_mirror}")


if __name__ == "__main__":
    main()
