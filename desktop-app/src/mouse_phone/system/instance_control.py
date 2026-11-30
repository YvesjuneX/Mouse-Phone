"""Canal local para mantener una única instancia de Mouse Phone."""
import socket
import socketserver
import threading

CONTROL_HOST = "127.0.0.1"
CONTROL_PORT = 8766
SHOW_COMMAND = b"show"


class _ControlServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, address, on_show):
        self.on_show = on_show
        super().__init__(address, _ControlHandler)


class _ControlHandler(socketserver.BaseRequestHandler):
    def handle(self) -> None:
        if self.request.recv(16) == SHOW_COMMAND:
            self.server.on_show()
            self.request.sendall(b"ok")


class InstanceControl:
    """Escucha solicitudes locales para mostrar la interfaz existente."""
    def __init__(self, on_show, host: str = CONTROL_HOST, port: int = CONTROL_PORT):
        self._on_show = on_show
        self._host = host
        self._port = port
        self._server = None
        self._thread = None

    @property
    def port(self) -> int:
        return self._server.server_address[1] if self._server else self._port

    def start(self) -> None:
        self._server = _ControlServer((self._host, self._port), self._on_show)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if not self._server:
            return
        self._server.shutdown()
        self._server.server_close()
        self._server = None

    @staticmethod
    def request_show(host: str = CONTROL_HOST, port: int = CONTROL_PORT) -> bool:
        try:
            with socket.create_connection((host, port), timeout=0.5) as client:
                client.sendall(SHOW_COMMAND)
                return client.recv(16) == b"ok"
        except OSError:
            return False
