"""Reiter „Tools“: ping, traceroute, dig, nslookup, Rückwärtssuche und whois.

Die Befehle laufen als eigene Prozesse (Gio.Subprocess), die Ausgabe erscheint Zeile
für Zeile. „Stopp“ schickt erst SIGINT (ping zeigt dann noch seine Statistik) und
beendet den Prozess nach zwei Sekunden hart.
"""

import codecs
import signal

from gi.repository import Adw, Gio, GLib, Gtk, Pango

from .. import nettools
from ..widgets import label


class ToolsPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_presets = None      # callback -> [(Titel, Ziel)]
        self.demo = False
        self._proc = None
        self._cancel = None
        self._kill_timer = None
        self._demo_timer = None
        self.tool = "ping"

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18,
                        margin_top=18, margin_bottom=18, margin_start=12, margin_end=12)
        clamp = Adw.Clamp(maximum_size=1100, tightening_threshold=700, child=outer, vexpand=True)
        self.append(clamp)

        # ---- Werkzeugwahl
        tools = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=False,
                            max_children_per_line=6, min_children_per_line=2,
                            column_spacing=6, row_spacing=6)
        self.tool_buttons = {}
        first = None
        for key, title, desc in nettools.TOOLS:
            b = Gtk.ToggleButton(label=title, tooltip_text=desc)
            b.add_css_class("pill")
            if first:
                b.set_group(first)
            else:
                first = b
            b.connect("toggled", self._on_tool, key)
            self.tool_buttons[key] = b
            tools.append(b)
        for child in _children(tools):
            child.set_focusable(False)
        outer.append(tools)
        self.desc = label("", css=("dim-label",), wrap=True)
        outer.append(self.desc)

        # ---- Ziel + Start
        row = Gtk.Box(spacing=8)
        self.entry = Gtk.Entry(hexpand=True, placeholder_text="Hostname oder IP-Adresse, z. B. fritz.box")
        self.entry.connect("activate", lambda *_: self.start())
        row.append(self.entry)
        self.presets_btn = Gtk.MenuButton(icon_name="view-list-bullet-symbolic",
                                          tooltip_text="Ziel auswählen")
        self.presets_pop = Gtk.Popover()
        self.presets_pop.connect("show", lambda *_: self._fill_presets())
        self.presets_btn.set_popover(self.presets_pop)
        row.append(self.presets_btn)
        self.run_btn = Gtk.Button(label="Starten")
        self.run_btn.add_css_class("suggested-action")
        self.run_btn.connect("clicked", lambda *_: self.stop() if self._running() else self.start())
        row.append(self.run_btn)
        outer.append(row)

        # ---- Optionen je Werkzeug
        self.opts = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, vhomogeneous=False)
        self.w = {}
        self.opts.add_named(self._opt_box(
            ("Anzahl", self._spin("count", 1, 100, 4)), ("IP-Version", self._drop("ipver_ping", nettools.IP_VERSIONS))),
            "ping")
        self.opts.add_named(self._opt_box(
            ("Max. Sprünge", self._spin("hops", 1, 64, 30)), ("IP-Version", self._drop("ipver_tr", nettools.IP_VERSIONS))),
            "traceroute")
        short = Gtk.CheckButton(label="Nur Ergebnis (+short)")
        self.w["short"] = short
        self.opts.add_named(self._opt_box(
            ("Eintragstyp", self._drop("rtype_dig", nettools.RECORD_TYPES)),
            ("DNS-Server", self._server("server_dig")), (None, short)), "dig")
        self.opts.add_named(self._opt_box(
            ("Eintragstyp", self._drop("rtype_ns", nettools.RECORD_TYPES)),
            ("DNS-Server", self._server("server_ns"))), "nslookup")
        self.opts.add_named(self._opt_box(("DNS-Server", self._server("server_rev"))), "reverse")
        self.opts.add_named(self._opt_box(), "whois")
        outer.append(self.opts)

        # ---- Ausgabe
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, css_classes=["card"], vexpand=True)
        head = Gtk.Box(spacing=8, margin_top=8, margin_bottom=6, margin_start=12, margin_end=8)
        self.cmd_label = label("Noch kein Befehl ausgeführt", css=("monospace", "dim-label"), ellipsize=True)
        self.cmd_label.set_hexpand(True)
        self.cmd_label.set_selectable(True)
        head.append(self.cmd_label)
        self.spinner = Gtk.Spinner(visible=False)
        head.append(self.spinner)
        self.status = label("", css=("caption",))
        head.append(self.status)
        copy = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="Ausgabe kopieren")
        copy.add_css_class("flat")
        copy.connect("clicked", lambda *_: self._copy())
        head.append(copy)
        clear = Gtk.Button(icon_name="edit-clear-all-symbolic", tooltip_text="Ausgabe leeren")
        clear.add_css_class("flat")
        clear.connect("clicked", lambda *_: self.buffer.set_text(""))
        head.append(clear)
        card.append(head)
        card.append(Gtk.Separator())
        self.view = Gtk.TextView(editable=False, monospace=True, cursor_visible=False,
                                 wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=12, right_margin=12,
                                 top_margin=10, bottom_margin=10)
        self.view.add_css_class("fi-console")
        self.buffer = self.view.get_buffer()
        self.end_mark = self.buffer.create_mark("end", self.buffer.get_end_iter(), False)
        self.buffer.create_tag("cmd", weight=Pango.Weight.BOLD)
        self.buffer.create_tag("note", style=Pango.Style.ITALIC)
        sw = Gtk.ScrolledWindow(child=self.view, vexpand=True, min_content_height=220)
        card.append(sw)
        outer.append(card)

        self.tool_buttons["ping"].set_active(True)
        self._on_tool(self.tool_buttons["ping"], "ping")

    # ------------------------------------------------------------- Bausteine
    def _opt_box(self, *items):
        box = Gtk.Box(spacing=18)
        if not items:
            box.append(label("Keine weiteren Einstellungen nötig.", css=("dim-label", "caption")))
        for title, widget in items:
            if title:
                part = Gtk.Box(spacing=8)
                part.append(label(title, css="dim-label"))
                part.append(widget)
                box.append(part)
            else:
                box.append(widget)
        return box

    def _spin(self, key, lo, hi, val):
        s = Gtk.SpinButton.new_with_range(lo, hi, 1)
        s.set_value(val)
        self.w[key] = s
        return s

    def _drop(self, key, items):
        d = Gtk.DropDown.new_from_strings(items)
        self.w[key] = (d, items)
        return d

    def _server(self, key):
        e = Gtk.Entry(placeholder_text="Standard", width_chars=18)
        e.connect("activate", lambda *_: self.start())
        self.w[key] = e
        return e

    def _dropval(self, key):
        d, items = self.w[key]
        return items[d.get_selected()]

    def _options(self):
        t = self.tool
        if t == "ping":
            return {"count": int(self.w["count"].get_value()), "ipver": self._dropval("ipver_ping")}
        if t == "traceroute":
            return {"hops": int(self.w["hops"].get_value()), "ipver": self._dropval("ipver_tr")}
        if t == "dig":
            return {"rtype": self._dropval("rtype_dig"), "server": self.w["server_dig"].get_text(),
                    "short": self.w["short"].get_active()}
        if t == "nslookup":
            return {"rtype": self._dropval("rtype_ns"), "server": self.w["server_ns"].get_text()}
        if t == "reverse":
            return {"server": self.w["server_rev"].get_text()}
        return {}

    def _on_tool(self, button, key):
        if not button.get_active():
            return
        self.tool = key
        self.opts.set_visible_child_name(key)
        desc = dict((k, d) for k, _t, d in nettools.TOOLS)[key]
        self.desc.set_label(desc + (" – bitte eine IP-Adresse eingeben." if key == "reverse" else "."))

    def _fill_presets(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2,
                      margin_top=6, margin_bottom=6, margin_start=6, margin_end=6)
        presets = self.get_presets() if self.get_presets else []
        for title, target in presets:
            b = Gtk.Button()
            b.add_css_class("flat")
            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            inner.append(label(title))
            inner.append(label(target, css=("caption", "dim-label", "monospace")))
            b.set_child(inner)
            b.connect("clicked", self._use_preset, target)
            box.append(b)
        if not presets:
            box.append(label("Keine Vorschläge", css="dim-label"))
        self.presets_pop.set_child(box)

    def _use_preset(self, _b, target):
        self.presets_pop.popdown()
        self.entry.set_text(target)
        self.entry.grab_focus()

    # ---------------------------------------------------------------- Ablauf
    def _running(self):
        return self._proc is not None or self._demo_timer is not None

    def _append(self, text, tag=None):
        end = self.buffer.get_end_iter()
        if tag:
            self.buffer.insert_with_tags_by_name(end, text, tag)
        else:
            self.buffer.insert(end, text)
        self.buffer.move_mark(self.end_mark, self.buffer.get_end_iter())
        self.view.scroll_mark_onscreen(self.end_mark)

    def _set_running(self, on, status=""):
        self.run_btn.set_label("Stopp" if on else "Starten")
        if on:
            self.run_btn.remove_css_class("suggested-action")
            self.run_btn.add_css_class("destructive-action")
        else:
            self.run_btn.remove_css_class("destructive-action")
            self.run_btn.add_css_class("suggested-action")
        self.spinner.set_visible(on)
        self.spinner.set_spinning(on)
        for b in self.tool_buttons.values():
            b.set_sensitive(not on)
        self.status.set_label(status)
        for c in ("success", "error", "dim-label"):
            self.status.remove_css_class(c)

    def start(self):
        if self._running():
            return
        target = self.entry.get_text().strip()
        opts = self._options()
        if self.buffer.get_char_count():
            self._append("\n")
        try:
            argv, note = nettools.build(self.tool, target, opts)
        except nettools.InputError as e:
            self._finish_status(str(e), "error")
            return
        except FileNotFoundError as e:
            prog = str(e.args[0]) if e.args else self.tool
            self._append(f"„{prog}“ ist nicht installiert.\nInstallieren mit:  "
                         f"{nettools.install_hint(prog)}\n", "note")
            self._finish_status("Programm fehlt", "error")
            return
        cmd = " ".join(GLib.shell_quote(a) if " " in a else a for a in argv)
        self.cmd_label.set_label(f"$ {cmd}")
        self._append(f"$ {cmd}\n", "cmd")
        if note:
            self._append(note + "\n", "note")
        self._set_running(True, "läuft …")
        if self.demo:
            self._run_demo(nettools.demo_output(self.tool, target, opts))
            return
        try:
            launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE
                                                  | Gio.SubprocessFlags.STDERR_MERGE)
            self._proc = launcher.spawnv(argv)
        except GLib.Error as e:
            self._append(f"Start fehlgeschlagen: {e.message}\n", "note")
            self._proc = None
            self._set_running(False)
            self._finish_status("Fehler", "error")
            return
        self._cancel = Gio.Cancellable()
        self._user_stop = False
        self._reading = True
        self._exit_info = None
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        self._read(self._proc.get_stdout_pipe(), self._proc, decoder)
        self._proc.wait_async(self._cancel, self._on_exit, self._proc)

    def _read(self, stream, proc, decoder):
        """Blockweise lesen: ein leerer Block heißt sicher „Ende der Ausgabe“."""
        def done(s, res):
            try:
                data = s.read_bytes_finish(res).get_data() or b""
            except GLib.Error:
                data = b""
            if data:
                self._append(decoder.decode(data))
                self._read(stream, proc, decoder)
                return
            rest = decoder.decode(b"", final=True)
            if rest:
                self._append(rest)
            self._reading = False
            self._maybe_done(proc)
        stream.read_bytes_async(8192, GLib.PRIORITY_DEFAULT, None, done)

    def _on_exit(self, proc, res, _data):
        try:
            proc.wait_finish(res)
        except GLib.Error:
            pass
        if self._kill_timer:
            GLib.source_remove(self._kill_timer)
            self._kill_timer = None
        code = proc.get_exit_status() if proc.get_if_exited() else None
        self._exit_info = (code, proc.get_if_signaled() or self._user_stop)
        self._maybe_done(proc)

    def _maybe_done(self, proc):
        """Erst fertig melden, wenn der Prozess beendet UND die Ausgabe ganz gelesen ist."""
        if self._reading or self._exit_info is None or proc is not self._proc:
            return
        code, stopped = self._exit_info
        self._proc = None
        self._set_running(False)
        if stopped:
            self._finish_status("abgebrochen", "dim-label")
        elif code == 0:
            self._finish_status("fertig", "success")
        else:
            self._finish_status(f"beendet mit Code {code}", "error")

    def _finish_status(self, text, css):
        self.status.set_label(text)
        self.status.add_css_class(css)

    def stop(self):
        if self._demo_timer:
            GLib.source_remove(self._demo_timer)
            self._demo_timer = None
            self._set_running(False)
            self._finish_status("abgebrochen", "dim-label")
            return
        if self._proc:
            self._user_stop = True
            self._proc.send_signal(signal.SIGINT)
            proc = self._proc

            def kill():
                self._kill_timer = None
                if self._proc is proc:
                    proc.force_exit()
                return False
            self._kill_timer = GLib.timeout_add_seconds(2, kill)

    def shutdown(self):
        if self._proc:
            self._proc.force_exit()

    def _run_demo(self, lines):
        lines = list(lines)

        def step():
            if not lines:
                self._demo_timer = None
                self._set_running(False)
                self._finish_status("fertig", "success")
                return False
            self._append(lines.pop(0) + "\n")
            return True
        self._demo_timer = GLib.timeout_add(120, step)

    def _copy(self):
        start, end = self.buffer.get_bounds()
        self.get_clipboard().set(self.buffer.get_text(start, end, False))


def _children(w):
    c = w.get_first_child()
    while c:
        yield c
        c = c.get_next_sibling()

