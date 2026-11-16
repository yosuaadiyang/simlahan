#!/usr/bin/env python3
"""Upload a signed Android App Bundle to a Google Play track.

Uses the Google Play Developer API (androidpublisher v3) with a service
account. The account must be invited in Play Console (Users and permissions)
with "Release apps to testing tracks" (and "Release to production" when the
production track is used). The very first bundle of a new app has to be
uploaded by hand in Play Console; after that this script can take over.

    PLAY_SERVICE_ACCOUNT_JSON='{...}' python3 play_upload.py \
        --package id.web.ptijs.simlahan --bundle app-release.aab \
        --track internal --status draft [--mapping mapping.txt]
"""

import argparse
import json
import os
import sys

API = "https://androidpublisher.googleapis.com/androidpublisher/v3/applications"
UPLOAD = "https://androidpublisher.googleapis.com/upload/androidpublisher/v3/applications"
SCOPE = "https://www.googleapis.com/auth/androidpublisher"
TRACKS = ("internal", "alpha", "beta", "production")
STATUSES = ("draft", "completed")


def authorized_session(info):
    from google.auth.transport.requests import AuthorizedSession
    from google.oauth2 import service_account

    credentials = service_account.Credentials.from_service_account_info(
        info, scopes=[SCOPE]
    )
    return AuthorizedSession(credentials)


def check(response, step):
    if response.status_code >= 400:
        # Google error bodies explain policy problems (draft app, used
        # versionCode, missing permission); show them verbatim.
        raise SystemExit(f"{step} gagal ({response.status_code}): {response.text}")
    return response.json() if response.content else {}


def upload(session, package, bundle, track, status, mapping=None, notes=None):
    base = f"{API}/{package}/edits"
    edit = check(session.post(base, json={}, timeout=60), "Membuka edit")["id"]
    try:
        with open(bundle, "rb") as stream:
            uploaded = check(
                session.post(
                    f"{UPLOAD}/{package}/edits/{edit}/bundles",
                    params={"uploadType": "media"},
                    data=stream,
                    headers={"Content-Type": "application/octet-stream"},
                    timeout=900,
                ),
                "Mengunggah AAB",
            )
        code = uploaded["versionCode"]
        if mapping:
            with open(mapping, "rb") as stream:
                check(
                    session.post(
                        f"{UPLOAD}/{package}/edits/{edit}/apks/{code}"
                        "/deobfuscationFiles/proguard",
                        params={"uploadType": "media"},
                        data=stream,
                        headers={"Content-Type": "application/octet-stream"},
                        timeout=300,
                    ),
                    "Mengunggah mapping R8",
                )
        release = {"versionCodes": [str(code)], "status": status}
        if notes:
            release["releaseNotes"] = [{"language": "id-ID", "text": notes[:500]}]
        check(
            session.put(
                f"{base}/{edit}/tracks/{track}",
                json={"track": track, "releases": [release]},
                timeout=60,
            ),
            f"Mengatur track {track}",
        )
        check(session.post(f"{base}/{edit}:commit", timeout=120), "Menyimpan edit")
    except BaseException:
        try:
            session.delete(f"{base}/{edit}", timeout=60)
        except Exception:
            pass  # The edit expires on its own; keep the original error.
        raise
    return code


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--package", required=True)
    parser.add_argument("--bundle", required=True)
    parser.add_argument("--track", choices=TRACKS, default="internal")
    parser.add_argument("--status", choices=STATUSES, default="draft")
    parser.add_argument("--mapping")
    parser.add_argument("--notes")
    args = parser.parse_args(argv)
    raw = os.environ.get("PLAY_SERVICE_ACCOUNT_JSON", "")
    if not raw.strip():
        raise SystemExit("PLAY_SERVICE_ACCOUNT_JSON kosong.")
    session = authorized_session(json.loads(raw))
    code = upload(
        session,
        args.package,
        args.bundle,
        args.track,
        args.status,
        mapping=args.mapping if args.mapping and os.path.isfile(args.mapping) else None,
        notes=args.notes,
    )
    print(f"versionCode {code} masuk track {args.track} ({args.status}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
