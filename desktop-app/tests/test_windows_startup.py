import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mouse_phone.system.windows_startup import BACKGROUND_ARGUMENT, VALUE_NAME, WindowsStartup, launch_command


class FakeKey:
    def __init__(self, values):
        self.values = values

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


class FakeRegistry:
    HKEY_CURRENT_USER = object()
    KEY_READ = 1
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        self.values = {}

    def OpenKey(self, *_):
        return FakeKey(self.values)

    def CreateKeyEx(self, *_):
        return FakeKey(self.values)

    def QueryValueEx(self, _key, name):
        if name not in self.values:
            raise FileNotFoundError()
        return self.values[name], self.REG_SZ

    def SetValueEx(self, _key, name, _reserved, _kind, value):
        self.values[name] = value

    def DeleteValue(self, _key, name):
        if name not in self.values:
            raise FileNotFoundError()
        del self.values[name]


class WindowsStartupTests(unittest.TestCase):
    def test_command_runs_frozen_application_in_background(self):
        command = launch_command(executable=r"C:\Program Files\Mouse Phone\MousePhone.exe", frozen=True)
        self.assertIn('MousePhone.exe', command)
        self.assertIn(BACKGROUND_ARGUMENT, command)

    def test_source_command_prefers_windowless_python_when_available(self):
        command = launch_command(executable=sys.executable, script=r"C:\Mouse Phone\server.py", frozen=False)
        self.assertIn("pythonw.exe", command.lower())
        self.assertIn(BACKGROUND_ARGUMENT, command)

    def test_enabling_and_disabling_changes_only_mouse_phone_value(self):
        registry = FakeRegistry()
        startup = WindowsStartup(registry)

        self.assertFalse(startup.enabled())
        startup.set_enabled(True)
        self.assertTrue(startup.enabled())
        self.assertIn(BACKGROUND_ARGUMENT, registry.values[VALUE_NAME])
        startup.set_enabled(False)
        self.assertFalse(startup.enabled())
