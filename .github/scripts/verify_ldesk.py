#!/usr/bin/env python3
"""Verify that the L-desk customizations survived an upstream sync/rebase.

Exits non-zero (and prints what is missing) when any invariant of the fork is broken.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read(rel: str) -> str:
    p = ROOT / rel
    if not p.is_file():
        fail(f"missing file: {rel}")
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


FAILURES = []


def fail(msg: str) -> None:
    FAILURES.append(msg)


def must_contain(rel: str, needle: str) -> None:
    if needle not in read(rel):
        fail(f"{rel}: missing {needle!r}")


def main() -> int:
    cfg = read("libs/hbb_common/src/config.rs")
    if not re.search(r"RENDEZVOUS_SERVERS\s*:.*=\s*&\[\s*\]", cfg):
        fail("config.rs: RENDEZVOUS_SERVERS is not empty")
    if not re.search(r'RS_PUB_KEY\s*:\s*&str\s*=\s*""', cfg):
        fail('config.rs: RS_PUB_KEY is not ""')
    must_contain("libs/hbb_common/src/config.rs", '"L-desk"')
    must_contain("libs/hbb_common/src/config.rs", '"com.ldesk"')
    must_contain("libs/hbb_common/src/config.rs", "has_custom_rendezvous_server")

    must_contain("src/common.rs", "District1655/L-desk")
    must_contain("src/common.rs", "LDESK_LATEST_RELEASE_API")
    must_contain("src/common.rs", "MSG_SERVER_REQUIRED")
    must_contain("src/common.rs", "is_server_configured")
    must_contain("src/updater/artifact.rs", "District1655")
    must_contain("src/update_metadata.rs", "2026-ldesk-update-1")
    must_contain("src/client.rs", "MSG_SERVER_REQUIRED")
    must_contain("src/rendezvous_mediator.rs", "has_custom_rendezvous_server")

    must_contain("flutter/android/app/build.gradle", "com.ldesk.app")
    must_contain("flutter/android/app/src/main/AndroidManifest.xml", "com.ldesk.app")
    must_contain("flutter/windows/runner/Runner.rc", "L-desk")
    must_contain("flutter/lib/desktop/pages/desktop_home_page.dart", "District1655/L-desk")

    must_contain(".github/workflows/build.yml", "Build L-desk")
    must_contain(".github/workflows/build.yml", "L-desk-${APP_VERSION}-windows-x64.exe")
    must_contain(".github/scripts/make_update_manifest.py", "RustDesk update metadata v1")
    must_contain(".github/signing/android/platform.x509.pem", "BEGIN CERTIFICATE")
    pk8 = ROOT / ".github/signing/android/platform.pk8"
    if not pk8.is_file() or pk8.stat().st_size == 0:
        fail(".github/signing/android/platform.pk8 missing or empty")

    # Embedded public key must stay in sync with the manifest script/secret.
    md = read("src/update_metadata.rs")
    if "40, 78, 90, 249" not in md:
        fail("update_metadata.rs: L-desk Ed25519 update public key changed")

    if FAILURES:
        print("L-desk invariant check FAILED:")
        for f in FAILURES:
            print(" -", f)
        return 1
    print("L-desk invariant check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
