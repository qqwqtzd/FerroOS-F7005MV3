#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Generate a usign (Ed25519) OTA key pair for the self-hosted GitHub Releases
OTA channel of FerroOS-F7005MV3.

Outputs two files in OpenWrt usign wire format:
  --pub     public key  (commit it as ota/release-current.pub)
  --secret  secret key  (NEVER commit; store as the GitHub repo secret
                         OTA_USIGN_SECRET via `gh secret set`)

Uses the real `usign` binary if available (PATH, or USIGN=/path/to/usign);
otherwise builds the identical wire format in Python (PyNaCl or `cryptography`).

Wire format (see usign main.c):
  public : "Ed" + fingerprint(8) + pubkey(32)                  = 42 bytes
  secret : "Ed" + "BK" + kdfrounds(4) + salt(16) +
           checksum(8 = sha512(seed||pubkey)[:8]) +
           fingerprint(8) + seed(32) + pubkey(32)              = 104 bytes
  file   : "untrusted comment: <comment>\n" + base64(blob) + "\n"
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import os
from pathlib import Path
import shutil
import subprocess


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _gen_usign(usign: str, pub: Path, sec: Path, comment: str) -> None:
    subprocess.run([usign, "-G", "-s", str(sec), "-p", str(pub), "-c", comment], check=True)


def _gen_python(pub: Path, sec: Path, comment: str) -> None:
    seed = os.urandom(32)
    try:
        from nacl.signing import SigningKey

        pk = bytes(SigningKey(seed).verify_key)
    except ImportError:
        try:
            from cryptography.hazmat.primitives import serialization
            from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        except ImportError as exc:  # pragma: no cover - dependency hint
            raise SystemExit(
                "Need one of: usign in PATH (USIGN=/path/to/usign), PyNaCl (python3-nacl), "
                "or `cryptography` to generate the key pair."
            ) from exc
        sk = Ed25519PrivateKey.from_private_bytes(seed)
        pk = sk.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )

    fp = os.urandom(8)
    secret64 = seed + pk
    checksum = hashlib.sha512(secret64).digest()[:8]
    salt = os.urandom(16)
    secret_blob = (
        b"Ed" + b"BK" + (0).to_bytes(4, "little") + salt + checksum + fp + secret64
    )
    pub_blob = b"Ed" + fp + pk
    assert len(secret_blob) == 104 and len(pub_blob) == 42

    pub.write_text(
        f"untrusted comment: {comment}\n{_b64(pub_blob)}\n", encoding="ascii"
    )
    sec.write_text(
        f"untrusted comment: {comment} private key\n{_b64(secret_blob)}\n",
        encoding="ascii",
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pub", default="ota/release-current.pub", help="public key output")
    ap.add_argument("--secret", required=True, help="secret key output (chmod 600)")
    ap.add_argument("--comment", default="F7005MV3 OTA release key")
    args = ap.parse_args()

    pub, sec = Path(args.pub), Path(args.secret)
    pub.parent.mkdir(parents=True, exist_ok=True)
    sec.parent.mkdir(parents=True, exist_ok=True)
    if pub.exists() or sec.exists():
        raise SystemExit(f"refusing to overwrite existing key material ({pub} / {sec})")

    usign = os.environ.get("USIGN") or shutil.which("usign")
    if usign:
        _gen_usign(usign, pub, sec, args.comment)
        method = f"usign @ {usign}"
    else:
        _gen_python(pub, sec, args.comment)
        method = "python Ed25519 (PyNaCl/cryptography)"
    os.chmod(sec, 0o600)

    raw = base64.b64decode(pub.read_text(encoding="ascii").splitlines()[1])
    print(f"OK [{method}]")
    print(f"  public  : {pub}   (fingerprint {raw[2:10].hex()})")
    print(f"  secret  : {sec}   (chmod 600, DO NOT COMMIT)")
    print("Next steps:")
    print(f"  gh secret set OTA_USIGN_SECRET -R <owner>/<repo> < {sec}")
    print("  gh variable set OTA_ENABLED -R <owner>/<repo> --body true")
    print(f"  git add {pub} && git commit -m 'ota: add release public key' && git push")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
