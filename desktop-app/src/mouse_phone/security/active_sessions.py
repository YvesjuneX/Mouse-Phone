"""Registro seguro de conexiones activas, independiente de las listas de acceso."""
import asyncio
import threading
import uuid


class ActiveSessions:
    def __init__(self, registry=None):
        self.registry = registry
        self._lock = threading.Lock()
        self._sessions = {}

    def register(self, device_id: str, name: str, websocket, loop, end_connection=None, max_sessions: int | None = None) -> str | None:
        session_id = uuid.uuid4().hex
        with self._lock:
            if max_sessions is not None and len(self._sessions) >= max_sessions:
                return None
            self._sessions[session_id] = {
                "device_id": device_id,
                "name": name,
                "websocket": websocket,
                "loop": loop,
                "end_connection": end_connection,
            }
        return session_id

    def unregister(self, session_id: str | None) -> None:
        if session_id:
            with self._lock: self._sessions.pop(session_id, None)

    def list(self):
        with self._lock:
            return [(sid, {"device_id": item["device_id"], "name": item["name"]}) for sid, item in self._sessions.items()]

    def end(self, session_id: str) -> bool:
        with self._lock:
            item = self._sessions.pop(session_id, None)
        if not item: return False
        self._close_item(item)
        return True

    def end_for_device(self, device_id: str) -> int:
        """Finaliza todas las sesiones activas de un móvil registrado."""
        with self._lock:
            session_ids = [sid for sid, item in self._sessions.items() if item["device_id"] == device_id]
            items = [self._sessions.pop(sid) for sid in session_ids]
        for item in items:
            self._close_item(item)
        return len(items)

    def _close_item(self, item) -> None:
        revoked = self.registry.revoke_temporary(item["device_id"]) if self.registry else False
        reason = "temporary access ended" if revoked else "ended by computer"
        async def close_connection() -> None:
            if item["end_connection"]:
                await item["end_connection"](reason)
            else:
                await item["websocket"].close(code=4000, reason=reason)

        item["loop"].call_soon_threadsafe(lambda: asyncio.create_task(close_connection()))
