"""Native desktop configuration for Interfayce and its integrations."""

from __future__ import annotations

import json
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import webbrowser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .app_info import APP_VERSION, RELEASES_URL, check_for_update
from .diagnostics import DiagnosticReport, load_report, run_diagnostics, save_report
from .llm_client import delete_api_key, load_api_key, set_api_key, valid_llm_endpoint
from .local_service import TOKEN_HEADER, get_or_create_token
from .remote_stt import (delete_remote_stt_api_key, load_remote_stt_api_key,
                         set_remote_stt_api_key, valid_remote_stt_endpoint)
from .settings import load_settings, set_desktop_configuration
from .spotify_oauth import (SpotifyOAuthError, SpotifyWebApi, connect as connect_spotify,
                            disconnect as disconnect_spotify, load_token)
from .web_research import (delete_brave_search_key, load_brave_search_key,
                           set_brave_search_key)


VOICE_SERVICE_PORT = 43817


def microphone_names() -> list[str]:
    try:
        import speech_recognition as sr  # type: ignore[import-not-found]

        return list(dict.fromkeys(sr.Microphone.list_microphone_names()))
    except Exception:
        return []


def output_device_names() -> list[str]:
    try:
        import pyaudio  # type: ignore[import-not-found]

        audio = pyaudio.PyAudio()
        try:
            return list(dict.fromkeys(
                str(audio.get_device_info_by_index(index).get("name", ""))
                for index in range(audio.get_device_count())
                if audio.get_device_info_by_index(index).get("maxOutputChannels", 0) > 0
            ))
        finally:
            audio.terminate()
    except Exception:
        return []


def voice_service_available() -> bool:
    try:
        request = Request(f"http://127.0.0.1:{VOICE_SERVICE_PORT}/health",
                          headers={TOKEN_HEADER: get_or_create_token()})
        with urlopen(request, timeout=0.15) as response:
            return response.status == 200 and response.read() == b"ready"
    except (OSError, ValueError):
        return False


