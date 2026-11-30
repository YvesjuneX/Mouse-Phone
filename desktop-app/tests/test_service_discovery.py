import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mouse_phone.system.service_discovery import SERVICE_TYPE, ServiceAnnouncement, service_info


class FakeZeroconf:
    def __init__(self):
        self.registered = []
        self.unregistered = []
        self.closed = False

    def register_service(self, info, allow_name_change):
        self.registered.append((info, allow_name_change))

    def unregister_service(self, info):
        self.unregistered.append(info)

    def close(self):
        self.closed = True


class ServiceDiscoveryTests(unittest.TestCase):
    def test_service_info_has_mouse_phone_type_address_port_and_metadata(self):
        info = service_info("192.168.1.12", "Mi ordenador")

        self.assertEqual(info.type, SERVICE_TYPE)
        self.assertEqual(info.name, "Mi ordenador._mousephone._tcp.local.")
        self.assertEqual(info.parsed_addresses(), ["192.168.1.12"])
        self.assertEqual(info.port, 8765)
        self.assertEqual(info.properties[b"name"], b"Mi ordenador")
        self.assertEqual(info.properties[b"version"], b"6")

    def test_announcement_registers_and_withdraws_the_service(self):
        fake = FakeZeroconf()
        announcement = ServiceAnnouncement("192.168.1.12", "Mi ordenador", zeroconf_factory=lambda: fake)

        announcement.start()
        announcement.stop()

        self.assertEqual(len(fake.registered), 1)
        self.assertTrue(fake.registered[0][1])
        self.assertEqual(fake.unregistered, [announcement.info])
        self.assertTrue(fake.closed)
