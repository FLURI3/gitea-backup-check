#!/usr/bin/env python3
"""Read-only preflight for standard Gitea dump ZIP archives."""
import argparse
import json
from pathlib import Path
import stat
import struct
import sys
import zipfile
import zlib

LIMIT = 2 * 1024**3
MAX_MEMBERS = 100_000
CHUNK = 256 * 1024

def inspect_dump(path, limit=LIMIT):
    result = {"scope": "structural checks and ZIP CRC only; restore not tested",
              "status": "incomplete", "checks": {}, "notes": []}
    try:
        # Bounded central-directory read (ZipFile eagerly loads it).
        with open(path, "rb") as source:
            size = source.seek(0, 2)
            if size > limit:
                result["notes"].append("Compressed archive exceeds verification budget.")
                return result
            # This prototype intentionally bounds underlying archive size to
            # 2 GiB and requires the ordinary ZIP EOCD layout.
            source.seek(max(0, size - 65557))
            tail = source.read(65557)
            end = tail.rfind(b"PK\x05\x06")
            if end < 0 or len(tail) < end + 22:
                raise zipfile.BadZipFile()
            disk, cdir_disk, disk_count, count, cdir_size, offset, comment = struct.unpack_from("<4H2LH", tail, end + 4)
            if (disk or cdir_disk or disk_count != count or len(tail) != end + 22 + comment
                    or cdir_size > 8 * 1024**2 or offset + cdir_size != size - len(tail) + end):
                result["notes"].append("Unsupported ZIP layout; no full verification.")
                return result
            source.seek(0)
            with zipfile.ZipFile(source) as archive:
                infos = archive.infolist()
                if len(infos) > MAX_MEMBERS or sum(i.file_size for i in infos) > limit:
                    result["notes"].append("Expanded archive exceeds verification budget.")
                    return result
                names = {i.filename for i in infos}
                unsafe = any(
                    "\\" in i.orig_filename or "\x00" in i.orig_filename
                    or ":" in i.filename or i.filename.startswith("/")
                    or any(p in {".", "..", ""} for p in i.filename.rstrip("/").split("/"))
                    or stat.S_ISLNK(i.external_attr >> 16)
                    for i in infos)
                if unsafe or len(names) != len(infos):
                    result["status"] = "failed"
                    result["notes"].append("Unexpected paths or duplicate names in ZIP.")
                    return result
                result["checks"] = {
                    "nonempty_sql": any(i.filename == "gitea-db.sql" and i.file_size > 0 for i in infos),
                    "repository_entries_present": any(i.filename.startswith("repos/") and not i.is_dir() for i in infos),
                    "data_entries_present": any(i.filename.startswith("data/") and not i.is_dir() for i in infos),
                    "configuration_present": any(i.filename in {"app.ini", "custom/conf/app.ini"} and i.file_size > 0 for i in infos),
                    "zip_crc": False
                }
                for i in infos:
                    with archive.open(i) as content:
                        while content.read(CHUNK):
                            pass
                result["checks"]["zip_crc"] = True
                if not result["checks"]["nonempty_sql"]:
                    result["notes"].append("Nonempty gitea-db.sql not found; separate SQL backups are out of scope.")
                if not result["checks"]["repository_entries_present"]:
                    result["notes"].append("No repository files; may be intentional for empty or split backups.")
                if not result["checks"]["data_entries_present"]:
                    result["notes"].append("No data files; may be intentional.")
                if not result["checks"]["configuration_present"]:
                    result["notes"].append("Standard configuration not found; it may be managed separately.")
                result["status"] = "checks_passed" if all(result["checks"].values()) else "review"
    except (OSError, EOFError, ValueError, UnicodeError, RuntimeError,
            NotImplementedError, zipfile.BadZipFile, zlib.error, struct.error):
        result["status"] = "failed"
        result["notes"].append("ZIP could not be opened or fully verified.")
    return result

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    args = parser.parse_args()
    try:
        if not Path(args.archive).is_file():
            raise OSError()
        result = inspect_dump(args.archive)
    except OSError:
        result = {"status": "incomplete", "notes": ["Select an existing, readable file."]}
    except Exception:
        result = {"status": "failed", "notes": ["Unexpected application error."]}
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return {"checks_passed": 0, "review": 1, "failed": 2, "incomplete": 3}[result["status"]]

if __name__ == "__main__":
    sys.exit(main())

