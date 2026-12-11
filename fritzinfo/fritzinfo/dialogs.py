"""Dialoge: Verbindung einrichten, Rohdaten anzeigen."""

import json

from gi.repository import Adw, Gdk, Gtk

from . import config
from .fritzbox import FritzBox
from .util import run_async


class SetupDialog(Adw.Dialog):
    """Zugangsdaten eingeben und Verbindung testen."""

    def __init__(self, cfg, on_connected, error=None):
        super().__init__(title="Mit FRITZ!Box verbinden", content_width=480)
        self.cfg = cfg
        self.on_connected = on_connected

        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        tv.add_top_bar(header)

        page = Adw.PreferencesPage()
        intro = Adw.PreferencesGroup(
            description="FritzInfo nutzt die TR-064-Schnittstelle und die Weboberfläche deiner "
                        "FRITZ!Box. Der Benutzer braucht die Berechtigung „FRITZ!Box Einstellungen“; "
                        "unter Heimnetz › Netzwerk › Netzwerkeinstellungen muss „Zugriff für "
                        "Anwendungen zulassen“ aktiv sein.")
        page.add(intro)

        g = Adw.PreferencesGroup(title="Zugang")
        self.host = Adw.EntryRow(title="Adresse", text=cfg.get("host") or "fritz.box")
        self.user = Adw.EntryRow(title="Benutzername (leer = zuletzt angemeldeter)",
                                 text=cfg.get("user") or "")
        self.password = Adw.PasswordEntryRow(title="Passwort")
        pw = config.get_password(cfg.get("host"), cfg.get("user"))
        if pw:
            self.password.set_text(pw)
        self.password.connect("entry-activated", lambda *_: self._connect())
        for r in (self.host, self.user, self.password):
            g.add(r)
        self.remember = Adw.SwitchRow(title="Passwort im Schlüsselbund speichern",
                                      active=cfg.get("save_password", True))
        if not config.keyring_available():
            self.remember.set_active(False)
            self.remember.set_sensitive(False)
            self.remember.set_subtitle("libsecret nicht installiert – Passwort gilt nur für diese Sitzung")
        g.add(self.remember)
        page.add(g)

        g2 = Adw.PreferencesGroup(title="Aktualisierung")
        adj = Gtk.Adjustment(lower=0, upper=3600, step_increment=10, page_increment=60,
                             value=cfg.get("interval", 60))
        self.interval = Adw.SpinRow(title="Alle Daten neu laden alle … Sekunden",
                                    subtitle="0 = nur manuell (F5). Der Live-Durchsatz läuft immer.",
                                    adjustment=adj)
        g2.add(self.interval)
        page.add(g2)

        g3 = Adw.PreferencesGroup()
        self.status = Gtk.Label(wrap=True, xalign=0, visible=False)
        self.status.add_css_class("error")
        g3.add(self.status)
        btn_box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=6)
        self.spinner = Gtk.Spinner(visible=False)
        btn_box.append(self.spinner)
        self.button = Gtk.Button(label="Verbinden")
        self.button.add_css_class("pill")
        self.button.add_css_class("suggested-action")
        self.button.connect("clicked", lambda *_: self._connect())
        btn_box.append(self.button)
        g3.add(btn_box)
        page.add(g3)

        tv.set_content(page)
        self.set_child(tv)
        if error:
            self._show_error(error)

    def _show_error(self, msg):
        self.status.set_label(str(msg))
        self.status.set_visible(True)

    def _connect(self):
        host = self.host.get_text().strip() or "fritz.box"
        user = self.user.get_text().strip()
        password = self.password.get_text()
        if not password:
            self._show_error("Bitte das Passwort eingeben.")
            return
        self.status.set_visible(False)
        self.button.set_sensitive(False)
        self.spinner.set_visible(True)
        self.spinner.start()
        box = FritzBox(host, user, password)

        def done(model):
            self.spinner.stop()
            self.spinner.set_visible(False)
            self.button.set_sensitive(True)
            old_host, old_user = self.cfg.get("host"), self.cfg.get("user")
            self.cfg.update(host=host, user=user, interval=int(self.interval.get_value()),
                            save_password=self.remember.get_active(),
                            theme=config.load().get("theme", config.DEFAULTS["theme"]))
            config.save(self.cfg)
            if self.remember.get_active():
                if (old_host, old_user) != (host, user):
                    config.clear_password(old_host, old_user)
                config.store_password(host, user, password)
            else:
                config.clear_password(host, user)
            self.close()
            self.on_connected(box, model)

        def fail(err):
            self.spinner.stop()
            self.spinner.set_visible(False)
            self.button.set_sensitive(True)
            self._show_error(err)

        run_async(box.connect, done, fail)


class RawDataDialog(Adw.Dialog):
    """Zeigt die zuletzt empfangenen Rohdaten – hilfreich bei abweichendem FRITZ!OS."""

    def __init__(self, raw):
        super().__init__(title="Rohdaten (Diagnose)", content_width=820, content_height=640)
        text = json.dumps(raw, indent=2, ensure_ascii=False, default=str) if raw else \
            "Noch keine Daten empfangen."
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        copy = Gtk.Button(icon_name="edit-copy-symbolic", tooltip_text="In die Zwischenablage kopieren")
        copy.connect("clicked", lambda *_: (Gdk.Display.get_default().get_clipboard().set(text),
                                            copy.set_icon_name("object-select-symbolic")))
        header.pack_start(copy)
        tv.add_top_bar(header)
        view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR,
                            left_margin=12, right_margin=12, top_margin=12, bottom_margin=12)
        view.get_buffer().set_text(text)
        tv.set_content(Gtk.ScrolledWindow(child=view, vexpand=True))
        self.set_child(tv)
