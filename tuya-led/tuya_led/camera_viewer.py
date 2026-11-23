"""Live-Bild einer Tuya/Smart-Life-Kamera – läuft als EIGENER PROZESS.

Die Video-Wiedergabe (GStreamer, Grafiktreiber) kann bei manchen Streams oder
Treibern hart abstürzen. Als eigener Prozess reißt so ein Absturz nicht die ganze
App mit; die App zeigt dann an, was passiert ist.

Aufruf (macht die App selbst):
    python3 -m tuya_led.camera_viewer --device <ID>
"""

import os

# Sichere Voreinstellungen – müssen VOR dem Laden von GTK/GStreamer gesetzt sein:
#  * keine Grafik-Auslagerung des Videos (häufige Absturzursache mit NVIDIA-Treibern)
#  * keine Hardware-Decoder (VA-API/NVDEC), stattdessen Software-Dekodierung
os.environ.setdefault("GDK_DISABLE", "offload")
os.environ.setdefault("GST_PLUGIN_FEATURE_RANK", ",".join(
    f"{name}:NONE" for name in (
        "vah264dec", "vah265dec", "vaapih264dec", "vaapih265dec", "vaapidecodebin",
        "nvh264dec", "nvh265dec", "nvh264sldec", "nvh265sldec", "v4l2h264dec", "v4l2h265dec")))
os.environ.setdefault("GST_DEBUG", "2")   # Warnungen landen im Log, das die App bei Fehlern zeigt

import argparse  # noqa: E402
import logging  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gdk, Gio, GLib, Gtk  # noqa: E402

from . import config, theme  # noqa: E402
from .backend import make_account  # noqa: E402

log = logging.getLogger("tuya-led.kamera")

EXTERNAL_PLAYERS = ("celluloid", "mpv", "vlc", "totem", "ffplay")
CODEC_HINT = ("Falls das Bild nicht startet, fehlen oft Video-Decoder. Installieren mit:\n"
              "sudo dnf install gstreamer1-plugins-good gstreamer1-plugins-bad-free "
              "gstreamer1-plugin-openh264 glib-networking")


def find_player() -> str | None:
    return next((p for p in EXTERNAL_PLAYERS if shutil.which(p)), None)


