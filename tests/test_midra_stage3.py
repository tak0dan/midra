import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import io
import importlib.machinery
import urllib.parse
import unittest
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bin/midra-stage3"
LOADER = importlib.machinery.SourceFileLoader("midra_stage3", str(SCRIPT))
midra = LOADER.load_module()


def fixtures(root, member="etc/midra-fixture"):
    archive = root / "stage3-fixture.tar.xz"
    with tarfile.open(archive, "w:xz") as tf:
        info = tarfile.TarInfo(member)
        data = b"fixture\n"
        import io
        info.size = len(data)
        tf.addfile(info, io.BytesIO(data))
    signature = root / "stage3-fixture.tar.xz.asc"
    keyring = root / "trustedkeys.gpg"
    signature.write_text("test")
    keyring.write_text("test")
    fakebin = root / "bin"
    fakebin.mkdir()
    gpgv = fakebin / "gpgv"
    gpgv.write_text("#!/bin/sh\nexit 0\n")
    gpgv.chmod(0o755)
    return archive, signature, keyring, fakebin


def run(root, archive, signature, keyring, fakebin, *extra):
    target = root / "target"
    target.mkdir(exist_ok=True)
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--archive", str(archive), "--signature", str(signature),
         "--keyring", str(keyring), "--target", str(target), *extra],
        env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True, check=False,
    ), target


