"""Interfaz local de Windows para emparejar y gestionar Mouse Phone."""
import base64
from io import BytesIO
import tkinter as tk
from tkinter import messagebox, ttk
from urllib.parse import urlencode

import qrcode
from PIL import ImageTk

from mouse_phone.config.settings import PORT
from mouse_phone.security.active_sessions import ActiveSessions
from mouse_phone.security.device_registry import DeviceRegistry
from mouse_phone.security.pairing import PairingManager


STATE_LABELS = {
    "trusted": "Confiar",
    "temporary": "Temporal",
    "blocked": "Bloquear",
    "unregistered": "Sin registrar",
}


class DesktopWindow:
    def __init__(
        self, ip: str, pairing: PairingManager, registry: DeviceRegistry,
        sessions: ActiveSessions, on_close, startup_enabled, on_startup_changed,
        show_requested=None, computer_name="", on_computer_name_changed=None,
    ):
        self.ip, self.pairing, self.registry, self.sessions, self.on_close = ip, pairing, registry, sessions, on_close
        self.on_startup_changed, self.show_requested = on_startup_changed, show_requested
        self.on_computer_name_changed = on_computer_name_changed
        self.current_view = "home"
        self.selected_device_id = None

        self.root = tk.Tk()
        self.root.title("Mouse Phone")
        self.root.resizable(False, False)
        self.root.configure(background="#101828")
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self._configure_styles()

        self.frame = tk.Frame(self.root, bg="#101828", padx=28, pady=20)
        self.frame.pack()
        self._build_header()
        self.content = tk.Frame(self.frame, bg="#101828")
        self.content.pack(fill="both", expand=True, pady=(16, 0))

        self.startup_enabled = tk.BooleanVar(value=startup_enabled)
        self.computer_name = tk.StringVar(value=computer_name)
        self.minutes = tk.StringVar(value=str(registry.temporary_minutes()))
        self.state_filter = tk.StringVar(value="all")
        self.online_only = tk.BooleanVar(value=False)

        self.show_home()
        self.refresh()
        self.check_show_request()

    def _configure_styles(self) -> None:
        style = ttk.Style(self.root)
        style.configure("Device.Treeview", rowheight=32, font=("Segoe UI", 10))
        style.configure("Device.Treeview.Heading", font=("Segoe UI", 9, "bold"))

    def _build_header(self) -> None:
        header = tk.Frame(self.frame, bg="#101828")
        header.pack(fill="x")
        tk.Label(header, text="Mouse Phone", font=("Segoe UI", 22, "bold"), fg="white", bg="#101828").pack(side="left")
        navigation = tk.Frame(header, bg="#101828")
        navigation.pack(side="right")
        ttk.Button(navigation, text="⚙ Configuración", command=self.show_settings).pack(side="right", padx=(6, 0))
        ttk.Button(navigation, text="Gestionar dispositivos", command=self.show_devices).pack(side="right")

    def _clear_content(self) -> None:
        for child in self.content.winfo_children():
            child.destroy()

    def _view_title(self, title: str, subtitle: str = "") -> None:
        tk.Label(self.content, text=title, font=("Segoe UI", 16, "bold"), fg="white", bg="#101828").pack(anchor="w", pady=(0, 4))
        if subtitle:
            tk.Label(self.content, text=subtitle, font=("Segoe UI", 10), fg="#aebbd1", bg="#101828", wraplength=430, justify="left").pack(anchor="w", pady=(0, 12))

    def show_home(self) -> None:
        self.current_view = "home"
        self._clear_content()
        tk.Label(self.content, text=f"IP del ordenador: {self.ip}", font=("Segoe UI", 10), fg="#aebbd1", bg="#101828").pack(pady=(0, 14))
        self.qr_label = tk.Label(self.content, bg="white", padx=10, pady=10)
        self.qr_label.pack()
        tk.Label(self.content, text="Código temporal", font=("Segoe UI", 10, "bold"), fg="#aebbd1", bg="#101828").pack(pady=(16, 2))
        self.code_label = tk.Label(self.content, font=("Consolas", 25, "bold"), fg="#84caff", bg="#101828")
        self.code_label.pack()
        self.timer_label = tk.Label(self.content, font=("Segoe UI", 9), fg="#98a2b3", bg="#101828")
        self.timer_label.pack(pady=(4, 0))
        tk.Label(self.content, text="Escanea el QR desde el móvil o escribe el código para emparejarlo.", font=("Segoe UI", 9), fg="#98a2b3", bg="#101828").pack(pady=(6, 0))
        tk.Button(self.content, text="↻  Generar un código nuevo", command=self.regenerate, bg="#1570ef", activebackground="#175cd3", activeforeground="white", fg="white", relief="flat", font=("Segoe UI", 10, "bold"), padx=18, pady=10, cursor="hand2").pack(pady=(18, 0))

    def show_devices(self) -> None:
        self.current_view = "devices"
        self._clear_content()
        title_row = tk.Frame(self.content, bg="#101828")
        title_row.pack(fill="x", pady=(0, 8))
        tk.Label(title_row, text="Gestionar dispositivos", font=("Segoe UI", 16, "bold"), fg="white", bg="#101828").pack(side="left")
        ttk.Button(title_row, text="?", width=3, command=self.show_access_help).pack(side="right")
        tk.Label(self.content, text="Filtra los móviles registrados y sus conexiones activas. Los filtros de lista se combinan con “Solo conectados”.", font=("Segoe UI", 9), fg="#aebbd1", bg="#101828", wraplength=430, justify="left").pack(anchor="w", pady=(0, 10))

        filters = tk.Frame(self.content, bg="#101828")
        filters.pack(fill="x", pady=(0, 10))
        for label, value in (("Todos", "all"), ("Confiar", "trusted"), ("Temporal", "temporary"), ("Bloquear", "blocked")):
            ttk.Radiobutton(filters, text=label, value=value, variable=self.state_filter, command=self.render_devices).pack(side="left", padx=(0, 5))
        ttk.Checkbutton(filters, text="Solo conectados", variable=self.online_only, command=self.render_devices).pack(side="left", padx=(4, 0))

        table_frame = tk.Frame(self.content, bg="#101828")
        table_frame.pack(fill="both", expand=True)
        columns = ("name", "state", "connection")
        self.device_table = ttk.Treeview(table_frame, columns=columns, show="headings", height=9, style="Device.Treeview", selectmode="browse")
        self.device_table.heading("name", text="Dispositivo")
        self.device_table.heading("state", text="Lista")
        self.device_table.heading("connection", text="Conexión")
        self.device_table.column("name", width=205, anchor="w")
        self.device_table.column("state", width=95, anchor="center")
        self.device_table.column("connection", width=100, anchor="center")
        self.device_table.tag_configure("online", foreground="#16803c")
        self.device_table.pack(side="left", fill="both", expand=True)
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.device_table.yview)
        scrollbar.pack(side="right", fill="y")
        self.device_table.configure(yscrollcommand=scrollbar.set)
        self.device_table.bind("<<TreeviewSelect>>", self.select_device)

        actions = tk.Frame(self.content, bg="#101828")
        actions.pack(fill="x", pady=(12, 0))
        for text, state in (("Confiar", "trusted"), ("Temporal", "temporary"), ("Bloquear", "blocked")):
            ttk.Button(actions, text=text, command=lambda value=state: self.change_state(value)).pack(side="left", padx=(0, 5))
        ttk.Button(actions, text="Finalizar conexión", command=self.end_selected_device).pack(side="right")
        ttk.Button(self.content, text="↻ Actualizar", command=self.render_devices).pack(anchor="e", pady=(8, 0))
        self.render_devices()

    def show_settings(self) -> None:
        self.current_view = "settings"
        self._clear_content()
        self._view_title("Configuración", "Los cambios se aplican localmente al ordenador.")
        settings = tk.Frame(self.content, bg="#101828")
        settings.pack(fill="x")
        ttk.Checkbutton(settings, text="Iniciar Mouse Phone con Windows (en segundo plano)", variable=self.startup_enabled, command=self.change_startup).pack(anchor="w")
        tk.Label(settings, text="Al abrir Mouse Phone manualmente volverás a ver esta ventana.", bg="#101828", fg="#aebbd1", wraplength=420, justify="left").pack(anchor="w", pady=(4, 14))

        tk.Label(settings, text="Nombre anunciado", bg="#101828", fg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        name_row = tk.Frame(settings, bg="#101828")
        name_row.pack(fill="x", pady=(4, 14))
        ttk.Entry(name_row, textvariable=self.computer_name, width=31).pack(side="left", padx=(0, 6))
        ttk.Button(name_row, text="Guardar", command=self.change_computer_name).pack(side="left")
        tk.Label(settings, text="Este nombre aparecerá al buscar el ordenador y al escanear su QR.", bg="#101828", fg="#aebbd1", wraplength=420, justify="left").pack(anchor="w", pady=(0, 16))

        tk.Label(settings, text="Acceso temporal", bg="#101828", fg="white", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        minutes_row = tk.Frame(settings, bg="#101828")
        minutes_row.pack(fill="x", pady=(4, 0))
        tk.Label(minutes_row, text="Duración (minutos):", bg="#101828", fg="#aebbd1").pack(side="left")
        minutes_input = tk.Spinbox(minutes_row, from_=1, to=1440, textvariable=self.minutes, width=6, command=self.save_minutes)
        minutes_input.pack(side="left", padx=6)
        minutes_input.bind("<Return>", self.save_minutes)
        minutes_input.bind("<FocusOut>", self.save_minutes)
        tk.Label(settings, text="Los móviles temporales deberán emparejarse otra vez al terminar este plazo.", bg="#101828", fg="#aebbd1", wraplength=420, justify="left").pack(anchor="w", pady=(5, 0))

    def payload(self) -> str:
        details = self.pairing.current()
        return "mousephone://pair?" + urlencode({"ip": self.ip, "port": PORT, "name": self.computer_name.get().strip(), "code": details.code, "expires": int(details.expires_at), "secret": base64.b64encode(details.qr_secret).decode()})

    def regenerate(self) -> None:
        self.pairing.renew()
        self.refresh()

    def change_startup(self) -> None:
        enabled = self.startup_enabled.get()
        try:
            self.on_startup_changed(enabled)
        except OSError as error:
            self.startup_enabled.set(not enabled)
            messagebox.showerror("No se pudo actualizar el inicio automático", str(error), parent=self.root)

    def change_computer_name(self) -> None:
        if not self.on_computer_name_changed:
            return
        try:
            self.computer_name.set(self.on_computer_name_changed(self.computer_name.get()))
            self.refresh()
        except (OSError, ValueError) as error:
            messagebox.showerror("No se pudo actualizar el nombre", str(error), parent=self.root)

    def save_minutes(self, _event=None) -> None:
        try:
            self.registry.set_temporary_minutes(int(self.minutes.get()))
            self.minutes.set(str(self.registry.temporary_minutes()))
        except ValueError:
            self.minutes.set(str(self.registry.temporary_minutes()))

    def show_access_help(self) -> None:
        messagebox.showinfo(
            "Tipos de acceso",
            "Confiar: el móvil puede volver a conectarse sin código.\n\n"
            "Temporal: puede reconectarse hasta que venza el plazo configurado. Al finalizar su conexión también deberá emparejarse de nuevo.\n\n"
            "Bloquear: el móvil no podrá conectarse ni volver a emparejarse.\n\n"
            "Online indica que el móvil tiene una conexión activa ahora mismo.",
            parent=self.root,
        )

    def render_devices(self) -> None:
        if not hasattr(self, "device_table"):
            return
        selected_id = self.selected_device_id
        registry_rows = {device_id: item for device_id, item in self.registry.list_devices()}
        sessions_by_device = {}
        for _session_id, session in self.sessions.list():
            sessions_by_device.setdefault(session["device_id"], session)
        all_ids = list(registry_rows)
        all_ids.extend(device_id for device_id in sessions_by_device if device_id not in registry_rows)

        self.device_table.delete(*self.device_table.get_children())
        for device_id in all_ids:
            item = registry_rows.get(device_id, {"name": sessions_by_device[device_id]["name"], "state": "unregistered"})
            state = item.get("state", "unregistered")
            online = device_id in sessions_by_device
            if self.state_filter.get() != "all" and state != self.state_filter.get():
                continue
            if self.online_only.get() and not online:
                continue
            connection = "● Online" if online else "Sin conexión"
            tags = ("online",) if online else ()
            self.device_table.insert("", tk.END, iid=device_id, values=(item.get("name", "Móvil"), STATE_LABELS.get(state, state), connection), tags=tags)

        if selected_id and self.device_table.exists(selected_id):
            self.device_table.selection_set(selected_id)
            self.device_table.focus(selected_id)
        elif selected_id and not self.device_table.exists(selected_id):
            self.selected_device_id = None

    def select_device(self, _event=None) -> None:
        selection = self.device_table.selection()
        self.selected_device_id = selection[0] if selection else None

    def _selected_or_notice(self) -> str | None:
        if self.selected_device_id:
            return self.selected_device_id
        messagebox.showinfo("Selecciona un dispositivo", "Selecciona primero un móvil de la lista.", parent=self.root)
        return None

    def change_state(self, state: str) -> None:
        device_id = self._selected_or_notice()
        if not device_id:
            return
        self.registry.set_state(device_id, state)
        self.render_devices()

    def end_selected_device(self) -> None:
        device_id = self._selected_or_notice()
        if not device_id:
            return
        if not self.sessions.end_for_device(device_id):
            messagebox.showinfo("Sin conexión activa", "Este móvil no tiene una conexión activa.", parent=self.root)
        self.render_devices()

    def refresh(self) -> None:
        details = self.pairing.current()
        if self.current_view == "home" and hasattr(self, "qr_label"):
            image = qrcode.make(self.payload()).resize((210, 210))
            stream = BytesIO()
            image.save(stream, format="PNG")
            self.qr_image = ImageTk.PhotoImage(data=stream.getvalue())
            self.qr_label.configure(image=self.qr_image)
            self.code_label.configure(text=details.code)
            remaining = max(0, int(details.expires_at - self.pairing.clock()))
            self.timer_label.configure(text=f"Caduca en {remaining // 60}:{remaining % 60:02d}")
        elif self.current_view == "devices":
            self.render_devices()
        self.root.after(1000, self.refresh)

    def check_show_request(self) -> None:
        if self.show_requested and self.show_requested.is_set():
            self.show_requested.clear()
            self.root.deiconify()
            self.root.lift()
            self.root.attributes("-topmost", True)
            self.root.after(50, lambda: self.root.attributes("-topmost", False))
            self.root.focus_force()
        self.root.after(250, self.check_show_request)

    def close(self) -> None:
        self.on_close()
        self.root.destroy()

    def run(self) -> None:
        self.root.mainloop()
