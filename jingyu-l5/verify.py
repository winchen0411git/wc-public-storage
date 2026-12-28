"""Verify a local Jingyu stage against its published checkpoint. Python 3.12+."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile


def verify(path):
    if not re.fullmatch(r"L5_[0-9]{8}_[0-9]{6}\.zip", path.name):
        raise ValueError("Unexpected archive name")
    note = Path(__file__).resolve().parent / "checkpoints" / (path.stem + ".md")
    expected, = re.findall(r"^SHA-256 +([0-9a-f]{64})$", note.read_text("utf-8"), re.M)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
            raise ValueError("Archive differs from published checkpoint")
        with ZipFile(stream) as archive:
            data = archive.read("INDEX.json")
            if hashlib.sha256(data).hexdigest() != archive.read("INDEX.sha256").decode():
                raise ValueError("Invalid index digest")
            index = json.loads(data)
            if index["name"] != path.name or index["format"] != "jingyu-1":
                raise ValueError("Incorrect checkpoint or format")
            members = set()
            for size, _, digest, pack, member in index["files"].values():
                if pack != path.name:
                    if pack not in index["archives"]:
                        raise ValueError("Missing dependency reference")
                    continue
                if archive.getinfo(member).file_size != size:
                    raise ValueError("Incorrect member size")
                if (member, digest) not in members:
                    with archive.open(member) as f:
                        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                            raise ValueError("Member digest mismatch")
                    members.add((member, digest))
    return len(members), len(index["archives"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    count, dependencies = verify(parser.parse_args().archive)
    print(f"OK: {count} verified members. Restore also requires {dependencies} earlier archives.")