class Stage3Tests(unittest.TestCase):
    def test_plan_is_read_only_and_extract_writes_inside_temp_target(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            archive, signature, keyring, fakebin = fixtures(root)
            result, target = run(root, archive, signature, keyring, fakebin)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Plan only:", result.stdout)
            self.assertEqual(list(target.iterdir()), [])
            result, target = run(root, archive, signature, keyring, fakebin, "--extract")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((target / "etc/midra-fixture").read_text(), "fixture\n")

    def test_bad_signature_path_traversal_and_nonempty_target_are_refused(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            archive, signature, keyring, fakebin = fixtures(root, "../escape")
            result, target = run(root, archive, signature, keyring, fakebin, "--extract")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("unsafe archive member path", result.stderr)
            (target / "keep").touch()
            result, _ = run(root, archive, signature, keyring, fakebin)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("target must be empty", result.stderr)

            badbin = root / "badbin"
            badbin.mkdir()
            gpgv = badbin / "gpgv"
            gpgv.write_text("#!/bin/sh\nexit 1\n")
            gpgv.chmod(0o755)
            (target / "keep").unlink()
            result, _ = run(root, archive, signature, keyring, badbin, "--extract")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("signature verification failed", result.stderr)

    def test_outside_tmp_target_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            archive, signature, keyring, fakebin = fixtures(root)
            # /var/tmp is intentionally outside /tmp for this prototype.
            outside = pathlib.Path("/var/tmp/midra-outside-prototype")
            outside.mkdir(exist_ok=True)
            try:
                result = subprocess.run(
                    [sys.executable, str(SCRIPT), "--archive", str(archive), "--signature", str(signature),
                     "--keyring", str(keyring), "--target", str(outside)],
                    env=dict(os.environ, PATH=f"{fakebin}:/usr/bin:/bin"), capture_output=True, text=True, check=False,
                )
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("restricted to directories below", result.stderr)
            finally:
                outside.rmdir()


class Response:
    def __init__(self, data, length=None, status=200):
        self.status = status
        self.stream = io.BytesIO(data)
        self.headers = {} if length is None else {"Content-Length": str(length)}
    def __enter__(self): return self
    def __exit__(self, *_): self.stream.close()
    def read(self, size=-1): return self.stream.read(size)


class FetchTests(unittest.TestCase):
    pointer = (b"-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n"
               b"# Latest as of Mon, 21 Dec 2026 14:00:00 +0000\n# ts=1797861600\n"
               b"stage3-amd64-openrc-20261220T170102Z.tar.xz 278708540\n"
               b"-----BEGIN PGP SIGNATURE-----\n"
               b"iQFPBAEBCAA5FiEEU05CCatJ7uHBnZYWLERpXbn2BD0FAmspMSEbFIAAAAAABAAO\n"
               b"bWFudTIsMi41KzEuMTIsMiwyAAoJECxEaV259gQ9azgIAJuoBhrmKrQwoBSyt7ku\n"
               b"mNTIhc9oY4fTvRRMIs9EnXtxP7Bw1Fx3kziB8cxZn80o6AfqD4Nsk4PqhC3/Jw3h\n"
               b"5+GtPEt9esjLhKRWCJnCS3LTcMbZ/MQHw+krRxB+ofMNTy243tolzAMGOCbfFOCW\n"
               b"pUcal9KEoerV68C99b1B0IWLrpHfWh4PKxP56WxxHoAmOH9LjaZCp4zFB9LT7Jcf\n"
               b"EFfZmf17uHMKm1gEyJpIeRFLx9K601OOBHtgYpEPo8lcMnaiBwjOi4NZXUo3CYZb\n"
               b"UbvkwljXYy25laCyCiEG1bwODH9VA62sLcZSsHkMvUNhsiBr5Sy+cV3h2wEM6gzG\n"
               b"ajs=\n=oYhv\n-----END PGP SIGNATURE-----\n")
    archive = b"archive!"
    signature = b"detached-signature"

    def fixture(self, root, *, gpg=0, responses=None):
        keyring = root / "trusted.gpg"
        keyring.write_bytes(b"trusted-keyring")
        fakebin = root / "bin"
        fakebin.mkdir(exist_ok=True)
        log = root / "gpgv.log"
        cmd = fakebin / "gpgv"
        cmd.write_text("#!/bin/sh\nprintf '%s\\n' \"$*\" >> " + str(log) + "\nexit " + str(gpg) + "\n")
        cmd.chmod(0o755)
        pointer = (b"-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n"
                   b"# latest\nstage3-amd64-openrc-20261220T170102Z.tar.xz 8\n"
                   b"-----BEGIN PGP SIGNATURE-----\nfake\n-----END PGP SIGNATURE-----\n")
        mapping = responses or {
            midra.POINTER: pointer,
            "stage3-amd64-openrc-20261220T170102Z.tar.xz": self.archive,
            "stage3-amd64-openrc-20261220T170102Z.tar.xz.asc": self.signature,
        }
        def opener(url, timeout):
            self.assertEqual(timeout, midra.HTTP_TIMEOUT)
            parsed = urllib.parse.urlsplit(url)
            self.assertEqual(parsed.scheme, "https")
            self.assertEqual(parsed.hostname, "distfiles.gentoo.org")
            self.assertEqual(parsed.path.rsplit("/", 1)[0], "/releases/amd64/autobuilds/current-stage3-amd64-openrc")
            path = parsed.path.rsplit("/", 1)[1]
            if path not in mapping:
                raise AssertionError(f"unexpected fetch: {url}")
            value = mapping[path]
            if isinstance(value, Exception): raise value
            return Response(value)
        return keyring, fakebin, log, opener

    def test_signed_current_fetch_verifies_pointer_and_archive_then_cleans(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            keyring, fakebin, log, opener = self.fixture(root)
            with mock.patch.object(midra.shutil, "which", return_value=str(fakebin / "gpgv")), mock.patch.dict(os.environ, PATH=str(fakebin)):
                with midra.fetch_current(keyring, opener=opener) as (archive, signature):
                    self.assertEqual(archive.read_bytes(), self.archive)
                    self.assertEqual(signature.read_bytes(), self.signature)
                    stage = archive.parent
                    self.assertIn("--keyring", log.read_text())
                    self.assertIn(str(keyring), log.read_text())
                self.assertFalse(stage.exists())

    def test_exact_official_pointer_url_is_requested(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            keyring, fakebin, _log, opener = self.fixture(root)
            requests = []
            def recording(url, timeout):
                requests.append(url)
                return opener(url, timeout)
            with mock.patch.object(midra.shutil, "which", return_value=str(fakebin / "gpgv")), mock.patch.dict(os.environ, PATH=str(fakebin)):
                with midra.fetch_current(keyring, opener=recording): pass
            self.assertEqual(requests[0], "https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-openrc/latest-stage3-amd64-openrc.txt")
            self.assertEqual(requests[1], "https://distfiles.gentoo.org/releases/amd64/autobuilds/current-stage3-amd64-openrc/stage3-amd64-openrc-20261220T170102Z.tar.xz")
            self.assertEqual(requests[2], requests[1] + ".asc")

    def test_bad_signed_pointer_shapes_fail_closed(self):
        bad = [b"", b"x y\nextra row 3\n",
               b"../escape.tar.xz 8\n", b"20261220T170102Z/stage3-amd64-systemd-20261220T170102Z.tar.xz 8\n",
               b"20261220T170102Z/stage3-amd64-openrc-20261220T170102Z.tar.xz 0\n",
               b"20261220T170102Z/stage3-amd64-openrc-20261220T170102Z.tar.xz 2147483649\n",
               b"20261220T170102Z/stage3-amd64-openrc-20261220T170102Z.tar.xz nope\n"]
        for value in bad:
            with self.subTest(value=value[:32]), self.assertRaises(SystemExit):
                midra.parse_pointer(value)

    def test_captured_official_pointer_shape_parses_timestamped_filename_and_size(self):
        self.assertEqual(midra.parse_pointer(self.pointer),
                         ("stage3-amd64-openrc-20261220T170102Z.tar.xz", 278708540))

    def test_pointer_signature_failure_cleans_temp_downloads(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            keyring, fakebin, _log, opener = self.fixture(root, gpg=1)
            with mock.patch.object(midra.shutil, "which", return_value=str(fakebin / "gpgv")), mock.patch.dict(os.environ, PATH=str(fakebin)):
                with self.assertRaises(SystemExit), midra.fetch_current(keyring, opener=opener): pass
            self.assertEqual(list(root.glob("midra-stage3-*")), [])

    def test_detached_archive_signature_failure_after_valid_pointer_cleans(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            keyring, fakebin, log, opener = self.fixture(root)
            second = root / "second-gpgv-call"
            fakebin.joinpath("gpgv").write_text(
                "#!/bin/sh\n"
                f"if [ -e {second} ]; then exit 1; fi\n"
                f"/usr/bin/touch {second}\nexit 0\n"
            )
            fakebin.joinpath("gpgv").chmod(0o755)
            with mock.patch.object(midra.shutil, "which", return_value=str(fakebin / "gpgv")), mock.patch.dict(os.environ, PATH=str(fakebin)):
                with self.assertRaises(SystemExit), midra.fetch_current(keyring, opener=opener): pass
            self.assertTrue(second.is_file())
            self.assertEqual(list(root.glob("midra-stage3-*")), [])

    def test_truncated_oversized_content_length_and_http_failures_clean(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            keyring, fakebin, _log, _default_opener = self.fixture(root)
            pointer = (b"-----BEGIN PGP SIGNED MESSAGE-----\nHash: SHA256\n\n"
                       b"stage3-amd64-openrc-20261220T170102Z.tar.xz 8\n"
                       b"-----BEGIN PGP SIGNATURE-----\nfake\n-----END PGP SIGNATURE-----\n")
            mapping = {midra.POINTER: pointer,
                       "stage3-amd64-openrc-20261220T170102Z.tar.xz": b"short",
                       "stage3-amd64-openrc-20261220T170102Z.tar.xz.asc": self.signature}
            scenarios = (
                ("truncated", Response(b"short", length=8)),
                ("body-exceeds-signed-size", Response(b"123456789")),
                ("oversized-body", Response(b"123456789", length=9)),
                ("invalid-content-length", Response(b"archive!", length="eight")),
                ("oversized-content-length", Response(b"archive!", length=midra.MAX_STAGE3 + 1)),
                ("http-status", Response(b"", status=404)),
            )
            for name, bad_response in scenarios:
                with self.subTest(name=name):
                    def broken(url, timeout):
                        path = urllib.parse.urlsplit(url).path.rsplit("/", 1)[1]
                        if path == midra.POINTER:
                            return Response(pointer)
                        if path.endswith(".asc"):
                            return Response(self.signature)
                        return bad_response
                    with mock.patch.object(midra.shutil, "which", return_value=str(fakebin / "gpgv")), mock.patch.dict(os.environ, PATH=str(fakebin)):
                        with self.assertRaises(SystemExit), midra.fetch_current(keyring, opener=broken): pass
                    self.assertEqual(list(root.glob("midra-stage3-*")), [])


if __name__ == "__main__":
    unittest.main()
