"""Anmeldedialog für das Google-Konto.

Google erlaubt für Keep keine normale App-Anmeldung. Der Weg führt über die
Seite „EmbeddedSetup“: Nach der Anmeldung setzt Google ein Cookie
„oauth_token“, das einmalig gegen einen dauerhaften Master-Token getauscht
wird. Der Master-Token wird im Schlüsselbund gespeichert.
"""

import threading

from gi.repository import Adw, GLib, Gtk

from .backend import exchange_oauth_token
from .config import EMBEDDED_SETUP_URL

try:
    import gi

    gi.require_version("WebKit", "6.0")
    from gi.repository import WebKit

    HAVE_WEBKIT = True
except (ImportError, ValueError):
    WebKit = None
    HAVE_WEBKIT = False

USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64; rv:140.0) Gecko/20100101 Firefox/140.0"
)


class LoginDialog(Adw.Window):
    def __init__(self, parent, backend):
        super().__init__(
            modal=True,
            transient_for=parent,
            default_width=560,
            default_height=720,
            title="Bei Google anmelden",
        )
        self.backend = backend
        self._poll = 0
        self._busy = False
        self._handler = backend.connect("login-done", self._on_login_done)
        self.connect("close-request", self._on_close)

        self.nav = Adw.NavigationView()
        self.set_content(self.nav)
        self.toast = Adw.ToastOverlay()

        self.nav.add(self._page_start())

    # ------------------------------------------------------------ Seiten
    def _page_start(self):
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        overlay = Adw.ToastOverlay()
        self.toast = overlay
        tv.set_content(overlay)

        page = Adw.PreferencesPage()
        overlay.set_child(page)

        intro = Adw.PreferencesGroup()
        status = Adw.StatusPage(
            icon_name="de.andreasrohr.KeepNotizen",
            title="Google Keep verbinden",
            description=(
                "Melde dich einmalig mit deinem Google-Konto an. Danach bleibt "
                "die App angemeldet; der Zugangsschlüssel liegt sicher im "
                "GNOME-Schlüsselbund."
            ),
        )
        status.add_css_class("compact")
        intro.add(status)
        page.add(intro)

        group = Adw.PreferencesGroup(title="Konto")
        self.email_row = Adw.EntryRow(title="Google-Adresse (z. B. name@gmail.com)")
        self.email_row.set_input_purpose(Gtk.InputPurpose.EMAIL)
        group.add(self.email_row)
        page.add(group)

        ways = Adw.PreferencesGroup(title="Anmeldeweg")
        if HAVE_WEBKIT:
            row = Adw.ActionRow(
                title="Im App-Fenster anmelden",
                subtitle="Empfohlen – der Token wird automatisch übernommen",
                activatable=True,
            )
            row.add_prefix(Gtk.Image(icon_name="web-browser-symbolic"))
            row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
            row.connect("activated", lambda *_: self._go_browser())
            ways.add(row)
        row = Adw.ActionRow(
            title="Token manuell einfügen",
            subtitle="Anmeldung im normalen Browser, Cookie „oauth_token“ kopieren",
            activatable=True,
        )
        row.add_prefix(Gtk.Image(icon_name="dialog-password-symbolic"))
        row.add_suffix(Gtk.Image(icon_name="go-next-symbolic"))
        row.connect("activated", lambda *_: self._go_manual())
        ways.add(row)
        if not HAVE_WEBKIT:
            ways.set_description(
                "Tipp: Mit installiertem WebKitGTK (Paket „webkitgtk6.0“) geht "
                "die Anmeldung direkt im App-Fenster."
            )
        page.add(ways)

        return Adw.NavigationPage(title="Anmelden", child=tv, tag="start")

    def _email(self):
        email = self.email_row.get_text().strip()
        if "@" not in email:
            self.toast.add_toast(Adw.Toast(title="Bitte zuerst die Google-Adresse eingeben"))
            self.email_row.grab_focus()
            return None
        return email

    def _go_browser(self):
        email = self._email()
        if not email:
            return
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.web_spinner = Gtk.Spinner(spinning=False)
        header.pack_end(self.web_spinner)
        tv.add_top_bar(header)

        self.web_hint = Gtk.Label(
            label=(
                "Melde dich an und klicke auf „Ich stimme zu“. Bleibt die Seite "
                "danach beim Laden hängen, ist das normal – die App übernimmt automatisch."
            ),
            wrap=True,
            xalign=0,
            margin_start=12,
            margin_end=12,
            margin_top=8,
            margin_bottom=8,
        )
        self.web_hint.add_css_class("dim-label")
        tv.add_top_bar(self.web_hint)

        session = WebKit.NetworkSession.new_ephemeral()
        view = WebKit.WebView(network_session=session, vexpand=True)
        view.get_settings().set_user_agent(USER_AGENT)
        view.load_uri(EMBEDDED_SETUP_URL)
        tv.set_content(view)
        self.cookie_manager = session.get_cookie_manager()
        self._email_value = email
        self._found = False
        if self._poll:
            GLib.source_remove(self._poll)
        self._poll = GLib.timeout_add(1000, self._poll_cookie)

        page = Adw.NavigationPage(title="Google-Anmeldung", child=tv, tag="browser")
        page.connect("hidden", self._stop_poll)
        self.nav.push(page)

    def _stop_poll(self, *_):
        if self._poll:
            GLib.source_remove(self._poll)
            self._poll = 0

    def _poll_cookie(self):
        if self._found:
            return False
        self.cookie_manager.get_cookies(
            "https://accounts.google.com/", None, self._on_cookies
        )
        return True

    def _on_cookies(self, manager, result):
        try:
            cookies = manager.get_cookies_finish(result)
        except GLib.Error:
            return
        for c in cookies or []:
            if c.get_name() == "oauth_token" and not self._found:
                self._found = True
                self._stop_poll()
                self.web_spinner.set_spinning(True)
                self.web_hint.set_label("Anmeldung erkannt – verbinde mit Google Keep …")
                self._exchange(self._email_value, c.get_value())
                break

    def _go_manual(self):
        email = self._email()
        if not email:
            return
        self._email_value = email
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        overlay = Adw.ToastOverlay()
        tv.set_content(overlay)
        page = Adw.PreferencesPage()
        overlay.set_child(page)

        steps = Adw.PreferencesGroup(
            title="So geht’s",
            description=(
                "1. Auf „Anmeldeseite öffnen“ klicken und mit deinem Konto anmelden.\n"
                "2. „Ich stimme zu“ anklicken. Die Seite lädt danach endlos – das ist normal.\n"
                "3. Entwicklerwerkzeuge öffnen (F12) → Firefox: „Web-Speicher“, "
                "Chrome: „Anwendung“ → Cookies → accounts.google.com.\n"
                "4. Den Wert des Cookies „oauth_token“ (beginnt mit „oauth2_4/“) kopieren "
                "und unten einfügen. Er ist nur wenige Minuten gültig.\n\n"
                "Hast du schon einen Master-Token (beginnt mit „aas_et/“), kannst du "
                "auch den direkt einfügen."
            ),
        )
        page.add(steps)
        open_group = Adw.PreferencesGroup()
        open_btn = Gtk.Button(label="Anmeldeseite öffnen", halign=Gtk.Align.CENTER)
        open_btn.add_css_class("pill")
        open_btn.connect("clicked", self._open_external)
        open_group.add(open_btn)
        page.add(open_group)

        group = Adw.PreferencesGroup()
        self.token_row = Adw.PasswordEntryRow(title="oauth_token oder Master-Token")
        group.add(self.token_row)
        page.add(group)

        btn_group = Adw.PreferencesGroup()
        box = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER, margin_top=12)
        self.manual_spinner = Gtk.Spinner()
        self.manual_btn = Gtk.Button(label="Anmelden")
        self.manual_btn.add_css_class("suggested-action")
        self.manual_btn.add_css_class("pill")
        self.manual_btn.connect("clicked", self._manual_submit)
        self.token_row.connect("entry-activated", self._manual_submit)
        box.append(self.manual_spinner)
        box.append(self.manual_btn)
        btn_group.add(box)
        page.add(btn_group)

        self.manual_toast = overlay
        self.nav.push(Adw.NavigationPage(title="Token einfügen", child=tv, tag="manual"))

    def _open_external(self, *_):
        launcher = Gtk.UriLauncher.new(EMBEDDED_SETUP_URL)
        launcher.launch(self, None, None, None)

    def _manual_submit(self, *_):
        token = self.token_row.get_text().strip()
        if not token:
            return
        self.manual_btn.set_sensitive(False)
        self.manual_spinner.set_spinning(True)
        if token.startswith("aas_et/"):
            self._busy = True
            self.backend.login(self._email_value, token)
        else:
            self._exchange(self._email_value, token)

    # ------------------------------------------------------------ Ablauf
    def _exchange(self, email, oauth_token):
        self._busy = True

        def work():
            try:
                master = exchange_oauth_token(email, oauth_token)
                GLib.idle_add(self.backend.login, email, master)
            except Exception as e:
                GLib.idle_add(self._fail, f"Token-Tausch fehlgeschlagen: {e}")

        threading.Thread(target=work, daemon=True).start()

    def _on_login_done(self, backend, ok, msg):
        if not self._busy:
            return
        self._busy = False
        if ok:
            self.close()
        else:
            self._fail(msg)

    def _fail(self, msg):
        self._busy = False
        if hasattr(self, "manual_btn"):
            self.manual_btn.set_sensitive(True)
            self.manual_spinner.set_spinning(False)
        if getattr(self, "web_spinner", None):
            self.web_spinner.set_spinning(False)
        dlg = Adw.AlertDialog(heading="Anmeldung fehlgeschlagen", body=msg)
        dlg.add_response("ok", "OK")
        dlg.present(self)
        tag = self.nav.get_visible_page().get_tag()
        if tag == "browser":
            self.nav.pop()
        return False

    def _on_close(self, *_):
        self._stop_poll()
        self.backend.disconnect(self._handler)
        return False
