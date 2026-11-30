"""Anuncio mDNS del servicio Mouse Phone en la red local."""
from contextlib import suppress
import socket

from zeroconf import ServiceInfo, Zeroconf

from mouse_phone.config.settings import PORT

SERVICE_TYPE = "_mousephone._tcp.local."
PROTOCOL_VERSION = "6"


def service_info(ip: str, name: str | None = None) -> ServiceInfo:
    """Construye la información DNS-SD que consumen los móviles."""
    instance_name = name or socket.gethostname()
    return ServiceInfo(
        type_=SERVICE_TYPE,
        name=f"{instance_name}.{SERVICE_TYPE}",
        addresses=[socket.inet_aton(ip)],
        port=PORT,
        properties={"name": instance_name, "version": PROTOCOL_VERSION},
        server=f"{socket.gethostname()}.local.",
    )


class ServiceAnnouncement:
    """Gestiona el ciclo de vida del anuncio mDNS sin afectar al servidor."""
    def __init__(self, ip: str, name: str | None = None, zeroconf_factory=Zeroconf):
        self.info = service_info(ip, name)
        self._zeroconf_factory = zeroconf_factory
        self._zeroconf = None

    def start(self) -> None:
        self._zeroconf = self._zeroconf_factory()
        self._zeroconf.register_service(self.info, allow_name_change=True)
        print(f"Anunciando Mouse Phone mediante mDNS: {self.info.name}")

    def stop(self) -> None:
        if not self._zeroconf:
            return
        with suppress(Exception):
            self._zeroconf.unregister_service(self.info)
        with suppress(Exception):
            self._zeroconf.close()
        self._zeroconf = None
