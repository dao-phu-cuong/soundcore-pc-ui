"""Download official openscq30-cli-windows-x86_64.exe from Oppzippy/OpenSCQ30 releases."""

from __future__ import annotations

import urllib.request
from pathlib import Path

VERSION = "v2.13.0"
URL = f"https://github.com/Oppzippy/OpenSCQ30/releases/download/{VERSION}/openscq30-cli-windows-x86_64.exe"
DEST = Path(__file__).resolve().parent.parent / "openscq30-cli.exe"


def main() -> None:
    if DEST.exists():
        print(f"Already exists: {DEST} ({DEST.stat().st_size / 1024 / 1024:.2f} MB)")
        return
    print(f"Downloading OpenSCQ30 CLI {VERSION} from {URL} ...")
    req = urllib.request.Request(URL, headers={"User-Agent": "SoundcorePC-Builder"})
    with urllib.request.urlopen(req) as resp, open(DEST, "wb") as out:
        out.write(resp.read())
    print(f"Saved: {DEST} ({DEST.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
