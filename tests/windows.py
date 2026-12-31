"""Runs print_pdfs.bat for real, on a Windows computer of GitHub, with a stand-in for the PDF viewer.

Windows protects which program opens PDFs. So a copy of the batch file looks for files that end in .testpdf, and this
sets the program for those. It refuses to run anywhere else. Nothing is printed.

python tests/windows.py
"""

import os
import sys
import tempfile
import unittest
import winreg
from pathlib import Path
from subprocess import DEVNULL, run
from typing import override

SCRIPT = Path(__file__).resolve().parent.parent / "print_pdfs.bat"
COMMAND_LINE = r"C:\Windows\System32\cmd.exe"
TIMEOUT = 120
VIEWER = """
import pathlib, sys
pathlib.Path(__file__).with_name("opened.txt").open("a", encoding="utf-8").write("|".join(sys.argv[1:]) + "\\n")
sys.exit("broken" in sys.argv[1])
"""


def open_files_with(command: str) -> None:
    """Lets this command open files that end in .testpdf, for this user only."""
    keys = {r"Software\Classes\.testpdf": "TestViewer", r"Software\Classes\TestViewer\shell\open\command": command}
    for key, value in keys.items():
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key) as opened:
            winreg.SetValueEx(opened, "", 0, winreg.REG_SZ, value)


class RealBatchFile(unittest.TestCase):
    @override
    def setUp(self) -> None:
        self.code = SCRIPT.read_bytes()
        self.assertEqual(self.code.count(b"*.pdf"), 1)

    def start(self, *names: str) -> tuple[int, str, list[str]]:
        """Runs a copy of the batch file next to these PDFs. Returns its exit code, its output and what was opened."""
        with tempfile.TemporaryDirectory() as temporary:
            viewer, folder = Path(temporary, "viewer.py"), Path(temporary, "my files (1)")
            folder.mkdir()
            viewer.write_text(VIEWER, encoding="utf-8")
            for name in names:
                (folder / name).touch()
            script = folder / SCRIPT.name
            script.write_bytes(self.code.replace(b"*.pdf", b"*.testpdf"))
            open_files_with(f'"{sys.executable}" "{viewer}" "%1" %*')
            done = run(
                [COMMAND_LINE, "/d", "/c", str(script)],
                check=False,
                stdin=DEVNULL,
                capture_output=True,
                text=True,
                encoding="oem",
                timeout=TIMEOUT,
            )
            log = viewer.with_name("opened.txt")
            opened = log.read_text(encoding="utf-8").splitlines() if log.exists() else []
            return done.returncode, done.stdout, [line.removeprefix(f"{folder}\\") for line in opened]

    def test_every_pdf_is_printed_whatever_its_name(self) -> None:
        names = ["a b.testpdf", "c&d.testpdf", "e!f!.testpdf", "g%h%.testpdf", "i(1).testpdf", "j^k.testpdf"]
        code, output, opened = self.start(*names, "other.txt")
        self.assertEqual(sorted(opened), [f"{name}|/p" for name in names], output)
        self.assertIn("have been sent to the printer", output)
        self.assertEqual(code, 0, output)

    def test_a_failure_is_reported_and_the_others_are_still_printed(self) -> None:
        code, output, opened = self.start("a.testpdf", "broken.testpdf", "c.testpdf")
        self.assertEqual(opened, ["a.testpdf|/p", "broken.testpdf|/p", "c.testpdf|/p"], output)
        self.assertIn("At least one PDF could not be opened", output)
        self.assertNotIn("have been sent", output)
        self.assertEqual(code, 1, output)


if __name__ == "__main__":
    if sys.platform != "win32" or os.environ.get("GITHUB_ACTIONS") != "true":
        MESSAGE = "This changes which program opens some files, so it only runs on GitHub's Windows computers."
        raise SystemExit(MESSAGE)
    unittest.main()
