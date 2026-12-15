import importlib.machinery
import os
import pathlib
import subprocess
import sys
import tempfile
import random
import string
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
LOADER = importlib.machinery.SourceFileLoader("midra_pacman", str(ROOT / "bin/midra-pacman"))
midra = LOADER.load_module()


class TranslationTests(unittest.TestCase):
    def test_update_maps_to_sync_then_reviewed_world_update(self):
        self.assertEqual(midra.translate(["pacman", "-Syu"]), [
            ["emaint", "sync", "-a"],
            ["emerge", "--ask", "--verbose", "--update", "--deep", "--newuse", "@world"],
        ])

    def test_install_search_query_and_removal_keep_portage_confirmation(self):
        self.assertEqual(midra.translate(["pacman", "-S", "app-editors/vim"]), [
            ["emerge", "--ask", "--verbose", "--oneshot", "app-editors/vim"],
        ])
        self.assertEqual(midra.translate(["pacman", "-Ss", "browser"]), [["emerge", "--search", "browser"]])
        self.assertEqual(midra.translate(["pacman", "-Q", "www-client/firefox"]), [["qlist", "-IC", "www-client/firefox"]])
        self.assertEqual(midra.translate(["pacman", "-Rns", "www-client/firefox"]), [
            ["emerge", "--ask", "--verbose", "--depclean", "www-client/firefox"],
        ])

    def test_nonconfirm_flag_does_not_remove_emerge_ask(self):
        plan = midra.translate(["pacman", "-S", "--noconfirm", "app-editors/vim"])
        self.assertIn("--ask", plan[0])

    def test_refuses_root_overrides_local_arch_packages_and_unknown_operations(self):
        for args in (
            ["pacman", "-S", "--root", "/mnt", "app-editors/vim"],
            ["pacman", "-S", "./some-aur-package.pkg.tar.zst"],
            ["pacman", "-U", "x.pkg.tar.zst"],
            ["pacman", "-Scc"],
            ["pacman", "-S", "../../etc/passwd"],
            ["pacman", "-S", "-Syu"],
        ):
            with self.subTest(args=args), self.assertRaises(midra.UsageError):
                midra.translate(args)

    def test_randomized_safe_atoms_remain_single_argv_items(self):
        rng = random.Random(20261215)
        alphabet = string.ascii_lowercase + string.digits + "-_+"
        for _ in range(100):
            atom = "app-misc/" + "".join(rng.choice(alphabet) for _ in range(rng.randint(1, 24)))
            command = midra.translate(["pacman", "-S", atom])[0]
            self.assertEqual(command[-1], atom)
            self.assertIn("--ask", command)

    def test_sync_rejects_ignored_trailing_arguments(self):
        for args in (["pacman", "-Syu", "package"], ["pacman", "-Sy", "package"]):
            with self.subTest(args=args), self.assertRaises(midra.UsageError):
                midra.translate(args)

    def test_default_is_plan_only_and_execute_is_explicit(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "bin/midra-pacman"), "pacman", "-S", "app-editors/vim"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0)
        self.assertIn("Plan: emerge --ask --verbose --oneshot app-editors/vim", result.stdout)
        self.assertEqual(result.stderr, "")

    def test_execution_uses_argv_and_stops_after_first_failure(self):
        with tempfile.TemporaryDirectory() as d:
            log = pathlib.Path(d) / "commands"
            for name, result in (("emaint", 0), ("emerge", 9)):
                script = pathlib.Path(d) / name
                script.write_text(
                    "#!/usr/bin/env python3\n"
                    "import pathlib, sys\n"
                    f"with pathlib.Path({str(log)!r}).open('a') as f: f.write({name!r} + ' ' + ' '.join(sys.argv[1:]) + '\\n')\n"
                    f"raise SystemExit({result})\n"
                )
                script.chmod(0o755)
            run = subprocess.run(
                [sys.executable, str(ROOT / "bin/midra-pacman"), "pacman", "-Syu", "--execute"],
                env=dict(os.environ, MIDRA_BIN_DIR=d), capture_output=True, text=True, check=False,
            )
            self.assertEqual(run.returncode, 9)
            self.assertEqual(log.read_text().splitlines(), [
                "emaint sync -a",
                "emerge --ask --verbose --update --deep --newuse @world",
            ])


if __name__ == "__main__":
    unittest.main()
