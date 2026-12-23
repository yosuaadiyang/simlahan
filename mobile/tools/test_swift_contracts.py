#!/usr/bin/env python3
"""Run Foundation contract tests on macOS/Linux; does not validate SwiftUI."""
from pathlib import Path
import os
import re
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
suites = []
with tempfile.TemporaryDirectory(prefix="simlahan-swift-") as directory:
    folder = Path(directory)
    sources = []
    for original in sorted((root / "ios/Tests").glob("*.swift")):
        # NativeSummaryTests memakai label dan grafik SwiftUI; hanya bisa dijalankan Xcode.
        if original.name == "NativeSummaryTests.swift":
            continue
        tests = original.read_text().replace("@testable import SimLahan", "")
        name = re.search(r"final class (\w+): XCTestCase", tests).group(1)
        cases = re.findall(r"    func (test\w+)\(\)([^\n{]*)", tests)
        entries = []
        for method, signature in cases:
            reference = f"{name}.{method}"
            if "async" in signature:
                reference = f"asyncTest({reference})"
            entries.append(f'("{method}", {reference})')
        suites.append("testCase([" + ",\n".join(entries) + "])")
        source = folder / original.name
        source.write_text(tests)
        sources.append(str(source))
    main = folder / "main.swift"
    main.write_text("import XCTest\nXCTMain([" + ",\n".join(suites) + "])\n")
    binary = folder / "contracts"
    subprocess.run(
        ["swiftc", "-swift-version", "5",
         str(root / "ios/SimLahan/JSONValue.swift"),
         str(root / "ios/SimLahan/NativePayload.swift"),
         str(root / "ios/SimLahan/NativeGeo.swift"),
         str(root / "ios/SimLahan/NativeTiles.swift"),
         str(root / "ios/SimLahan/NativeChartData.swift"),
         str(root / "ios/SimLahan/NativeAPI.swift"),
         str(root / "ios/SimLahan/NativeFileImport.swift"),
         str(root / "ios/SimLahan/NativeMultipart.swift"),
         str(root / "ios/SimLahan/Kawasan.swift"),
         str(root / "ios/SimLahan/GuidedForm.swift"),
         *sources, str(main), "-o", str(binary)], check=True
    )
    subprocess.run([str(binary)], check=True, env={**os.environ, "SIMLAHAN_CONTRACTS_DIR": str(root / "contracts")})
