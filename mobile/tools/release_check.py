#!/usr/bin/env python3
"""Validate store-release inputs and required secrets before a long build.

Fails fast with a readable message instead of a cryptic signing or upload
error 20 minutes later. Secrets are read from the environment by name and
never printed.
"""

import argparse
import os
import re
import sys

VERSION = re.compile(r"^\d{1,3}(\.\d{1,3}){1,2}$")
# Google Play caps versionCode at 2100000000; App Store build numbers are
# compared numerically, so both use the same plain positive integer.
MAX_BUILD = 2_100_000_000


def problems(version, build, required, environ):
    found = []
    if not VERSION.match(version or ""):
        found.append(f"Versi '{version}' tidak valid. Pakai format seperti 1.0.0.")
    if not (build or "").isdigit() or not 0 < int(build) <= MAX_BUILD:
        found.append(f"Nomor build '{build}' harus bilangan bulat 1–{MAX_BUILD}.")
    missing = [name for name in required if not environ.get(name, "").strip()]
    if missing:
        found.append(
            "Secret belum diisi di Settings → Secrets and variables → Actions: "
            + ", ".join(missing)
        )
    return found


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--version", required=True)
    parser.add_argument("--build", required=True)
    parser.add_argument("--require", nargs="*", action="extend", default=[])
    args = parser.parse_args(argv)
    found = problems(args.version, args.build, args.require, os.environ)
    for message in found:
        print(f"::error::{message}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
