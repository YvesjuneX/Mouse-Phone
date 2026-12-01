"""Composición y arranque del servicio de escritorio."""
import asyncio
import socket
import threading

import pyautogui
import websockets

from mouse_phone.config.settings import (
    MAX_CONNECTIONS_PER_SOURCE, MAX_NEW_CONNECTIONS_PER_MINUTE,
    MAX_OPEN_CONNECTIONS, PORT,
)
from mouse_phone.security.pairing import PairingManager
from mouse_phone.security.device_registry import DeviceRegistry
from mouse_phone.security.active_sessions import ActiveSessions
from mouse_phone.security.pairing_rate_limiter import PairingRateLimiter
from mouse_phone.security.network_limits import ConnectionGuard
from mouse_phone.system.network import local_ip
from mouse_phone.system.instance_control import InstanceControl
from mouse_phone.system.processes import stop_previous_server
from mouse_phone.system.service_discovery import ServiceAnnouncement
from mouse_phone.system.windows_startup import BACKGROUND_ARGUMENT, WindowsStartup
from mouse_phone.transport.websocket_server import handle_client
from mouse_phone.ui.desktop_window import DesktopWindow
from mouse_phone.ui.system_tray import SystemTray


class ServerRuntime:
    """Ejecuta asyncio en segundo plano mientras Tkinter controla la ventana."""
    def __init__(self, ip: str, pairing: PairingManager, registry: DeviceRegistry, sessions: ActiveSessions, limiter: PairingRateLimiter, connection_guard: ConnectionGuard):
        self.ip = ip
        self.pairing = pairing
        self.registry = registry
        self.sessions = sessions
        self.limiter = limiter
        self.connection_guard = connection_guard
        self.stop_requested = threading.Event()
        self.ready = threading.Event()
        self.error: Exception | None = None

    async def serve(self) -> None:
        try:
            stop_previous_server(PORT)
            print("Mouse Phone listo")
            print(f"Escuchando en ws://0.0.0.0:{PORT}")
            async def client_handler(websocket):
                await handle_client(websocket, self.pairing, self.registry, self.sessions, self.limiter, self.connection_guard)
            async with websockets.serve(client_handler, "0.0.0.0", PORT, compression=None, max_size=16_384, max_queue=16):
                self.announcement = ServiceAnnouncement(self.ip, self.registry.computer_name(socket.gethostname()))
                try:
                    self.announcement.start()
                except Exception as error:
                    # Una red que bloquee multicast no debe impedir la conexión
                    # manual por IP ni dejar el servicio inutilizable.
                    print(f"No se pudo anunciar Mouse Phone mediante mDNS: {error}")
                self.ready.set()
                while not self.stop_requested.is_set(): await asyncio.sleep(.1)
        except Exception as error:
            self.error = error
            self.ready.set()
        finally:
            if hasattr(self, "announcement"):
                self.announcement.stop()
            self.ready.set()

    def start(self) -> None:
        threading.Thread(target=lambda: asyncio.run(self.serve()), daemon=True).start()
        self.ready.wait()
        if self.error:
            raise RuntimeError("No se pudo iniciar el servidor de Mouse Phone") from self.error

    def stop(self) -> None:
        self.stop_requested.set()

    def set_computer_name(self, name: str) -> str:
        """Persiste el nombre y vuelve a anunciarlo sin detener el servidor."""
        saved_name = self.registry.set_computer_name(name)
        if hasattr(self, "announcement"):
            # Que mDNS no esté disponible no debe impedir guardar el nombre ni
            # actualizar el QR. El servidor WebSocket sigue funcionando igual.
            try:
                self.announcement.stop()
                self.announcement = ServiceAnnouncement(self.ip, saved_name)
                self.announcement.start()
            except Exception as error:
                print(f"No se pudo actualizar el anuncio mDNS: {error}")
        return saved_name


async def main() -> None:
    """Compatibilidad para pruebas o arranque sin interfaz."""
    pairing, registry = PairingManager(), DeviceRegistry()
    sessions, limiter = ActiveSessions(registry), PairingRateLimiter()
    connection_guard = ConnectionGuard(MAX_OPEN_CONNECTIONS, MAX_CONNECTIONS_PER_SOURCE, MAX_NEW_CONNECTIONS_PER_MINUTE)
    stop_previous_server(PORT)
    async with websockets.serve(lambda ws: handle_client(ws, pairing, registry, sessions, limiter, connection_guard), "0.0.0.0", PORT, compression=None, max_size=16_384, max_queue=16):
        await asyncio.Future()


def run() -> None:
    pyautogui.PAUSE = 0; pyautogui.MINIMUM_DURATION = 0
    # Si otra instancia ya presta el servicio, solo pedimos que muestre su UI.
    if InstanceControl.request_show():
        return

    pairing, registry = PairingManager(), DeviceRegistry()
    sessions, limiter = ActiveSessions(registry), PairingRateLimiter()
    connection_guard = ConnectionGuard(MAX_OPEN_CONNECTIONS, MAX_CONNECTIONS_PER_SOURCE, MAX_NEW_CONNECTIONS_PER_MINUTE)
    ip = local_ip()
    runtime = ServerRuntime(ip, pairing, registry, sessions, limiter, connection_guard)
    startup = WindowsStartup()
    show_requested = threading.Event()
    control = InstanceControl(show_requested.set)
    background = BACKGROUND_ARGUMENT in __import__("sys").argv[1:]
    tray = SystemTray(show_requested.set, runtime.stop)

    def show_window(stop_on_close: bool) -> None:
        DesktopWindow(
            ip, pairing, registry, sessions,
            runtime.stop if stop_on_close else lambda: None,
            startup.enabled(), startup.set_enabled, show_requested,
            registry.computer_name(socket.gethostname()), runtime.set_computer_name,
        ).run()

    try:
        control.start()
        runtime.start()
        if background:
            try:
                tray.start()
            except Exception as error:
                # El servicio continúa disponible incluso si Windows no puede
                # mostrar el icono de bandeja por una incidencia puntual.
                print(f"No se pudo mostrar Mouse Phone en la bandeja: {error}")
            while not runtime.stop_requested.is_set():
                if show_requested.wait(0.25):
                    show_requested.clear()
                    show_window(stop_on_close=False)
        else:
            show_window(stop_on_close=True)
    except KeyboardInterrupt:
        runtime.stop()
        print("\nServidor detenido")
    finally:
        runtime.stop()
        control.stop()
        tray.stop()
