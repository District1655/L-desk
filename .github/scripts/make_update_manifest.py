#!/usr/bin/env python3
"""Generate rustdesk-update.json + rustdesk-update.json.sig for an L-desk release.

The client (src/update_metadata.rs) verifies the detached Ed25519 signature over
b"RustDesk update metadata v1\n" + metadata_bytes with the public key baked in at
compile time. The matching private key lives only in the LDESK_UPDATE_SIGNING_KEY
GitHub Actions secret (base64 of the raw 32-byte Ed25519 seed).
"""

import argparse
import base64
import datetime
import hashlib
import json
import os
import sys

from nacl.signing import SigningKey

SIGNATURE_CONTEXT = b"RustDesk update metadata v1\n"
APP = "rustdesk"
PACKAGE_ID = "rustdesk"
REPO = "District1655/L-desk"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", required=True, help="display version, e.g. 1.5.5")
    ap.add_argument("--tag", required=True, help="release tag, e.g. v1.5.5")
    ap.add_argument("--exe", required=True, help="path to the Windows release exe asset")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--key-id", default="2026-ldesk-update-1")
    ap.add_argument("--platform", default="windows")
    ap.add_argument("--arch", default="x86_64")
    ap.add_argument("--format", default="exe")
    args = ap.parse_args()

    key_b64 = os.environ.get("LDESK_UPDATE_SIGNING_KEY", "").strip()
    if not key_b64:
        print("LDESK_UPDATE_SIGNING_KEY secret is not set", file=sys.stderr)
        return 1
    raw_key = base64.b64decode(key_b64)
    if len(raw_key) != 32:
        print(f"signing key must be 32 raw bytes, got {len(raw_key)}", file=sys.stderr)
        return 1
    signing_key = SigningKey(raw_key)

    exe_name = os.path.basename(args.exe)
    if not os.path.isfile(args.exe):
        print(f"missing exe asset: {args.exe}", file=sys.stderr)
        return 1

    metadata = {
        "schema_version": 1,
        "app": APP,
        "package_id": PACKAGE_ID,
        "version": args.version,
        "release_id": args.tag,
        "published_at": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"
        ),
        "signature_key_id": args.key_id,
        "artifacts": [
            {
                "platform": args.platform,
                "arch": args.arch,
                "format": args.format,
                "url": f"https://github.com/{REPO}/releases/download/{args.tag}/{exe_name}",
                "file_name": exe_name,
                "size": os.path.getsize(args.exe),
                "sha256": sha256_file(args.exe),
            }
        ],
    }
    metadata_bytes = json.dumps(metadata, separators=(",", ":"), ensure_ascii=False).encode(
        "utf-8"
    )
    signature = signing_key.sign(SIGNATURE_CONTEXT + metadata_bytes).signature
    signature_obj = {
        "schema_version": 1,
        "algorithm": "ed25519",
        "key_id": args.key_id,
        "signature": base64.b64encode(signature).decode("ascii"),
    }

    os.makedirs(args.out_dir, exist_ok=True)
    meta_path = os.path.join(args.out_dir, "rustdesk-update.json")
    sig_path = meta_path + ".sig"
    with open(meta_path, "wb") as f:
        f.write(metadata_bytes)
    with open(sig_path, "wb") as f:
        f.write(json.dumps(signature_obj, separators=(",", ":")).encode("utf-8"))

    # Self-check against the public key compiled into the client.
    from nacl.signing import VerifyKey

    pub = bytes(signing_key.verify_key)
    VerifyKey(pub).verify(SIGNATURE_CONTEXT + metadata_bytes, signature)
    print("wrote", meta_path, "and", sig_path)
    print("public_key bytes:", list(pub))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
