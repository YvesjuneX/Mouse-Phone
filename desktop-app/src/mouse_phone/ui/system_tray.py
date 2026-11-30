"""Icono de Mouse Phone en la bandeja del sistema Windows."""
import threading

import pystray
from PIL import Image, ImageDraw


def tray_image() -> Image.Image:
    """Crea un icono simple sin depender de archivos externos."""
    image = Image.new("RGBA", (64, 64), "#101828")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 8, 56, 56), radius=12, fill="#1570ef")
    draw.ellipse((22, 22, 42, 42), fill="#ffffff")
    return image


class SystemTray:
    """Expone acciones explícitas para recuperar o detener el servicio."""
    def __init__(self, on_show, on_exit, icon_factory=pystray.Icon):
        self._on_show = on_show
        self._on_exit = on_exit
        self._icon_factory = icon_factory
        self._icon = None
        self._thread = None

    def start(self) -> None:
        menu = pystray.Menu(
            pystray.MenuItem("Abrir interfaz", lambda _icon, _item: self._on_show(), default=True),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Cerrar Mouse Phone", self._close),
        )
        self._icon = self._icon_factory("mouse-phone", tray_image(), "Mouse Phone", menu)
        self._thread = threading.Thread(target=self._icon.run, daemon=True)
        self._thread.start()

    def _close(self, icon, _item) -> None:
        self._on_exit()
        icon.stop()

    def stop(self) -> None:
        if self._icon:
            self._icon.stop()
            self._icon = None
