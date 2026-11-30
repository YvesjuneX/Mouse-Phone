import threading
import time
import unittest

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mouse_phone.system.instance_control import InstanceControl


class InstanceControlTests(unittest.TestCase):
    def test_existing_instance_receives_show_request(self):
        shown = threading.Event()
        control = InstanceControl(shown.set, port=0)
        control.start()
        try:
            self.assertTrue(InstanceControl.request_show(port=control.port))
            self.assertTrue(shown.wait(1))
        finally:
            control.stop()

    def test_missing_instance_returns_false_without_waiting(self):
        started = time.monotonic()
        self.assertFalse(InstanceControl.request_show(port=1))
        self.assertLess(time.monotonic() - started, 1)
