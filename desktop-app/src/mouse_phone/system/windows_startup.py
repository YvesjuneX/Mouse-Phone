"""Configuración del inicio automático de Mouse Phone en Windows."""
from pathlib import Path
import subprocess
import sys

try:
    import winreg
except ImportError:  # Facilita ejecutar pruebas fuera de Windows.
    winreg = None

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Mouse Phone"
BACKGROUND_ARGUMENT = "--background"


def launch_command(executable: str | None = None, script: str | None = None, frozen: bool | None = None) -> str:
    """Devuelve una línea de comando correctamente entrecomillada para el Registro."""
    executable = executable or sys.executable
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    if frozen:
        arguments = [executable, BACKGROUND_ARGUMENT]
    else:
        script = script or str(Path(__file__).resolve().parents[3] / "server.py")
        # pythonw no crea una consola al iniciar automáticamente en Windows.
        windowless_python = str(Path(executable).with_name("pythonw.exe"))
        python = windowless_python if Path(windowless_python).exists() else executable
        arguments = [python, script, BACKGROUND_ARGUMENT]
    return subprocess.list2cmdline(arguments)


class WindowsStartup:
    """Lee y modifica únicamente la entrada de inicio del usuario actual."""
    def __init__(self, registry=winreg):
        self._registry = registry

    def _require_windows(self) -> None:
        if self._registry is None:
            raise OSError("El inicio automático solo está disponible en Windows.")

    def enabled(self) -> bool:
        self._require_windows()
        try:
            with self._registry.OpenKey(self._registry.HKEY_CURRENT_USER, RUN_KEY, 0, self._registry.KEY_READ) as key:
                self._registry.QueryValueEx(key, VALUE_NAME)
                return True
        except FileNotFoundError:
            return False

    def set_enabled(self, enabled: bool) -> None:
        self._require_windows()
        if enabled:
            with self._registry.CreateKeyEx(self._registry.HKEY_CURRENT_USER, RUN_KEY, 0, self._registry.KEY_SET_VALUE) as key:
                self._registry.SetValueEx(key, VALUE_NAME, 0, self._registry.REG_SZ, launch_command())
            return
        try:
            with self._registry.OpenKey(self._registry.HKEY_CURRENT_USER, RUN_KEY, 0, self._registry.KEY_SET_VALUE) as key:
                self._registry.DeleteValue(key, VALUE_NAME)
        except FileNotFoundError:
            return
