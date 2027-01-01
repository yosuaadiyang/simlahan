"""Tests for the store-release helpers (run: python3 -m unittest discover -s mobile/tools -p 'test_release_tools.py')."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import play_upload
import release_check
import watch_simulator


class Response:
    def __init__(self, status, body):
        self.status_code = status
        self.text = json.dumps(body)
        self.content = self.text.encode()
        self._body = body

    def json(self):
        return self._body


class FakeSession:
    def __init__(self, fail_on=None):
        self.calls = []
        self.fail_on = fail_on

    def _call(self, method, url, **kwargs):
        data = kwargs.get("data")
        body = data.read() if hasattr(data, "read") else kwargs.get("json")
        self.calls.append((method, url, body))
        if self.fail_on and self.fail_on in url:
            return Response(403, {"error": {"message": "denied"}})
        if url.endswith("/edits"):
            return Response(200, {"id": "E1"})
        if url.endswith("/bundles"):
            return Response(200, {"versionCode": 12})
        return Response(200, {})

    def post(self, url, **kwargs):
        return self._call("POST", url, **kwargs)

    def put(self, url, **kwargs):
        return self._call("PUT", url, **kwargs)

    def delete(self, url, **kwargs):
        return self._call("DELETE", url, **kwargs)


class PlayUploadTests(unittest.TestCase):
    def setUp(self):
        folder = Path(tempfile.mkdtemp())
        self.bundle = folder / "app.aab"
        self.bundle.write_bytes(b"AAB")
        self.mapping = folder / "mapping.txt"
        self.mapping.write_bytes(b"MAP")

    def test_uploads_bundle_mapping_and_track_then_commits(self):
        session = FakeSession()
        code = play_upload.upload(
            session, "id.x", self.bundle, "alpha", "draft", mapping=self.mapping
        )
        self.assertEqual(code, 12)
        methods = [(m, url.rsplit("/v3/applications/", 1)[1]) for m, url, _ in session.calls]
        self.assertEqual(
            methods,
            [
                ("POST", "id.x/edits"),
                ("POST", "id.x/edits/E1/bundles"),
                ("POST", "id.x/edits/E1/apks/12/deobfuscationFiles/proguard"),
                ("PUT", "id.x/edits/E1/tracks/alpha"),
                ("POST", "id.x/edits/E1:commit"),
            ],
        )
        self.assertEqual(session.calls[1][2], b"AAB")
        self.assertEqual(
            session.calls[3][2]["releases"], [{"versionCodes": ["12"], "status": "draft"}]
        )

    def test_failed_step_discards_the_edit_and_reports_google_error(self):
        session = FakeSession(fail_on="/tracks/")
        with self.assertRaises(SystemExit) as raised:
            play_upload.upload(session, "id.x", self.bundle, "alpha", "draft")
        self.assertIn("denied", str(raised.exception))
        self.assertEqual(session.calls[-1][0], "DELETE")
        self.assertFalse(any(url.endswith(":commit") for _, url, _ in session.calls))


class WatchSimulatorTests(unittest.TestCase):
    def test_reads_the_last_sample_of_top(self):
        first = "Processes: 9 total\nPhysMem: 1G used.\n\nPID MEM %CPU COMMAND\n7 100M 0.0 SimLahan\n"
        last = (
            "Processes: 9 total\nPhysMem: 13G used (2G wired), 90M unused.\n\nPID    MEM    %CPU COMMAND\n"
            "7      2.5G+  99.1 SimLahan\n812*   640M-  3.0  com.apple.MapKit\n9      900K   0.0  SimLahanUITests-\n"
        )
        memory, processes = watch_simulator.last_sample(first + last)
        self.assertEqual(memory, "PhysMem: 13G used (2G wired), 90M unused.")
        self.assertEqual([row[0] for row in processes], [7, 812, 9])
        self.assertEqual(processes[0], (7, 2560.0, 99.1, "SimLahan"))
        self.assertLess(processes[2][1], 1)

    def test_no_output_is_not_an_error(self):
        self.assertEqual(watch_simulator.last_sample(""), ("", []))
        self.assertEqual(watch_simulator.Watcher("SimLahan", 2048, 3500).check("", []), "")

    def test_names_the_process_that_grows_without_limit(self):
        watcher = watch_simulator.Watcher("SimLahan", 2048, 3500)
        watcher.stack = lambda pid: None
        self.assertEqual(watcher.check("", [(7, 900.0, 99.0, "SimLahan"), (8, 2900.0, 1.0, "SimRenderServer")]), "")
        self.assertIn("SimLahan memakai 2100 MB", watcher.check("", [(7, 2100.0, 5.0, "SimLahan")]))
        self.assertIn("SimRenderServer", watcher.check("", [(8, 3600.0, 1.0, "SimRenderServer")]))

    def test_pauses_photo_analysis_while_the_tests_run(self):
        idler, app = (subprocess.Popen(["sleep", "30"]) for _ in range(2))
        watcher = watch_simulator.Watcher("SimLahan", 2048, 3500)
        rows = [(idler.pid, 90.0, 138.0, "mediaanalysisd"), (app.pid, 90.0, 60.0, "SimLahan")]
        try:
            self.assertEqual(watcher.check("", rows), "")
            self.assertEqual(watcher.paused, {idler.pid})
            _, status = os.waitpid(idler.pid, os.WUNTRACED)
            self.assertTrue(os.WIFSTOPPED(status))
            watcher.resume()
        finally:
            for process in (idler, app):
                process.kill()
                process.wait()

    def test_passes_on_the_result_and_ends_a_run_that_takes_too_long(self):
        with tempfile.TemporaryDirectory() as folder:
            tool, log = [sys.executable, watch_simulator.__file__, "--every", "0.2"], Path(folder) / "log"
            done = subprocess.run([*tool, "--log", str(log), "--", "sh", "-c", "echo hasil; exit 65"], capture_output=True, text=True)
            self.assertEqual((done.returncode, log.read_text()), (65, "hasil\n"))
            late = subprocess.run([*tool, "--minutes", "0", "--log", str(log), "--", "sleep", "30"], capture_output=True, text=True)
            self.assertEqual(late.returncode, 1)
            self.assertIn("::error::Tes iPhone dihentikan", late.stdout)

    def test_tells_a_silent_simulator_from_a_failed_test(self):
        with tempfile.TemporaryDirectory() as folder:
            tool = [sys.executable, watch_simulator.__file__, "--every", "0.2", "--quiet-minutes", "0.02"]
            tool += ["--log", str(Path(folder) / "log")]
            silent = subprocess.run([*tool, "--", "sh", "-c", "echo mulai; sleep 30"], capture_output=True, text=True)
            self.assertEqual(silent.returncode, watch_simulator.SIMULATOR_FAULT)
            self.assertIn("::warning::Tes iPhone dihentikan: simulator tidak menjawab", silent.stdout)
            steps = "for i in 1 2 3 4 5 6; do echo $i; sleep 0.4; done; exit 65"
            busy = subprocess.run([*tool, "--", "sh", "-c", steps], capture_output=True)
            self.assertEqual(busy.returncode, 65)

    def test_a_simulator_fault_never_hides_a_failed_test(self):
        not_ready = "echo 'Runner (9) encountered an error (The test runner failed to initialize for UI testing. (AX))'; exit 65"
        failed = "echo \"Test Case '-[A b]' failed (0.1 seconds).\"; "
        with tempfile.TemporaryDirectory() as folder:
            tool = [sys.executable, watch_simulator.__file__, "--every", "0.2", "--log", str(Path(folder) / "log"), "--", "sh", "-c"]
            for steps, status in ((not_ready, watch_simulator.SIMULATOR_FAULT), (failed + not_ready, 65)):
                self.assertEqual(subprocess.run([*tool, steps], capture_output=True).returncode, status)
            tool[2:2] = ["--quiet-minutes", "0.02"]
            self.assertEqual(subprocess.run([*tool, failed + "sleep 30"], capture_output=True).returncode, 1)


class ReleaseCheckTests(unittest.TestCase):
    def test_valid_inputs_pass(self):
        self.assertEqual(release_check.problems("1.0.0", "7", ["A"], {"A": "x"}), [])

    def test_reports_bad_version_build_and_missing_secrets(self):
        found = release_check.problems("v1", "0", ["A", "B"], {"A": " "})
        self.assertEqual(len(found), 3)
        self.assertIn("A, B", found[2])


if __name__ == "__main__":
    unittest.main()
