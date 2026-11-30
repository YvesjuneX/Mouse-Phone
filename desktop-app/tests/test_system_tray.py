import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mouse_phone.ui.system_tray import SystemTray


class FakeIcon:
    def __init__(self, *_):
        self.ran = False
        self.stopped = False

    def run(self):
        self.ran = True

    def stop(self):
        self.stopped = True


class SystemTrayTests(unittest.TestCase):
    def test_tray_runs_and_can_be_stopped(self):
        tray = SystemTray(lambda: None, lambda: None, icon_factory=FakeIcon)
        tray.start()
        self.assertIsNotNone(tray._icon)
        tray.stop()
        self.assertIsNone(tray._icon)