def _valid_http_url(value: str) -> bool:
    parsed = urlparse(value.strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


class SettingsWindow:
    BG = "#090d18"
    PANEL = "#101827"
    TEXT = "#e7edf8"
    MUTED = "#8490a6"
    VIOLET = "#7652e8"
    CYAN = "#26d8ec"

    def __init__(self) -> None:
        self.root = tk.Tk()
        self.root.title("Interfayce Settings")
        self.root.geometry("820x720")
        self.root.minsize(760, 650)
        self.root.configure(bg=self.BG)
        self.root.option_add("*Font", ("Segoe UI", 10))
        self._configure_style()

        current = load_settings()
        self._applied_settings = current
        self.volume = tk.DoubleVar(value=round(current.tts_volume * 100))
        self.muted = tk.BooleanVar(value=current.tts_muted)
        self.speed = tk.DoubleVar(value=current.tts_speed)
        self.microphone = tk.StringVar(value=current.stt_microphone)
        self.stt_endpoint = tk.StringVar(value=current.stt_endpoint)
        self.stt_model = tk.StringVar(value=current.stt_model)
        self.stt_key = tk.StringVar()
        self.caption_rollover = tk.DoubleVar(value=current.caption_rollover_seconds)
        self.caption_rollover_label = tk.StringVar(value=f"{current.caption_rollover_seconds:.0f} seconds")
        self.comms_silence_timeout = tk.DoubleVar(
            value=current.comms_silence_timeout_seconds)
        self.tts_output = tk.StringVar(value=current.tts_output)
        self.haptic = tk.DoubleVar(value=round(current.haptic_strength * 100))
        self.broadcast_gain = tk.DoubleVar(value=current.broadcast_gain_db)
        self.playspace_accelerated = tk.BooleanVar(value=current.playspace_accelerated)
        self.playspace_max_boost = tk.DoubleVar(value=current.playspace_max_boost)
        self.playspace_travel_limit = tk.DoubleVar(
            value=current.playspace_travel_limit_meters)
        self.tts_provider = tk.StringVar(value=current.tts_provider)
        self.ming_endpoint = tk.StringVar(value=current.ming_endpoint)
        self.ming_key = tk.StringVar()
        self.tts_endpoint = tk.StringVar(value=current.tts_endpoint)
        self.tts_model = tk.StringVar(value=current.tts_model)
        self.tts_voice = tk.StringVar(value=current.tts_voice)
        self.spotify_client_id = tk.StringVar(value=current.spotify_client_id)
        self.music_provider = tk.StringVar(value="YouTube Music (Pear)" if current.music_provider == "youtube" else "Spotify")
        self.pear_status = tk.StringVar(value="Enable API Server in Pear, then connect here.")
        self.llm_enabled = tk.BooleanVar(value=current.llm_enabled)
        self.llm_endpoint = tk.StringVar(value=current.llm_endpoint)
        self.llm_model = tk.StringVar(value=current.llm_model)
        self._codex_models = {
            'GPT-5.6 Luna': 'gpt-5.6-luna', 'GPT-5.6 Terra': 'gpt-5.6-terra',
            'GPT-5.6 Sol': 'gpt-5.6-sol', 'GPT-6 Astra': 'gpt-6-astra',
            'GPT-5.5': 'gpt-5.5', 'GPT-5.3 Codex Spark': 'gpt-5.3-codex-spark'}
        self.codex_model = tk.StringVar(value=next(
            (name for name, model in self._codex_models.items() if model == current.codex_model), current.codex_model))
        self.codex_status = tk.StringVar(value='Luna is the default for lower usage. Changes apply to your next question.')
        self.llm_reasoning = tk.StringVar(value=current.llm_reasoning_effort)
        self.llm_temperature = tk.DoubleVar(value=current.llm_temperature)
        self.llm_key = tk.StringVar()
        self.brave_key = tk.StringVar()
        self.comms_shortcut_labels = [
            tk.StringVar(value=label) for label, _message in current.comms_shortcuts]
        self.comms_shortcut_messages = [
            tk.StringVar(value=message) for _label, message in current.comms_shortcuts]
        self.desktop_favorite_labels = [
            tk.StringVar(value=label) for label, _path in current.desktop_favorites]
        self.desktop_favorite_paths = [
            tk.StringVar(value=path) for _label, path in current.desktop_favorites]
        self.wrist_hand = tk.StringVar(value=current.wrist_hand.title())
        self.wrist_offset_x = tk.DoubleVar(value=current.wrist_offset_x * 100.0)
        self.wrist_offset_y = tk.DoubleVar(value=current.wrist_offset_y * 100.0)
        self.wrist_offset_z = tk.DoubleVar(value=current.wrist_offset_z * 100.0)
        self.wrist_pitch = tk.DoubleVar(value=current.wrist_pitch)
        self.wrist_yaw = tk.DoubleVar(value=current.wrist_yaw)
        self.wrist_roll = tk.DoubleVar(value=current.wrist_roll)

        self.volume_label = tk.StringVar()
        self.haptic_label = tk.StringVar()
        self.broadcast_label = tk.StringVar()
        self.wrist_position_labels = [tk.StringVar() for _ in range(3)]
        self.wrist_rotation_labels = [tk.StringVar() for _ in range(3)]
        self.service_status = tk.StringVar()
        self.device_status = tk.StringVar()
        self.spotify_status = tk.StringVar()
        self.llm_status = tk.StringVar()
        self.stt_status = tk.StringVar()
        self.brave_status = tk.StringVar()
        self.diagnostic_summary = tk.StringVar(value="Diagnostics have not run yet.")
        self.update_status = tk.StringVar(value="Update checks run only when requested.")
        self.save_status = tk.StringVar(value="Settings are shared with the wrist controls.")
        self._input_devices: list[str] = []
        self._output_devices: list[str] = []
        self._latest_release_url = RELEASES_URL
        self._build()
        self.refresh_devices()
        self._update_labels()
        self._refresh_integration_status()
        stored_report = load_report()
        if stored_report is not None:
            self._render_diagnostics(stored_report)
        # Local checks are deliberately cheap and network-free. Refresh on every
        # opening so a previously offline resident service cannot leave stale status.
        self.root.after(250, self.run_diagnostics)
        self._poll_status()

    def _configure_style(self) -> None:
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TFrame", background=self.BG)
        style.configure("Panel.TFrame", background=self.PANEL)
        style.configure("TLabel", background=self.BG, foreground=self.TEXT)
        style.configure("Panel.TLabel", background=self.PANEL, foreground=self.TEXT)
        style.configure("Muted.Panel.TLabel", background=self.PANEL, foreground=self.MUTED)
        style.configure("Title.TLabel", background=self.BG, foreground=self.TEXT,
                        font=("Segoe UI Semibold", 20))
        style.configure("Section.Panel.TLabel", background=self.PANEL, foreground=self.CYAN,
                        font=("Segoe UI Semibold", 10))
        style.configure("Accent.TButton", background=self.VIOLET, foreground="white",
                        borderwidth=0, padding=(18, 10))
        style.map("Accent.TButton", background=[("active", "#8b6af0")])
        style.configure("TButton", background="#19243a", foreground=self.TEXT,
                        borderwidth=0, padding=(12, 8))
        style.configure("TEntry", fieldbackground="#0b1220", foreground=self.TEXT,
                        insertcolor=self.CYAN, padding=8)
        style.configure("TCombobox", fieldbackground="#0b1220", background="#19243a",
                        foreground=self.TEXT, arrowcolor=self.CYAN, padding=8)
        style.configure("Horizontal.TScale", background=self.PANEL, troughcolor="#202c43")
        style.configure("TCheckbutton", background=self.PANEL, foreground=self.TEXT)
        style.configure("TNotebook", background=self.BG, borderwidth=0)
        style.configure("TNotebook.Tab", background="#151e31", foreground=self.MUTED,
                        padding=(10, 9), borderwidth=0)
        style.map("TNotebook.Tab", background=[("selected", self.PANEL)],
                  foreground=[("selected", self.TEXT)])

    @staticmethod
    def _section(panel: ttk.Frame, row: int, title: str) -> int:
        if row:
            ttk.Separator(panel).grid(row=row, column=0, columnspan=2,
                                      sticky="ew", pady=(16, 14))
            row += 1
        ttk.Label(panel, text=title, style="Section.Panel.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(0, 8))
        return row + 1

    def _build(self) -> None:
        outer = ttk.Frame(self.root, padding=24)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text="INTERFAYCE", style="Title.TLabel").pack(anchor="w")
        ttk.Label(outer, text="Desktop configuration", foreground=self.CYAN).pack(
            anchor="w", pady=(0, 14))

        notebook = ttk.Notebook(outer)
        notebook.pack(fill="both", expand=True)
        general = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        voice = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        integrations = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        ask = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        comms = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        desktop = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        wrist = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        diagnostics = ttk.Frame(notebook, style="Panel.TFrame", padding=20)
        notebook.add(general, text="GENERAL")
        notebook.add(voice, text="VOICE")
        notebook.add(integrations, text="INTEGRATIONS")
        notebook.add(ask, text="ASK")
        notebook.add(comms, text="COMMS")
        notebook.add(desktop, text="DESKTOP")
        notebook.add(wrist, text="WRIST")
        notebook.add(diagnostics, text="DIAGNOSTICS")
        general.columnconfigure(0, weight=1)
        general.rowconfigure(0, weight=1)
        general_canvas = tk.Canvas(general, background=self.PANEL, highlightthickness=0)
        general_scroll = ttk.Scrollbar(general, orient="vertical", command=general_canvas.yview)
        general_canvas.configure(yscrollcommand=general_scroll.set)
        general_canvas.grid(row=0, column=0, sticky="nsew")
        general_scroll.grid(row=0, column=1, sticky="ns")
        general_content = ttk.Frame(general_canvas, style="Panel.TFrame")
        general_item = general_canvas.create_window((0, 0), window=general_content, anchor="nw")
        general_content.bind("<Configure>", lambda _event:
            general_canvas.configure(scrollregion=general_canvas.bbox("all")))
        general_canvas.bind("<Configure>", lambda event:
            general_canvas.itemconfigure(general_item, width=event.width))
        self._build_general(general_content)
        voice.columnconfigure(0, weight=1)
        voice.rowconfigure(0, weight=1)
        voice_canvas = tk.Canvas(voice, background=self.PANEL, highlightthickness=0)
        voice_scroll = ttk.Scrollbar(voice, orient="vertical", command=voice_canvas.yview)
        voice_canvas.configure(yscrollcommand=voice_scroll.set)
        voice_canvas.grid(row=0, column=0, sticky="nsew")
        voice_scroll.grid(row=0, column=1, sticky="ns")
        voice_content = ttk.Frame(voice_canvas, style="Panel.TFrame")
        voice_item = voice_canvas.create_window((0, 0), window=voice_content, anchor="nw")
        voice_content.bind("<Configure>", lambda _event:
            voice_canvas.configure(scrollregion=voice_canvas.bbox("all")))
        voice_canvas.bind("<Configure>", lambda event:
            voice_canvas.itemconfigure(voice_item, width=event.width))
        self._build_voice(voice_content)
        self._build_integrations(integrations)
        self._build_ask(ask)
        self._build_comms(comms)
        self._build_desktop(desktop)
        self._build_wrist(wrist)
        self._build_diagnostics(diagnostics)

        footer = ttk.Frame(outer)
        footer.pack(fill="x", pady=(14, 0))
        ttk.Label(footer, textvariable=self.service_status, foreground=self.MUTED).pack(side="left")
        ttk.Label(footer, textvariable=self.save_status, foreground=self.MUTED).pack(
            side="left", padx=20)
        ttk.Button(footer, text="Apply", style="Accent.TButton", command=self.apply).pack(side="right")

    def _build_general(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "AUDIO DEVICES")
        ttk.Label(panel, text="Voice input", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.device_status, style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="e")
        row += 1
        self.microphone_box = ttk.Combobox(panel, textvariable=self.microphone, state="readonly")
        self.microphone_box.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(5, 8))
        row += 1
        ttk.Label(panel, text="Spoken-response output", style="Panel.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w")
        row += 1
        self.output_box = ttk.Combobox(panel, textvariable=self.tts_output, state="readonly")
        self.output_box.grid(row=row, column=0, columnspan=2, sticky="ew", pady=(5, 8))
        row += 1
        ttk.Button(panel, text="Refresh devices", command=self.refresh_devices).grid(
            row=row, column=0, sticky="w")

        row = self._section(panel, row + 1, "SPOKEN RESPONSES")
        ttk.Label(panel, text="Volume", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.volume_label, style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="e")
        row += 1
        ttk.Scale(panel, from_=0, to=100, variable=self.volume,
                  command=lambda _value: self._update_labels()).grid(
                      row=row, column=0, columnspan=2, sticky="ew", pady=(5, 4))
        row += 1
        ttk.Checkbutton(panel, text="Mute spoken responses", variable=self.muted).grid(
            row=row, column=0, sticky="w")
        ttk.Label(panel, text="Kokoro speed", style="Panel.TLabel").grid(row=row, column=1, sticky="w", padx=(60, 0))
        ttk.Spinbox(panel, from_=0.25, to=4.0, increment=0.05, textvariable=self.speed,
                    width=8).grid(row=row, column=1, sticky="e")

        row = self._section(panel, row + 1, "VR FEEDBACK")
        ttk.Label(panel, text="Haptic strength", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.haptic_label, style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="e")
        row += 1
        ttk.Scale(panel, from_=0, to=100, variable=self.haptic,
                  command=lambda _value: self._update_labels()).grid(
                      row=row, column=0, columnspan=2, sticky="ew", pady=(5, 8))
        row += 1
        ttk.Label(panel, text="Broadcast gain", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.broadcast_label, style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="e")
        row += 1
        ttk.Scale(panel, from_=-24, to=24, variable=self.broadcast_gain,
                  command=lambda _value: self._update_labels()).grid(
                      row=row, column=0, columnspan=2, sticky="ew", pady=(5, 0))
        row += 1
        ttk.Checkbutton(panel, text="Accelerated space dragging",
                        variable=self.playspace_accelerated).grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1
        ttk.Label(panel, text="Maximum drag multiplier", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Spinbox(panel, from_=1, to=6, increment=0.5, textvariable=self.playspace_max_boost,
                    width=8).grid(row=row, column=1, sticky="e")
        row += 1
        ttk.Label(panel, text="Playspace travel limit", style="Panel.TLabel").grid(
            row=row, column=0, sticky="w", pady=(10, 0))
        ttk.Spinbox(panel, from_=1, to=50, increment=1,
                    textvariable=self.playspace_travel_limit, width=8).grid(
                        row=row, column=1, sticky="e", pady=(10, 0))
        row += 1
        ttk.Label(panel, text="Metres per axis; guards against runaway tracking offsets.",
                  style="Muted.Panel.TLabel").grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=1)

    def _build_diagnostics(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "INSTALLATION HEALTH")
        ttk.Label(panel, text=f"Interfayce {APP_VERSION}", style="Panel.TLabel",
                  font=("Segoe UI Semibold", 13)).grid(row=row, column=0, sticky="w")
        ttk.Button(panel, text="Run diagnostics", command=self.run_diagnostics).grid(
            row=row, column=1, sticky="e")
        row += 1
        ttk.Label(panel, textvariable=self.diagnostic_summary,
                  style="Muted.Panel.TLabel").grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(4, 14))
        row += 1
        self.diagnostic_rows = ttk.Frame(panel, style="Panel.TFrame")
        self.diagnostic_rows.grid(row=row, column=0, columnspan=2, sticky="nsew")
        self.diagnostic_rows.columnconfigure(1, weight=1)
        panel.rowconfigure(row, weight=1)

        row = self._section(panel, row + 1, "UPDATES")
        ttk.Label(panel, textvariable=self.update_status, style="Muted.Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        update_buttons = ttk.Frame(panel, style="Panel.TFrame")
        update_buttons.grid(row=row, column=1, sticky="e")
        ttk.Button(update_buttons, text="Check for updates", command=self.check_updates).pack(
            side="left")
        ttk.Button(update_buttons, text="Open releases", command=self.open_releases).pack(
            side="left", padx=(8, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=1)

    def _build_voice(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "SPOKEN REPLIES")
        ttk.Label(panel, text="Voice engine", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Combobox(panel, textvariable=self.tts_provider, values=("ming", "kokoro"), state="readonly").grid(row=row, column=1, sticky="ew")
        row += 1
        row = self._entry_row(panel, row, "Ming base or speech URL", self.ming_endpoint)
        ttk.Label(panel, text="Ming API key (optional)", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        key_row = ttk.Frame(panel, style="Panel.TFrame")
        key_row.grid(row=row, column=1, sticky="ew")
        ttk.Entry(key_row, textvariable=self.ming_key, show="●").pack(side="left", fill="x", expand=True)
        ttk.Button(key_row, text="Save", command=self.save_ming_key).pack(side="left")
        ttk.Button(key_row, text="Remove", command=self.remove_ming_key).pack(side="left")
        row += 1
        ttk.Label(panel, text="Ming uses Cassia at normal speed. Kokoro settings are kept below.", style="Muted.Panel.TLabel").grid(row=row, column=0, columnspan=2, sticky="w")
        row = self._section(panel, row + 1, "KOKORO TTS")
        row = self._entry_row(panel, row, "Speech endpoint", self.tts_endpoint)
        row = self._entry_row(panel, row, "Model", self.tts_model)
        row = self._entry_row(panel, row, "Voice or blend", self.tts_voice)

        row = self._section(panel, row, "REMOTE STT")
        row = self._entry_row(panel, row, "Server URL", self.stt_endpoint)
        row = self._entry_row(panel, row, "Model", self.stt_model)
        ttk.Label(panel, text="API key", style="Panel.TLabel").grid(
            row=row, column=0, sticky="w", pady=4)
        stt_key_row = ttk.Frame(panel, style="Panel.TFrame")
        stt_key_row.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Entry(stt_key_row, textvariable=self.stt_key, show="●").pack(
            side="left", fill="x", expand=True)
        ttk.Button(stt_key_row, text="Save", command=self.save_stt_key).pack(
            side="left", padx=(8, 0))
        ttk.Button(stt_key_row, text="Remove", command=self.remove_stt_key).pack(
            side="left", padx=(8, 0))
        row += 1
        ttk.Label(panel, textvariable=self.stt_status, style="Muted.Panel.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=2)

    def _build_ask(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, 'CODEX ASSISTANT')
        ttk.Label(panel, text='Uses your Codex / ChatGPT subscription sign-in.',
                  style='Muted.Panel.TLabel').grid(row=row, column=0, columnspan=2, sticky='w', pady=(0, 16))
        row += 1
        ttk.Label(panel, text='Model', style='Panel.TLabel').grid(row=row, column=0, sticky='w')
        self.codex_model_box = ttk.Combobox(panel, textvariable=self.codex_model,
                                           values=list(self._codex_models), state='readonly')
        self.codex_model_box.grid(row=row, column=1, sticky='ew', pady=8)
        row += 1
        ttk.Label(panel, textvariable=self.codex_status, style='Muted.Panel.TLabel', wraplength=640).grid(
            row=row, column=0, columnspan=2, sticky='w', pady=12)
        row += 1
        ttk.Button(panel, text='Refresh available models', command=self.refresh_codex_models).grid(
            row=row, column=0, columnspan=2, sticky='w')
        row += 1
        ttk.Label(panel, text='Low reasoning and standard speed keep everyday questions economical.\n'
                  'Choose a larger model when you need more depth.\n\n'
                  'This changes ASK only. Your Music command model stays under Integrations.',
                  style='Muted.Panel.TLabel', wraplength=640).grid(row=row, column=0, columnspan=2, sticky='w', pady=20)
        panel.columnconfigure(1, weight=1)

    def refresh_codex_models(self):
        self.codex_status.set('Checking the installed Codex models...')
        def work():
            try:
                import os
                from .codex_transport import CodexTransport
                connection = CodexTransport(Path(os.environ.get('LOCALAPPDATA', Path.home())) / 'Interfayce/assistant')
                try:
                    models = connection.request('model/list', {})['data']
                finally:
                    connection.close()
                available = {str(m.get('displayName') or m['id']): m['id'] for m in models}
                def update():
                    selected = self._codex_models.get(self.codex_model.get(), self.codex_model.get())
                    self._codex_models = available
                    self.codex_model_box.configure(values=list(available))
                    self.codex_model.set(next((n for n, v in available.items() if v == selected), selected))
                    self.codex_status.set('Available models refreshed. Click Apply to save your selection.')
                self.root.after(0, update)
            except Exception:
                try:
                    self.root.after(0, lambda: self.codex_status.set('Could not refresh. Open Codex and check your sign-in.'))
                except RuntimeError:
                    pass
        threading.Thread(target=work, name='CodexModels', daemon=True).start()

    def _build_integrations(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "MUSIC PLAYER")
        ttk.Label(panel, text="Music provider", style="Panel.TLabel").grid(row=row, column=0, sticky="w")
        ttk.Combobox(panel, textvariable=self.music_provider, state="readonly",
                     values=("Spotify", "YouTube Music (Pear)")).grid(row=row, column=1, sticky="ew")
        row += 1
        ttk.Button(panel, text="Connect YouTube Music", command=self.connect_pear).grid(row=row, column=1, sticky="e")
        ttk.Label(panel, textvariable=self.pear_status, style="Muted.Panel.TLabel").grid(row=row + 1, column=0, columnspan=2, sticky="w")
        row = self._section(panel, row + 2, "SPOTIFY OAUTH")
        row = self._entry_row(panel, row, "Client ID", self.spotify_client_id)
        ttk.Label(panel, textvariable=self.spotify_status, style="Muted.Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        buttons = ttk.Frame(panel, style="Panel.TFrame")
        buttons.grid(row=row, column=1, sticky="e")
        ttk.Button(buttons, text="Connect", command=self.connect_spotify).pack(side="left")
        ttk.Button(buttons, text="Disconnect", command=self.disconnect_spotify).pack(
            side="left", padx=(8, 0))
        row += 1

        row = self._section(panel, row, "CONVERSATIONAL LLM")
        ttk.Checkbutton(panel, text="Enable LLM fallback for unrecognized Music commands",
                        variable=self.llm_enabled).grid(row=row, column=0, columnspan=2, sticky="w")
        row += 1
        row = self._entry_row(panel, row, "OpenAI-compatible endpoint", self.llm_endpoint)
        row = self._entry_row(panel, row, "Model", self.llm_model)
        row = self._entry_row(panel, row, "Reasoning effort (optional)", self.llm_reasoning)
        ttk.Label(panel, text="Temperature", style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Spinbox(panel, from_=0.0, to=2.0, increment=0.05,
                    textvariable=self.llm_temperature, width=10).grid(row=row, column=1, sticky="ew", pady=4)
        row += 1
        ttk.Label(panel, text="API key", style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=4)
        key_row = ttk.Frame(panel, style="Panel.TFrame")
        key_row.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Entry(key_row, textvariable=self.llm_key, show="●").pack(side="left", fill="x", expand=True)
        ttk.Button(key_row, text="Save", command=self.save_llm_key).pack(side="left", padx=(8, 0))
        ttk.Button(key_row, text="Remove", command=self.remove_llm_key).pack(side="left", padx=(8, 0))
        row += 1
        ttk.Label(panel, textvariable=self.llm_status, style="Muted.Panel.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))

        row = self._section(panel, row + 1, "WEB RESEARCH")
        ttk.Label(panel, text="Brave Search API key", style="Panel.TLabel").grid(
            row=row, column=0, sticky="w", pady=4)
        brave_key_row = ttk.Frame(panel, style="Panel.TFrame")
        brave_key_row.grid(row=row, column=1, sticky="ew", pady=4)
        ttk.Entry(brave_key_row, textvariable=self.brave_key, show="●").pack(
            side="left", fill="x", expand=True)
        ttk.Button(brave_key_row, text="Save", command=self.save_brave_key).pack(
            side="left", padx=(8, 0))
        ttk.Button(brave_key_row, text="Remove", command=self.remove_brave_key).pack(
            side="left", padx=(8, 0))
        row += 1
        ttk.Label(panel, textvariable=self.brave_status, style="Muted.Panel.TLabel").grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(4, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=2)

    def _build_comms(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "VOICE PRIVACY")
        ttk.Label(panel,
                  text="Comms records only while you hold the wrist mic. Live captions update while you speak and finalize on release.",
                  style="Muted.Panel.TLabel", wraplength=690).grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(0, 8))
        row = self._section(panel, row + 1, "LIVE CAPTIONS")
        ttk.Label(panel, text="Caption rollover delay", style="Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        ttk.Label(panel, textvariable=self.caption_rollover_label, style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="e")
        row += 1
        ttk.Scale(panel, from_=3, to=15, variable=self.caption_rollover,
                  command=lambda value: self.caption_rollover_label.set(
                      f"{round(float(value))} seconds")).grid(
            row=row, column=0, columnspan=2, sticky="ew", pady=8)
        row += 1
        ttk.Label(panel, text="How long to keep a full caption before older words roll off. Save to apply to your next dictation.",
                  style="Muted.Panel.TLabel", wraplength=690).grid(
            row=row, column=0, columnspan=2, sticky="w", pady=(0, 8))
        row = self._section(panel, row + 1, "OSC CHATBOX SHORTCUTS")
        ttk.Label(panel, text="Short labels appear on the wrist. Messages are sent immediately to VRChat.",
                  style="Muted.Panel.TLabel").grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(0, 14))
        row += 1
        ttk.Label(panel, text="WRIST LABEL (12 MAX)", style="Muted.Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        ttk.Label(panel, text="CHATBOX MESSAGE (144 MAX)", style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="w")
        row += 1
        for index in range(4):
            ttk.Entry(panel, textvariable=self.comms_shortcut_labels[index], width=16).grid(
                row=row, column=0, sticky="ew", padx=(0, 10), pady=6)
            ttk.Entry(panel, textvariable=self.comms_shortcut_messages[index]).grid(
                row=row, column=1, sticky="ew", pady=6)
            row += 1
        ttk.Label(panel, text="A slot with a blank label or message stays disabled on the wrist.",
                  style="Muted.Panel.TLabel").grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(14, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=4)

    def _build_desktop(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "FAVORITE APPLICATIONS")
        ttk.Label(panel,
                  text="Favorites capture a running window or launch a selected desktop or Store application.",
                  style="Muted.Panel.TLabel", wraplength=690).grid(
                      row=row, column=0, columnspan=3, sticky="w", pady=(0, 14))
        row += 1
        ttk.Label(panel, text="WRIST LABEL", style="Muted.Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        ttk.Label(panel, text="APPLICATION", style="Muted.Panel.TLabel").grid(
            row=row, column=1, sticky="w")
        row += 1
        for index in range(3):
            ttk.Entry(panel, textvariable=self.desktop_favorite_labels[index], width=18).grid(
                row=row, column=0, sticky="ew", padx=(0, 10), pady=6)
            ttk.Entry(panel, textvariable=self.desktop_favorite_paths[index], state="readonly").grid(
                row=row, column=1, sticky="ew", pady=6)
            controls = ttk.Frame(panel, style="Panel.TFrame")
            controls.grid(row=row, column=2, sticky="e", padx=(10, 0))
            ttk.Button(controls, text="Browse", command=lambda slot=index: self._browse_favorite(slot)).pack(
                side="left")
            ttk.Button(controls, text="Store app", command=lambda slot=index: self._choose_store_favorite(slot)).pack(
                side="left", padx=(6, 0))
            ttk.Button(controls, text="Clear", command=lambda slot=index: self._clear_favorite(slot)).pack(
                side="left", padx=(6, 0))
            row += 1
        ttk.Label(panel,
                  text="If no capturable window appears after launch, the new VR surface remains on Source Select.",
                  style="Muted.Panel.TLabel", wraplength=690).grid(
                      row=row, column=0, columnspan=3, sticky="w", pady=(14, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=4)

    def _browse_favorite(self, index: int) -> None:
        selected = filedialog.askopenfilename(
            parent=self.root, title="Choose favorite application",
            filetypes=(("Windows applications", "*.exe"),),
        )
        if not selected:
            return
        self.desktop_favorite_paths[index].set(selected)
        if not self.desktop_favorite_labels[index].get().strip():
            self.desktop_favorite_labels[index].set(Path(selected).stem[:14])

    def _clear_favorite(self, index: int) -> None:
        self.desktop_favorite_labels[index].set("")
        self.desktop_favorite_paths[index].set("")

    def _choose_store_favorite(self, index: int) -> None:
        try:
            completed = subprocess.run(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                 "Get-StartApps | Where-Object {$_.AppID -like '*!*'} | "
                 "Select-Object Name,AppID | ConvertTo-Json -Compress"],
                capture_output=True, text=True, timeout=8, check=True,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            payload = json.loads(completed.stdout or "[]")
            applications = payload if isinstance(payload, list) else [payload]
            applications = sorted(
                ((str(item.get("Name", "")), str(item.get("AppID", "")))
                 for item in applications if item.get("Name") and item.get("AppID")),
                key=lambda item: item[0].casefold(),
            )
        except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError) as error:
            messagebox.showerror("Interfayce", f"Could not enumerate Store applications: {error}",
                                 parent=self.root)
            return
        chooser = tk.Toplevel(self.root)
        chooser.title("Choose Store application")
        chooser.geometry("560x430")
        chooser.configure(bg=self.BG)
        chooser.transient(self.root)
        chooser.grab_set()
        frame = ttk.Frame(chooser, padding=18)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="REGISTERED APPLICATIONS", style="Section.Panel.TLabel").pack(
            anchor="w", pady=(0, 10))
        choices = tk.Listbox(frame, bg="#0b1220", fg=self.TEXT, selectbackground=self.VIOLET,
                             selectforeground="white", borderwidth=0,
                             highlightthickness=1, highlightbackground="#273657")
        choices.pack(fill="both", expand=True)
        for name, _app_id in applications:
            choices.insert("end", name)

        def select() -> None:
            selection = choices.curselection()
            if not selection:
                return
            name, app_id = applications[selection[0]]
            self.desktop_favorite_paths[index].set(f"aumid:{app_id}")
            if not self.desktop_favorite_labels[index].get().strip():
                self.desktop_favorite_labels[index].set(name[:14])
            chooser.destroy()

        choices.bind("<Double-Button-1>", lambda _event: select())
        ttk.Button(frame, text="Select", style="Accent.TButton", command=select).pack(
            anchor="e", pady=(12, 0))

    def _build_wrist(self, panel: ttk.Frame) -> None:
        row = self._section(panel, 0, "HANDEDNESS")
        ttk.Label(panel, text="Panel wrist", style="Panel.TLabel").grid(
            row=row, column=0, sticky="w")
        hand = ttk.Combobox(panel, textvariable=self.wrist_hand,
                            values=("Left", "Right"), state="readonly", width=12)
        hand.grid(row=row, column=1, sticky="e")
        row += 1
        ttk.Label(panel, text="The opposite hand automatically becomes the wrist UI pointer.",
                  style="Muted.Panel.TLabel").grid(
                      row=row, column=0, columnspan=2, sticky="w", pady=(6, 0))

        row = self._section(panel, row + 1, "POSITION OFFSET")
        position = (
            ("Sideways", self.wrist_offset_x, self.wrist_position_labels[0]),
            ("Up / down", self.wrist_offset_y, self.wrist_position_labels[1]),
            ("Stand-off", self.wrist_offset_z, self.wrist_position_labels[2]),
        )
        for title, variable, label in position:
            ttk.Label(panel, text=title, style="Panel.TLabel").grid(row=row, column=0, sticky="w")
            ttk.Label(panel, textvariable=label, style="Muted.Panel.TLabel").grid(
                row=row, column=1, sticky="e")
            row += 1
            ttk.Scale(panel, from_=-10, to=10, variable=variable,
                      command=lambda _value: self._update_labels()).grid(
                          row=row, column=0, columnspan=2, sticky="ew", pady=(3, 8))
            row += 1

        row = self._section(panel, row, "ROTATION OFFSET")
        rotation = (
            ("Pitch", self.wrist_pitch, self.wrist_rotation_labels[0]),
            ("Yaw", self.wrist_yaw, self.wrist_rotation_labels[1]),
            ("Roll", self.wrist_roll, self.wrist_rotation_labels[2]),
        )
        for title, variable, label in rotation:
            ttk.Label(panel, text=title, style="Panel.TLabel").grid(row=row, column=0, sticky="w")
            ttk.Label(panel, textvariable=label, style="Muted.Panel.TLabel").grid(
                row=row, column=1, sticky="e")
            row += 1
            ttk.Scale(panel, from_=-45, to=45, variable=variable,
                      command=lambda _value: self._update_labels()).grid(
                          row=row, column=0, columnspan=2, sticky="ew", pady=(3, 8))
            row += 1
        ttk.Button(panel, text="Reset offsets", command=self._reset_wrist_offsets).grid(
            row=row, column=0, sticky="w", pady=(4, 0))
        ttk.Label(panel, text="Apply updates the running wrist panel without a restart.",
                  style="Muted.Panel.TLabel").grid(row=row, column=1, sticky="e", pady=(4, 0))
        panel.columnconfigure(0, weight=1)
        panel.columnconfigure(1, weight=1)

    def _reset_wrist_offsets(self) -> None:
        for variable in (self.wrist_offset_x, self.wrist_offset_y, self.wrist_offset_z,
                         self.wrist_pitch, self.wrist_yaw, self.wrist_roll):
            variable.set(0.0)
        self._update_labels()

    @staticmethod
    def _entry_row(panel: ttk.Frame, row: int, label: str, variable: tk.StringVar) -> int:
        ttk.Label(panel, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(panel, textvariable=variable).grid(row=row, column=1, sticky="ew", pady=4)
        return row + 1

    def _update_labels(self) -> None:
        self.volume_label.set(f"{round(self.volume.get())}%")
        self.haptic_label.set(f"{round(self.haptic.get())}%")
        self.broadcast_label.set(f"{round(self.broadcast_gain.get()):+d} dB")
        for label, variable in zip(self.wrist_position_labels,
                                   (self.wrist_offset_x, self.wrist_offset_y,
                                    self.wrist_offset_z)):
            label.set(f"{variable.get():+.1f} cm")
        for label, variable in zip(self.wrist_rotation_labels,
                                   (self.wrist_pitch, self.wrist_yaw, self.wrist_roll)):
            label.set(f"{variable.get():+.0f}°")

    @staticmethod
    def _select_device(box: ttk.Combobox, variable: tk.StringVar,
                       devices: list[str], default_label: str) -> None:
        current = variable.get()
        values = [default_label] + devices
        if current and current not in devices and current != default_label:
            values.append(current)
        box["values"] = values
        variable.set(current if current else default_label)

    def refresh_devices(self) -> None:
        inputs = microphone_names()
        outputs = output_device_names()
        self._input_devices = inputs
        self._output_devices = outputs
        self._select_device(self.microphone_box, self.microphone, inputs, "System default")
        self._select_device(self.output_box, self.tts_output, outputs, "System default")
        self.device_status.set(f"{len(inputs)} inputs / {len(outputs)} outputs")

    def run_diagnostics(self) -> None:
        self.diagnostic_summary.set("Running local checks…")
        report = run_diagnostics(
            load_settings(),
            voice_service_ready=voice_service_available(),
            input_devices=self._input_devices,
            output_devices=self._output_devices,
            install_root=Path.cwd(),
        )
        try:
            save_report(report)
        except OSError:
            pass
        self._render_diagnostics(report)

    def _render_diagnostics(self, report: DiagnosticReport) -> None:
        for child in self.diagnostic_rows.winfo_children():
            child.destroy()
        colors = {"ready": self.CYAN, "attention": "#ffbd66", "optional": self.MUTED}
        labels = {"ready": "READY", "attention": "CHECK", "optional": "OPTIONAL"}
        for row, result in enumerate(report.results):
            ttk.Label(self.diagnostic_rows, text=labels.get(result.state, result.state.upper()),
                      foreground=colors.get(result.state, self.MUTED),
                      background=self.PANEL, width=10).grid(row=row, column=0, sticky="nw", pady=3)
            detail = ttk.Frame(self.diagnostic_rows, style="Panel.TFrame")
            detail.grid(row=row, column=1, sticky="ew", pady=3)
            ttk.Label(detail, text=result.name, style="Panel.TLabel").pack(anchor="w")
            ttk.Label(detail, text=result.detail, style="Muted.Panel.TLabel",
                      wraplength=540).pack(anchor="w")
        if report.attention_count:
            self.diagnostic_summary.set(
                f"{report.attention_count} item(s) need attention. Optional integrations may remain offline.")
        else:
            self.diagnostic_summary.set("Core checks passed. Optional integrations may remain offline.")

    def check_updates(self) -> None:
        self.update_status.set("Checking GitHub releases…")

        def worker() -> None:
            result = check_for_update()
            self._latest_release_url = result.url
            self.root.after(0, lambda: self.update_status.set(result.message))

        threading.Thread(target=worker, name="InterfayceUpdateCheck", daemon=True).start()

    def open_releases(self) -> None:
        webbrowser.open(self._latest_release_url or RELEASES_URL)

    def save_ming_key(self) -> None:
        from .secure_store import write_secret
        if self.ming_key.get().strip():
            write_secret("ming-api-key", self.ming_key.get().strip().encode("utf-8"))
            self.ming_key.set("")
            messagebox.showinfo("Interfayce", "Ming API key stored securely.", parent=self.root)

    def remove_ming_key(self) -> None:
        from .secure_store import delete_secret
        delete_secret("ming-api-key")
        self.ming_key.set("")
        messagebox.showinfo("Interfayce", "Ming API key removed.", parent=self.root)

    def _persist(self) -> bool:
        if self.tts_provider.get() == "ming" and not _valid_http_url(self.ming_endpoint.get().strip()):
            messagebox.showerror("Interfayce", "Ming needs a valid HTTP or HTTPS URL.", parent=self.root)
            return False
        tts_endpoint = self.tts_endpoint.get().strip()
        stt_endpoint = self.stt_endpoint.get().strip()
        llm_endpoint = self.llm_endpoint.get().strip()
        if self.tts_provider.get() == "kokoro" and tts_endpoint and not _valid_http_url(tts_endpoint):
            messagebox.showerror("Interfayce", "Kokoro needs a valid HTTP or HTTPS endpoint.", parent=self.root)
            return False
        if stt_endpoint and not valid_remote_stt_endpoint(stt_endpoint):
            messagebox.showerror("Interfayce",
                "Remote STT needs a valid HTTP or HTTPS server URL.", parent=self.root)
            return False
        if llm_endpoint and not valid_llm_endpoint(llm_endpoint):
            messagebox.showerror("Interfayce",
                "The LLM endpoint must use HTTPS unless it is localhost.", parent=self.root)
            return False
        selected_input = self.microphone.get()
        selected_output = self.tts_output.get()
        self._applied_settings = set_desktop_configuration(
            baseline=self._applied_settings,
            tts_volume=self.volume.get() / 100.0,
            tts_muted=self.muted.get(),
            tts_speed=self.speed.get(),
            tts_provider=self.tts_provider.get(),
            ming_endpoint=self.ming_endpoint.get().strip(),
            tts_endpoint=tts_endpoint,
            tts_model=self.tts_model.get(),
            tts_voice=self.tts_voice.get(),
            tts_output="" if selected_output == "System default" else selected_output,
            stt_microphone="" if selected_input == "System default" else selected_input,
            stt_endpoint=stt_endpoint,
            stt_model=self.stt_model.get(),
            caption_rollover_seconds=round(self.caption_rollover.get()),
            comms_silence_timeout_seconds=self.comms_silence_timeout.get(),
            haptic_strength=self.haptic.get() / 100.0,
            broadcast_gain_db=round(self.broadcast_gain.get()),
            playspace_travel_limit_meters=self.playspace_travel_limit.get(),
            playspace_accelerated=self.playspace_accelerated.get(),
            playspace_max_boost=self.playspace_max_boost.get(),
            spotify_client_id=self.spotify_client_id.get(),
            music_provider="youtube" if self.music_provider.get() == "YouTube Music (Pear)" else "spotify",
            llm_enabled=self.llm_enabled.get(),
            llm_endpoint=llm_endpoint,
            llm_model=self.llm_model.get(),
            codex_model=self._codex_models.get(self.codex_model.get(), self.codex_model.get()),
            llm_reasoning_effort=self.llm_reasoning.get(),
            llm_temperature=self.llm_temperature.get(),
            comms_shortcuts=tuple(zip(
                (item.get() for item in self.comms_shortcut_labels),
                (item.get() for item in self.comms_shortcut_messages),
            )),
            desktop_favorites=tuple(zip(
                (item.get() for item in self.desktop_favorite_labels),
                (item.get() for item in self.desktop_favorite_paths),
            )),
            wrist_hand=self.wrist_hand.get().casefold(),
            wrist_offset_x=self.wrist_offset_x.get() / 100.0,
            wrist_offset_y=self.wrist_offset_y.get() / 100.0,
            wrist_offset_z=self.wrist_offset_z.get() / 100.0,
            wrist_pitch=self.wrist_pitch.get(),
            wrist_yaw=self.wrist_yaw.get(),
            wrist_roll=self.wrist_roll.get(),
        )
        self.volume.set(round(self._applied_settings.tts_volume * 100))
        self.muted.set(self._applied_settings.tts_muted)
        self.broadcast_gain.set(self._applied_settings.broadcast_gain_db)
        self._update_labels()
        return True

    def apply(self) -> None:
        if not self._persist():
            return
        self.save_status.set("Applied")
        self._refresh_integration_status()
        self.root.after(1800, lambda: self.save_status.set(
            "Settings are shared with the wrist controls."))

    def save_llm_key(self) -> None:
        try:
            set_api_key(self.llm_key.get())
        except ValueError as error:
            messagebox.showerror("Interfayce", str(error), parent=self.root)
            return
        self.llm_key.set("")
        self._refresh_integration_status()
        self.save_status.set("LLM key protected and saved")

    def save_stt_key(self) -> None:
        try:
            set_remote_stt_api_key(self.stt_key.get())
        except ValueError as error:
            messagebox.showerror("Interfayce", str(error), parent=self.root)
            return
        self.stt_key.set("")
        self._refresh_integration_status()
        self.save_status.set("Remote STT key protected and saved")

    def remove_stt_key(self) -> None:
        delete_remote_stt_api_key()
        self.stt_key.set("")
        self._refresh_integration_status()
        self.save_status.set("Remote STT key removed")

    def remove_llm_key(self) -> None:
        delete_api_key()
        self.llm_key.set("")
        self._refresh_integration_status()
        self.save_status.set("LLM key removed")

    def save_brave_key(self) -> None:
        try:
            set_brave_search_key(self.brave_key.get())
        except ValueError as error:
            messagebox.showerror("Interfayce", str(error), parent=self.root)
            return
        self.brave_key.set("")
        self._refresh_integration_status()
        self.save_status.set("Brave Search key protected and saved")

    def remove_brave_key(self) -> None:
        delete_brave_search_key()
        self.brave_key.set("")
        self._refresh_integration_status()
        self.save_status.set("Brave Search key removed")

    def connect_pear(self) -> None:
        from .pear_music import connect, PearError
        self.pear_status.set("Approve Interfayce in the YouTube Music window.")
        def work():
            try:
                connect()
                message = "Connected. Choose YouTube Music above and click Apply."
            except PearError as error:
                message = str(error)
            try:
                self.root.after(0, lambda: self.pear_status.set(message))
            except RuntimeError:
                pass
        threading.Thread(target=work, name="PearConnect", daemon=True).start()

    def connect_spotify(self) -> None:
        if not self._persist():
            return
        client_id = self.spotify_client_id.get().strip()
        if not client_id:
            messagebox.showerror("Interfayce", "Enter the Spotify client ID first.", parent=self.root)
            return
        self.spotify_status.set("Waiting for browser authorization…")

        def worker() -> None:
            try:
                connect_spotify(client_id)
                profile = SpotifyWebApi(client_id).profile()
                result = f"Connected as {profile.display_name}"
            except Exception as error:
                result = f"Connection failed: {error}"
            self.root.after(0, lambda: self.spotify_status.set(result))

        threading.Thread(target=worker, name="InterfayceSpotifyConnect", daemon=True).start()

    def disconnect_spotify(self) -> None:
        disconnected = disconnect_spotify()
        self.spotify_status.set("Disconnected" if disconnected else "No saved Spotify session")

    def _refresh_integration_status(self) -> None:
        try:
            spotify_stored = load_token() is not None
        except SpotifyOAuthError:
            spotify_stored = False
        self.spotify_status.set("Protected session stored" if spotify_stored else "Not connected")
        stt_key_stored = load_remote_stt_api_key() is not None
        if not self.stt_endpoint.get().strip():
            stt_state = "Local Parakeet active"
        elif stt_key_stored:
            stt_state = "Remote configured; local Parakeet fallback enabled"
        else:
            stt_state = "Remote URL set, but API key is missing"
        self.stt_status.set(
            f"{stt_state} • API key {'stored securely' if stt_key_stored else 'not stored'}")
        key_stored = load_api_key() is not None
        if not self.llm_enabled.get():
            state = "Disabled"
        elif key_stored and self.llm_endpoint.get().strip() and self.llm_model.get().strip():
            state = "Enabled and configured"
        else:
            state = "Enabled, but configuration is incomplete"
        self.llm_status.set(f"{state} • API key {'stored securely' if key_stored else 'not stored'}")
        brave_key_stored = load_brave_search_key() is not None
        self.brave_status.set(
            "Assistant web research enabled • API key stored securely"
            if brave_key_stored else "Assistant web research unavailable • API key not stored")

    def _poll_status(self) -> None:
        self.service_status.set(
            "VOICE SERVICE  •  READY" if voice_service_available()
            else "VOICE SERVICE  •  OFFLINE")
        self.root.after(1500, self._poll_status)

    def run(self) -> None:
        self.root.mainloop()


def show_settings_window() -> None:
    import ctypes

    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CloseHandle.argtypes = [ctypes.c_void_p]
    mutex = kernel32.CreateMutexW(None, False, "Local\\InterfayceSettingsWindow")
    if not mutex:
        return
    if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        kernel32.CloseHandle(mutex)
        return
    try:
        SettingsWindow().run()
    finally:
        kernel32.CloseHandle(mutex)
