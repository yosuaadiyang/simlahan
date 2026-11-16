#!/usr/bin/env python3
"""Package explicit native sources and local build outputs without credentials."""
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import zipfile

root = Path(__file__).resolve().parents[2]
mobile = root / "mobile"
target = mobile / "artifacts"
target.mkdir(exist_ok=True)
outputs = {
    "simlahan-1.0.0-android-DEBUG.apk": "android/app/build/outputs/apk/debug/app-debug.apk",
    "simlahan-1.0.0-android-RELEASE-UNSIGNED.apk": "android/app/build/outputs/apk/release/app-release-unsigned.apk",
    "simlahan-1.0.0-android-RELEASE-UNSIGNED.aab": "android/app/build/outputs/bundle/release/app-release.aab",
}
latest = max(
    p.stat().st_mtime for p in (mobile / "android").rglob("*")
    if p.is_file() and not {"build", ".gradle", "contracts", "test", "androidTest", "testFixtures"}.intersection(p.parts)
    and p.suffix in {".kt", ".kts", ".xml", ".properties"}
)
for name, relative in outputs.items():
    source = mobile / relative
    if not source.is_file() or source.stat().st_mtime < latest:
        raise SystemExit(f"Rebuild current Android sources before packaging: {relative}")
    with zipfile.ZipFile(source) as archive:
        if archive.testzip():
            raise SystemExit(f"Invalid archive: {relative}")
    shutil.copy2(source, target / name)

backend = sorted((root / "backend/users").glob("mobile_*.py"))
backend += [root / "backend/users/tests/api/test_mobile.py"]
# Compare with the backend base even after the candidate has been committed.
# A working-tree-only diff would silently omit the mobile URL after commit.
base_commit = subprocess.check_output(
    ["git", "merge-base", "HEAD", "origin/main"], cwd=root, text=True,
).strip()
backend_paths = ["backend/mvj/urls.py"] + [str(p.relative_to(root)) for p in backend]
# Backend regression tests use the same public coordinate fixture as both apps.
# Include it so applying this patch alone also installs its test dependencies.
backend_paths += [str(p.relative_to(root)) for p in sorted((mobile / "contracts").glob("*.json"))]
for source in backend:
    subprocess.run(
        ["git", "ls-files", "--error-unmatch", str(source.relative_to(root))],
        cwd=root, stdout=subprocess.DEVNULL, check=True,
    )
patch = subprocess.run(
    ["git", "diff", "--binary", base_commit, "--", *backend_paths], cwd=root,
    capture_output=True, text=True, check=True,
).stdout
if not patch or 'include("users.mobile_api")' not in patch:
    raise SystemExit("Backend base must precede the native API; verify origin/main.")
(target / "backend-mobile.patch").write_text(patch)

skip = {"build", ".gradle", ".kotlin", ".idea", "DerivedData", "xcuserdata", "artifacts", "__pycache__"}
suffixes = {".kt", ".kts", ".xml", ".swift", ".metal", ".plist", ".xcprivacy", ".pbxproj",
            ".xcscheme", ".json", ".png", ".md", ".py", ".sh", ".properties", ".bat", ".pro"}
sources = [p for p in mobile.rglob("*") if p.is_file() and not p.is_symlink()
           and not skip.intersection(p.relative_to(mobile).parts)
           and (p.suffix in suffixes or p.name in {"gradlew", ".gitignore", ".gitattributes", "gradle-wrapper.jar"})
           and p.name != "local.properties"
           and (p.suffix != ".properties" or p.name in {"gradle.properties", "gradle-wrapper.properties"})
           and (p.suffix != ".json" or "Assets.xcassets" in p.parts or p.parent in {mobile / "contracts", mobile / "store/fixtures"})]
sources += backend + [root / "backend/mvj/urls.py", root / ".github/workflows/mobile-native.yml"]
sources += [root / name for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "NOTICE", "NOTICE.md") if (root / name).is_file()]
hashes = {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(sources)}
with zipfile.ZipFile(target / "simlahan-1.0.0-native-source.zip", "w", zipfile.ZIP_DEFLATED) as archive:
    for source in sorted(sources):
        archive.write(source, str(source.relative_to(root)))
mapping = mobile / "android/app/build/outputs/mapping/release/mapping.txt"
if mapping.exists():
    shutil.copy2(mapping, target / "android-release-mapping.txt")

manifest = {
    "created_utc": datetime.now(timezone.utc).isoformat(),
    "base_commit": base_commit,
    "source_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
    "source_status": "candidate; exact file hashes recorded below; see COVERAGE.md and VALIDATION.md",
    "server": "https://rempang.ptijs.web.id", "application_id": "id.web.ptijs.simlahan",
    "release_signed": False, "ios_archive_included": False, "production_deployed": False,
    "validation_report": "mobile/VALIDATION.md (CI results identify the tested source commit)",
    "source_sha256": hashes,
    "files": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
              for p in sorted(target.iterdir()) if p.is_file() and p.name not in {"manifest.json", "SHA256SUMS"}},
}
(target / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
(target / "SHA256SUMS").write_text("".join(
    hashlib.sha256(p.read_bytes()).hexdigest() + "  " + p.name + "\n"
    for p in sorted(target.iterdir()) if p.is_file() and p.name != "SHA256SUMS"
))
print(f"Created local candidate packages in {target}; release artifacts are unsigned; no IPA was built.")
