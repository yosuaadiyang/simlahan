#!/usr/bin/env python3
"""Publish bounded compiler/test diagnostics in GitHub job annotations."""
import argparse
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET


def diagnostics(log, results):
    lines = log.read_text(errors="replace").splitlines() if log.is_file() else []
    pattern = re.compile(
        r":\d+(?::\d+)?: error:|^error:|^e: |^failure:|^\* What went wrong"
        r"|^\s*> (?!Task |Configure project |Run with |Get more help)|Exception:|^Caused by:"
        r"|^Execution failed|^Testing failed:|^\*\* .* FAILED \*\*"
        r"|^> Task .* FAILED$",
        re.IGNORECASE,
    )
    messages = []
    for folder in results:
        if not folder.exists():
            continue
        for file in sorted(folder.rglob("TEST-*.xml")):
            try:
                root = ET.parse(file).getroot()
            except ET.ParseError:
                continue
            for case in root.iter("testcase"):
                for failure in list(case.findall("failure")) + list(case.findall("error")):
                    messages.append(
                        f"{case.get('classname')}.{case.get('name')}: "
                        + (failure.get("message") or failure.text or "Test failed")[:1800]
                    )
    matched = [line for line in lines if pattern.search(line)]
    root = re.compile(r"Could not (GET|HEAD)|Received status code|PKIX|timed out|Connection refused", re.IGNORECASE)
    messages += [line for line in matched if root.search(line)]
    messages += matched
    # Preserve useful context if an external tool exits without an error prefix.
    return list(dict.fromkeys(messages or lines[-15:]))[:30]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--status", type=int, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--results", type=Path, action="append", default=[])
    parser.add_argument("--xcresult-summary", type=Path)
    args = parser.parse_args()
    counts = {"tests": 0, "failures": 0, "skipped": 0}
    for folder in args.results:
        for file in sorted(folder.rglob("TEST-*.xml")):
            root = ET.parse(file).getroot()
            for case in root.iter("testcase"):
                counts["tests"] += 1
                counts["failures"] += int(case.find("failure") is not None or case.find("error") is not None)
                counts["skipped"] += int(case.find("skipped") is not None)
    if args.xcresult_summary:
        import json
        result = json.loads(args.xcresult_summary.read_text())
        counts = {"tests": result["totalTestCount"], "failures": result["failedTests"], "skipped": result["skippedTests"]}
    test_summary = ""
    if counts["tests"]:
        test_summary = f"{counts['tests']} tests, {counts['failures']} failures, {counts['skipped']} skipped."
        print("::notice::" + test_summary)
    messages = diagnostics(args.log, args.results) if args.status else []
    # The public job page shows at most ten annotations; retain root causes.
    for message in messages[:8]:
        escaped = message[:2000].replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print(f"::error::{escaped}")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with Path(summary).open("a") as stream:
            stream.write(f"### {args.title}\n\nExit status: `{args.status}`.\n\n")
            if test_summary:
                stream.write(test_summary + "\n\n")
            if messages:
                text = "\n".join(messages).replace("```", "'''")
                stream.write("```text\n" + text + "\n```\n")


if __name__ == "__main__":
    main()