def open_in_player(url: str) -> str:
    player = find_player()
    if player is None:
        raise RuntimeError("Kein externer Player gefunden – z. B. mpv, Celluloid oder VLC installieren.")
    subprocess.Popen([player, url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return player


def load_camera(device_id: str):
    """(Name, Konto-Objekt) der Kamera aus der Konfiguration der App."""
    info = config.load_devices().get(device_id, {})
    accounts = config.load_accounts()
    acc = next((a for a in accounts if a["id"] == info.get("account")), None)
    if acc is None:  # alte Einträge ohne Konto: erstes Tuya-Konto
        acc = next((a for a in accounts if a.get("mode") != "tapo"), None)
    if acc is None:
        raise RuntimeError("Für das Live-Bild muss die Kamera zu einem verbundenen Smart-Life- "
                           "oder Tuya-Konto gehören (Menü → Konten).")
    return info.get("name", device_id), make_account(acc)


class CameraWindow(Adw.ApplicationWindow):
    CONNECT_TIMEOUT = 25

    def __init__(self, app, device_id: str):
        super().__init__(application=app, title="Live-Bild", default_width=960, default_height=600)
        self.device_id = device_id
        self.account = None
        self._media = None
        self._gen = 0
        self._tried_hls = False

        view = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title_w = Adw.WindowTitle(title="Kamera", subtitle="Live-Bild")
        header.set_title_widget(self.title_w)
        reload_btn = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Neu verbinden")
        reload_btn.connect("clicked", lambda _b: self.connect_stream())
        header.pack_start(reload_btn)
        fs = Gtk.Button(icon_name="view-fullscreen-symbolic", tooltip_text="Vollbild (F11)")
        fs.connect("clicked", lambda _b: self._toggle_fullscreen())
        header.pack_end(fs)
        ext = Gtk.Button(icon_name="window-new-symbolic", tooltip_text="Im externen Player öffnen")
        ext.connect("clicked", lambda _b: self._open_external())
        header.pack_end(ext)
        view.add_top_bar(header)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        spinner.set_size_request(48, 48)
        loading = Adw.StatusPage(title="Verbinde mit der Kamera …",
                                 description="Der Stream-Link kommt über dein Smart-Life-Konto. "
                                             "Das dauert ein paar Sekunden.")
        loading.set_child(spinner)
        self.stack.add_named(loading, "loading")

        self.video = Gtk.Video(autoplay=True, hexpand=True, vexpand=True, css_classes=["camera-video"])
        dbl = Gtk.GestureClick()
        dbl.connect("pressed", self._on_click)
        self.video.add_controller(dbl)
        self.stack.add_named(self.video, "video")

        self.error_page = Adw.StatusPage(icon_name="dialog-warning-symbolic", title="Kein Live-Bild")
        btns = Gtk.Box(spacing=12, halign=Gtk.Align.CENTER)
        retry = Gtk.Button(label="Erneut verbinden", css_classes=["pill", "suggested-action"])
        retry.connect("clicked", lambda _b: self.connect_stream())
        btns.append(retry)
        ext2 = Gtk.Button(label="Im externen Player öffnen", css_classes=["pill"])
        ext2.connect("clicked", lambda _b: self._open_external())
        btns.append(ext2)
        self.error_page.set_child(btns)
        self.stack.add_named(self.error_page, "error")

        self.toasts = Adw.ToastOverlay(child=self.stack)
        view.set_content(self.toasts)
        self.set_content(view)

        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.add_controller(keys)
        self.connect("close-request", self._on_close)
        self._load()

    # ---------------- Start ----------------
    def _load(self):
        def work():
            try:
                name, account = load_camera(self.device_id)
                GLib.idle_add(self._loaded, name, account, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._loaded, None, None, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _loaded(self, name, account, err):
        if err:
            self._show_error(err, hint=False)
            return
        self.account = account
        self.set_title(f"{name} – Live-Bild")
        self.title_w.set_title(name)
        self.connect_stream()

    # ---------------- Verbindung ----------------
    def connect_stream(self, stream_type: str = "rtsp"):
        if self.account is None:
            self._load()
            return
        if stream_type == "rtsp":
            self._tried_hls = False
        self._gen += 1
        gen = self._gen
        self._stop()
        self.stack.set_visible_child_name("loading")
        self.title_w.set_subtitle("Verbinde …")
        account = self.account

        def work():
            try:
                url = account.stream_url(self.device_id, stream_type)
                GLib.idle_add(self._play, gen, url, stream_type, None)
            except Exception as exc:  # noqa: BLE001
                GLib.idle_add(self._play, gen, None, stream_type, str(exc))

        threading.Thread(target=work, daemon=True).start()

    def _play(self, gen, url, stream_type, err):
        if gen != self._gen:
            return
        if err:
            log.warning("Stream-Link (%s) fehlgeschlagen: %s", stream_type, err)
            self._fallback(stream_type, err)
            return
        log.info("Spiele %s-Stream ab (%s…)", stream_type, url.split("?")[0][:60])
        media = Gtk.MediaFile.new_for_file(Gio.File.new_for_uri(url))
        media.connect("notify::prepared", self._on_prepared, gen)
        media.connect("notify::error", self._on_media_error, gen, stream_type)
        self._media = media
        self.video.set_media_stream(media)
        media.play()
        self.title_w.set_subtitle("Warte auf Bild …")
        GLib.timeout_add_seconds(self.CONNECT_TIMEOUT, self._on_timeout, gen, stream_type)

    def _on_prepared(self, media, _p, gen):
        if gen == self._gen and media.is_prepared():
            log.info("Bild läuft")
            self.stack.set_visible_child_name("video")
            self.title_w.set_subtitle("Live" + (" (HLS)" if self._tried_hls else ""))

    def _on_media_error(self, media, _p, gen, stream_type):
        error = media.get_error()
        if gen != self._gen or error is None:
            return
        log.warning("Wiedergabefehler (%s): %s", stream_type, error.message)
        self._fallback(stream_type, error.message)

    def _on_timeout(self, gen, stream_type):
        if gen == self._gen and (self._media is None or not self._media.is_prepared()):
            log.warning("Kein Bild nach %d s (%s)", self.CONNECT_TIMEOUT, stream_type)
            self._fallback(stream_type, "Die Kamera hat innerhalb von "
                                        f"{self.CONNECT_TIMEOUT} Sekunden kein Bild geschickt.")
        return GLib.SOURCE_REMOVE

    def _fallback(self, stream_type, message):
        if stream_type == "rtsp" and not self._tried_hls:
            log.info("Versuche HLS statt RTSP")
            self._tried_hls = True
            self.connect_stream("hls")
        else:
            self._show_error(message, hint=True)

    def _show_error(self, message: str, hint: bool):
        self._stop()
        text = message + ("\n\n" + CODEC_HINT if hint else "")
        self.error_page.set_description(GLib.markup_escape_text(text))
        self.stack.set_visible_child_name("error")
        self.title_w.set_subtitle("Nicht verbunden")

    def _stop(self):
        if self._media is not None:
            try:
                self._media.pause()
                self._media.clear()
            except Exception:  # noqa: BLE001
                pass
        self._media = None
        self.video.set_media_stream(None)

    # ---------------- Bedienung ----------------
    def _on_click(self, _gesture, n_press, _x, _y):
        if n_press == 2:
            self._toggle_fullscreen()

    def _toggle_fullscreen(self):
        if self.is_fullscreen():
            self.unfullscreen()
        else:
            self.fullscreen()

    def _on_key(self, _ctl, keyval, _code, _state):
        if keyval == Gdk.KEY_F11:
            self._toggle_fullscreen()
            return True
        if keyval == Gdk.KEY_Escape and self.is_fullscreen():
            self.unfullscreen()
            return True
        return False

    def _open_external(self):
        account = self.account
        if account is None:
            return

        def work():
            try:
                # frischer Link: die Links der Tuya-Cloud gelten nur kurz
                player = open_in_player(account.stream_url(self.device_id, "rtsp"))
                msg = f"Geöffnet in {player}"
            except Exception as exc:  # noqa: BLE001
                msg = str(exc)
            GLib.idle_add(self.toasts.add_toast, Adw.Toast(title=GLib.markup_escape_text(msg)))

        threading.Thread(target=work, daemon=True).start()

    def _on_close(self, *_a):
        self._gen += 1
        self._stop()
        return False


class CameraApp(Adw.Application):
    def __init__(self, device_id: str):
        super().__init__(application_id="io.github.TuyaLED.Kamera",
                         flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.device_id = device_id

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)
        provider = Gtk.CssProvider()
        css = theme.css()
        if hasattr(provider, "load_from_string"):
            provider.load_from_string(css)
        else:
            provider.load_from_data(css.encode(), -1)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), provider,
                                                  Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

    def do_activate(self):
        (self.props.active_window or CameraWindow(self, self.device_id)).present()


def main() -> int:
    logging.basicConfig(level=logging.INFO, stream=sys.stderr,
                        format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser()
    parser.add_argument("--device", required=True)
    args, _rest = parser.parse_known_args()
    return CameraApp(args.device).run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
