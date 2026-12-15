import os
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "bin/midra-stage3"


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


if __name__ == "__main__":
    unittest.main()
