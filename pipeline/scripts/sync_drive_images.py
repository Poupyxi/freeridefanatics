#!/usr/bin/env python3
"""Download a shared Google Drive image library without modifying Drive."""

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import time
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


RETRYABLE_STATUS = {403, 408, 429, 500, 502, 503, 504}


def with_backoff(call, *, attempts: int = 6, base_delay: float = 1.0, sleep=time.sleep):
    """Run `call()` and retry Drive quota / transient errors with exponential backoff + jitter.

    403 is retried only for rate-limit reasons (rateLimitExceeded, userRateLimitExceeded,
    downloadQuotaExceeded is NOT retried: it will not clear within a run)."""
    for attempt in range(attempts):
        try:
            return call()
        except Exception as exc:  # googleapiclient.errors.HttpError, duck-typed to keep the import lazy
            status = getattr(getattr(exc, "resp", None), "status", None)
            text = str(exc)
            retryable = status in RETRYABLE_STATUS and (
                status != 403 or ("rateLimitExceeded" in text or "userRateLimitExceeded" in text)
            )
            if not retryable or attempt == attempts - 1:
                raise
            sleep(min(60.0, base_delay * (2 ** attempt)) + random.uniform(0, 0.5))


def list_children(service, folder_id: str):
    token = None
    while True:
        response = with_backoff(lambda: service.files().list(
            q=f"'{folder_id}' in parents and trashed = false",
            fields="nextPageToken,files(id,name,mimeType,modifiedTime,md5Checksum,size)",
            pageSize=1000,
            pageToken=token,
            orderBy="folder,name",
            supportsAllDrives=True,
            includeItemsFromAllDrives=True,
        ).execute())
        yield from response.get("files", [])
        token = response.get("nextPageToken")
        if not token:
            return


def download_file(service, file_id: str, destination: Path):
    from googleapiclient.http import MediaIoBaseDownload

    destination.parent.mkdir(parents=True, exist_ok=True)

    def attempt():
        request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
        with destination.open("wb") as handle:
            downloader = MediaIoBaseDownload(handle, request, chunksize=8 * 1024 * 1024)
            done = False
            while not done:
                _status, done = downloader.next_chunk(num_retries=3)

    with_backoff(attempt)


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


def file_md5(path: Path) -> str:
    digest = hashlib.md5()  # noqa: S324 - Drive exposes md5Checksum; used only to detect unchanged files
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sync_from_inventory(service, inventory, destination: Path, *, reuse: bool, delay: float = 0.0, download=None):
    """Materialise the inventory under `destination`, downloading only what changed.

    With `reuse`, a local file whose MD5 equals Drive's md5Checksum is kept as is (no API call),
    files that left Drive are removed, and only new or modified images are downloaded.
    Returns (records, stats)."""
    download = download or download_file
    records, stats = [], {"downloaded": 0, "reused": 0, "removed": 0}
    wanted = set()
    for item in inventory:
        child_path = destination / item["path"]
        wanted.add(child_path.resolve())
        md5 = item.get("drive_md5")
        if reuse and md5 and child_path.is_file() and file_md5(child_path) == md5:
            stats["reused"] += 1
        else:
            download(service, item["drive_id"], child_path)
            stats["downloaded"] += 1
            if delay:
                time.sleep(delay)
        records.append({
            "path": item["path"],
            "drive_id": item["drive_id"],
            "mime_type": item["mime_type"],
            "modified_time": item.get("modified_time"),
            "drive_md5": md5,
            "sha256": hashlib.sha256(child_path.read_bytes()).hexdigest(),
            "size": child_path.stat().st_size,
        })
    if reuse and destination.exists():
        for path in sorted(destination.rglob("*"), reverse=True):
            if path.is_file() and path.resolve() not in wanted:
                path.unlink()
                stats["removed"] += 1
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
    return records, stats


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
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="keep the existing --output library and download only new or changed images (MD5 comparison)",
    )
    parser.add_argument(
        "--download-delay",
        type=float,
        default=float(os.environ.get("RF_DRIVE_DOWNLOAD_DELAY", "0.1")),
        help="seconds to wait between downloads to stay under Drive quotas",
    )
    args = parser.parse_args()
    if not args.folder_id:
        raise SystemExit("GOOGLE_DRIVE_IMAGE_FOLDER_ID is required")

    output = safe_output(args.output)
    if output.exists() and not args.incremental:
        shutil.rmtree(output)
    output.mkdir(parents=True, exist_ok=True)

    service = build("drive", "v3", credentials=credentials_from_environment(), cache_discovery=False)
    metadata = service.files().get(
        fileId=args.folder_id,
        fields="id,name,mimeType,modifiedTime",
        supportsAllDrives=True,
    ).execute()
    if metadata.get("mimeType") != FOLDER_MIME:
        raise SystemExit("GOOGLE_DRIVE_IMAGE_FOLDER_ID must identify a folder")

    root_name = safe_name(metadata.get("name"))
    if root_name.casefold() in LIBRARY_SECTION_NAMES:
        (output / root_name).mkdir(exist_ok=True)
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

    # The inventory above already listed the folder: reuse it instead of listing every folder again.
    records, stats = sync_from_inventory(
        service, inventory, output, reuse=args.incremental, delay=args.download_delay
    )
    print(
        f"Drive sync: {stats['downloaded']} downloaded, {stats['reused']} unchanged, "
        f"{stats['removed']} removed ({'incremental' if args.incremental else 'full'})"
    )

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
    print(f"Library holds {len(records)} Drive images from {metadata.get('name')!r} in {output}")
    if args.public_mirror:
        print(f"Mirrored every downloaded Drive image into {public_mirror}")


if __name__ == "__main__":
    main()
