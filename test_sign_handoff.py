"""Checks for the old chalkboard board turning itself into the green room clock.

sign/led/code.py runs on a small board, so the one function that does the
switch (become_green_room_clock) is lifted out and run here against stand-ins
for the Wi-Fi and the website, in a scratch folder that plays the board's drive.
They prove: the clock's files land, the Wi-Fi lines in settings.toml are left
exactly as they were, and a download that fails changes nothing on the board.
Run: python -m unittest test_sign_handoff
"""
import ast
import os
import pathlib
import tempfile
import types
import unittest

HERE = pathlib.Path(__file__).parent
SIGN = HERE / "sign" / "led" / "code.py"
CLOCK = HERE / "timer" / "led"
WIFI = 'CIRCUITPY_WIFI_SSID = "club"\nCIRCUITPY_WIFI_PASSWORD = "not-the-real-one"\nSIGN_HEIGHT = 128'


class Restarted(Exception):
    pass


def restart():
    raise Restarted()


class Reply:
    def __init__(self, body):
        self.status_code = 200 if body is not None else 404
        self.content = body or b""

    def close(self):
        pass


def run(site):
    """Run the switch in the current folder with `site` as the website's files."""
    tree = ast.parse(SIGN.read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "become_green_room_clock"]
    keep += [n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") in ("CLOCK_SITE", "CLOCK_FILES")]
    anything = types.SimpleNamespace(
        radio=types.SimpleNamespace(connect=lambda *a, **k: None),
        get_radio_socketpool=lambda r: None,
        get_radio_ssl_context=lambda r: types.SimpleNamespace(load_verify_locations=lambda **k: None),
    )

    def get(url):
        assert url.startswith("https://staff.sisyphusbrewing.com/timer/led/")
        return Reply(site.get(url.split("/")[-1].split("?")[0]))

    import time

    space = {
        "os": os, "time": types.SimpleNamespace(monotonic_ns=time.monotonic_ns),
        "wifi": anything, "adafruit_connection_manager": anything,
        "adafruit_requests": types.SimpleNamespace(Session=lambda p, s: types.SimpleNamespace(get=get)),
        "microcontroller": types.SimpleNamespace(reset=restart),
    }
    exec(compile(ast.Module(keep[1:] + keep[:1], []), str(SIGN), "exec"), space)
    space["become_green_room_clock"]()


class Handoff(unittest.TestCase):
    def setUp(self):
        self.old = os.getcwd()
        self.dir = tempfile.TemporaryDirectory()
        os.chdir(self.dir.name)
        for name, text in (("settings.toml", WIFI), ("roots.pem", "x"), ("code.py", "sign"), ("boot.py", "sign boot")):
            pathlib.Path(name).write_text(text)
        self.site = {n: (CLOCK / n).read_bytes() for n in ("kevin.py", "boot.py", "code.py")}

    def tearDown(self):
        os.chdir(self.old)
        self.dir.cleanup()

    def test_board_becomes_the_green_room_clock(self):
        with self.assertRaises(Restarted):
            run(self.site)
        for n in self.site:
            self.assertEqual(pathlib.Path(n).read_bytes(), self.site[n])
        text = pathlib.Path("settings.toml").read_text()
        self.assertTrue(text.startswith(WIFI + "\n"))
        self.assertEqual(text.count('CLOCK_ROOM = "green"'), 1)
        self.assertEqual(sorted(os.listdir(".")), ["boot.py", "code.py", "kevin.py", "roots.pem", "settings.toml"])

    def test_a_second_run_does_not_add_the_line_twice(self):
        for _ in range(2):
            with self.assertRaises(Restarted):
                run(self.site)
        self.assertEqual(pathlib.Path("settings.toml").read_text().count("CLOCK_ROOM"), 1)

    def test_a_missing_or_broken_file_changes_nothing(self):
        for bad in (None, b"def broken(:\n"):
            site = dict(self.site, **{"code.py": bad})
            with self.assertRaises(Exception) as caught:
                run(site)
            self.assertNotIsInstance(caught.exception, Restarted)
            self.assertEqual(pathlib.Path("code.py").read_text(), "sign")
            self.assertEqual(pathlib.Path("boot.py").read_text(), "sign boot")
            self.assertEqual(pathlib.Path("settings.toml").read_text(), WIFI)

    def test_only_a_board_set_up_as_the_square_switches(self):
        text = SIGN.read_text()
        self.assertIn("if SQUARE:\n    try:\n        become_green_room_clock()", text)
        self.assertLess(text.index("become_green_room_clock()\n    except"), text.index("matrix = Matrix("))


if __name__ == "__main__":
    unittest.main()
