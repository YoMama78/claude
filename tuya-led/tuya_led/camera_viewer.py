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
#  * OpenGL statt Vulkan: Der Vulkan-Renderer von GTK stürzte mit Videotexturen ab
#    („vkAllocateMemory … VK_ERROR_OUT_OF_DEVICE_MEMORY“). Im sicheren Modus setzt die
#    App GSK_RENDERER=cairo (reines Software-Zeichnen) und TUYA_LED_SINK=appsink.
os.environ.setdefault("GSK_RENDERER", "ngl")
os.environ.setdefault("GST_PLUGIN_FEATURE_RANK", ",".join(
    f"{name}:NONE" for name in (
        "vah264dec", "vah265dec", "vaapih264dec", "vaapih265dec", "vaapidecodebin",
        "nvh264dec", "nvh265dec", "nvh264sldec", "nvh265sldec", "v4l2h264dec", "v4l2h265dec")))
os.environ.setdefault("GST_DEBUG", "2")   # Warnungen landen im Log, das die App bei Fehlern zeigt

import argparse  # noqa: E402
import logging  # noqa: E402
import sys  # noqa: E402
import threading  # noqa: E402

import gi  # noqa: E402

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gst", "1.0")
from gi.repository import Adw, Gdk, Gio, GLib, Gst, Gtk  # noqa: E402

from . import config, theme  # noqa: E402
from .camera_sources import load_camera, load_ptz, open_in_player, redact  # noqa: E402
from .tapo import PTZLimitReached  # noqa: E402

log = logging.getLogger("tuya-led.kamera")

CODEC_HINT = ("Falls das Bild nicht startet, fehlen oft Video-Decoder. Installieren mit:\n"
              "sudo dnf install gstreamer1-plugins-good gstreamer1-plugins-bad-free "
              "gstreamer1-plugin-openh264 glib-networking")


class StreamPlayer:
    """Spielt einen Netzwerk-Stream (RTSP/RTSPS oder HLS) mit GStreamer-playbin ab.

    Bildausgabe: bevorzugt gtk4paintablesink (Paket gstreamer1-plugin-gtk4), sonst
    eine appsink, deren Bilder als Textur in ein Gtk.Picture gesetzt werden.
    """

    def __init__(self, picture: Gtk.Picture, on_playing, on_error):
        self.picture = picture
        self.on_playing, self.on_error = on_playing, on_error
        self._playing_reported = False
        self._pending = None
        self.playbin = Gst.ElementFactory.make("playbin", None)
        if self.playbin is None:
            raise RuntimeError("GStreamer-Element „playbin“ fehlt – bitte "
                               "gstreamer1-plugins-base installieren.")
        sink = None
        if os.environ.get("TUYA_LED_SINK") != "appsink":
            sink = Gst.ElementFactory.make("gtk4paintablesink", None)
        if sink is not None:
            self.mode = "gtk4paintablesink"
            picture.set_paintable(sink.get_property("paintable"))
            self.playbin.set_property("video-sink", sink)
        else:
            self.mode = "appsink"
            vbin = Gst.parse_bin_from_description(
                "videoconvert ! video/x-raw,format=RGBA ! "
                "appsink name=sink emit-signals=true max-buffers=1 drop=true", True)
            vbin.get_by_name("sink").connect("new-sample", self._on_sample)
            self.playbin.set_property("video-sink", vbin)
        self.playbin.connect("source-setup", self._on_source_setup)
        self.bus = self.playbin.get_bus()
        self.bus.add_signal_watch()
        self._bus_id = self.bus.connect("message", self._on_message)
        log.info("Bildausgabe über %s, Renderer %s", self.mode, os.environ.get("GSK_RENDERER"))

    def play(self, url: str):
        self.playbin.set_property("uri", url)
        if self.playbin.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            self.on_error("GStreamer konnte die Wiedergabe nicht starten.")

    def set_mute(self, mute: bool):
        self.playbin.set_property("mute", bool(mute))

    def stop(self):
        self.on_playing = self.on_error = lambda *_a: None
        self.playbin.set_state(Gst.State.NULL)
        try:
            self.bus.disconnect(self._bus_id)
            self.bus.remove_signal_watch()
        except Exception:  # noqa: BLE001
            pass

    # ---- GStreamer-Rückmeldungen ----
    @staticmethod
    def _on_source_setup(_playbin, source):
        factory = source.get_factory()
        if factory is not None and factory.get_name() == "rtspsrc":
            # Cloud-Kameras: TCP ist durch Router/NAT deutlich zuverlässiger als UDP
            for prop, value in (("protocols", 4), ("latency", 300)):
                try:
                    source.set_property(prop, value)
                except Exception as exc:  # noqa: BLE001
                    log.info("rtspsrc %s: %s", prop, exc)

    def _on_message(self, _bus, msg):
        t = msg.type
        if t == Gst.MessageType.ERROR:
            err, debug = msg.parse_error()
            log.warning("GStreamer-Fehler: %s (%s)", err.message, (debug or "")[:200])
            self.on_error(err.message)
        elif t == Gst.MessageType.EOS:
            self.on_error("Die Kamera hat den Stream beendet.")
        elif t == Gst.MessageType.STATE_CHANGED and msg.src is self.playbin:
            _old, new, _pending = msg.parse_state_changed()
            if new == Gst.State.PLAYING and self.mode == "gtk4paintablesink":
                self._report_playing()

    def _report_playing(self):
        if not self._playing_reported:
            self._playing_reported = True
            self.on_playing()

    def _on_sample(self, appsink):
        sample = appsink.emit("pull-sample")
        if sample is None:
            return Gst.FlowReturn.OK
        caps = sample.get_caps().get_structure(0)
        w, h = caps.get_value("width"), caps.get_value("height")
        buf = sample.get_buffer()
        ok, info = buf.map(Gst.MapFlags.READ)
        if ok:
            data = bytes(info.data)
            buf.unmap(info)
            first = self._pending is None
            self._pending = (data, w, h)
            if first:
                GLib.idle_add(self._show_frame)
        return Gst.FlowReturn.OK

    def _show_frame(self):
        frame, self._pending = self._pending, None
        if frame is None:
            return GLib.SOURCE_REMOVE
        data, w, h = frame
        tex = Gdk.MemoryTexture.new(w, h, Gdk.MemoryFormat.R8G8B8A8, GLib.Bytes.new(data), w * 4)
        self.picture.set_paintable(tex)
        self._report_playing()
        return GLib.SOURCE_REMOVE


class CameraWindow(Adw.ApplicationWindow):
    CONNECT_TIMEOUT = 25

    def __init__(self, app, device_id: str):
        super().__init__(application=app, title="Live-Bild", default_width=960, default_height=600)
        self.device_id = device_id
        self.account = None
        self._media = None
        self._playing = False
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
        self.mute_btn = Gtk.ToggleButton(icon_name="audio-volume-high-symbolic",
                                         tooltip_text="Ton aus")
        self.mute_btn.connect("toggled", self._on_mute)
        header.pack_end(self.mute_btn)
        ext = Gtk.Button(icon_name="window-new-symbolic", tooltip_text="Im externen Player öffnen")
        ext.connect("clicked", lambda _b: self._open_external())
        header.pack_end(ext)
        view.add_top_bar(header)

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        spinner = Adw.Spinner() if hasattr(Adw, "Spinner") else Gtk.Spinner(spinning=True)
        spinner.set_size_request(48, 48)
        loading = Adw.StatusPage(title="Verbinde mit der Kamera …",
                                 description="Das dauert ein paar Sekunden.")
        loading.set_child(spinner)
        self.stack.add_named(loading, "loading")

        self.picture = Gtk.Picture(hexpand=True, vexpand=True, content_fit=Gtk.ContentFit.CONTAIN,
                                   css_classes=["camera-video"])
        dbl = Gtk.GestureClick()
        dbl.connect("pressed", self._on_click)
        self.picture.add_controller(dbl)
        video = Gtk.Overlay(child=self.picture)
        # Steuerkreuz zum Schwenken/Neigen – nur sichtbar, wenn die Kamera das kann
        self.ptz = None
        self._ptz_busy = False
        self.ptz_buttons = {}
        self.ptz_pad = Gtk.Grid(row_spacing=4, column_spacing=4, halign=Gtk.Align.END,
                                valign=Gtk.Align.END, margin_end=18, margin_bottom=18,
                                visible=False)
        for icon, tip, dx, dy, col, row in (
                ("go-up-symbolic", "Nach oben (↑)", 0, 1, 1, 0),
                ("go-previous-symbolic", "Nach links (←)", -1, 0, 0, 1),
                ("go-next-symbolic", "Nach rechts (→)", 1, 0, 2, 1),
                ("go-down-symbolic", "Nach unten (↓)", 0, -1, 1, 2)):
            b = Gtk.Button(icon_name=icon, tooltip_text=tip, css_classes=["circular", "osd"])
            b.set_size_request(44, 44)
            b.connect("clicked", lambda _b, x=dx, y=dy: self._move(x, y))
            self.ptz_pad.attach(b, col, row, 1, 1)
            self.ptz_buttons[(dx, dy)] = b
        video.add_overlay(self.ptz_pad)
        self.stack.add_named(video, "video")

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
        threading.Thread(target=self._check_ptz, daemon=True).start()

    # ---------------- Schwenken/Neigen ----------------
    def _check_ptz(self):
        try:
            ptz = load_ptz(self.device_id)
            if ptz is not None and ptz.supported():
                GLib.idle_add(self._enable_ptz, ptz)
            else:
                log.info("Kamera kann nicht geschwenkt werden (oder Steuerung nicht erlaubt)")
        except Exception as exc:  # noqa: BLE001
            log.info("Schwenk-Steuerung nicht verfügbar: %s", exc)

    def _enable_ptz(self, ptz):
        self.ptz = ptz
        self.ptz_pad.set_visible(True)
        log.info("Schwenk-Steuerung aktiv")

    def _move(self, dx: int, dy: int):
        ptz = self.ptz
        btn = self.ptz_buttons.get((dx, dy))
        if ptz is None or self._ptz_busy or (btn is not None and not btn.get_sensitive()):
            return   # ein Befehl nach dem anderen; Richtung am Anschlag ist gesperrt
        self._ptz_busy = True

        def work():
            result = "ok"
            try:
                ptz.move(dx, dy)
            except PTZLimitReached:
                result = "limit"
            except Exception as exc:  # noqa: BLE001
                log.warning("Schwenken fehlgeschlagen: %s", exc)
                result = ("Die Kamera antwortet gerade nicht. Bitte kurz warten und erneut versuchen."
                          if "timeout" in str(exc).lower() or isinstance(exc, TimeoutError)
                          else f"Schwenken fehlgeschlagen: {exc}"[:120])
            GLib.idle_add(self._moved, dx, dy, result)

        threading.Thread(target=work, daemon=True).start()

    def _moved(self, dx: int, dy: int, result: str):
        self._ptz_busy = False
        if result == "limit":
            btn = self.ptz_buttons.get((dx, dy))
            if btn is not None:
                btn.set_sensitive(False)
            self.toasts.add_toast(Adw.Toast(title="Endanschlag erreicht – in diese Richtung geht es "
                                                  "nicht weiter.", timeout=3))
            return
        if result == "ok":
            # nach einer Bewegung sind die übrigen Richtungen wieder frei
            for key, b in self.ptz_buttons.items():
                if key != (dx, dy):
                    b.set_sensitive(True)
            return
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(result)))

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
        log.info("Spiele %s-Stream ab (%s…)", stream_type, redact(url)[:60])
        try:
            player = StreamPlayer(self.picture,
                                  on_playing=lambda: self._on_playing(gen),
                                  on_error=lambda msg: self._on_player_error(gen, stream_type, msg))
        except Exception as exc:  # noqa: BLE001
            self._show_error(str(exc), hint=True)
            return
        player.set_mute(self.mute_btn.get_active())
        self._media = player
        self._playing = False
        player.play(url)
        self.title_w.set_subtitle("Warte auf Bild …")
        GLib.timeout_add_seconds(self.CONNECT_TIMEOUT, self._on_timeout, gen, stream_type)

    def _on_playing(self, gen):
        if gen == self._gen and not self._playing:
            self._playing = True
            log.info("Bild läuft")
            self.stack.set_visible_child_name("video")
            fallback = getattr(self.account, "fallback_name", "HLS")
            self.title_w.set_subtitle("Live" + (f" ({fallback})" if self._tried_hls else ""))

    def _on_player_error(self, gen, stream_type, message):
        if gen != self._gen:
            return
        GLib.idle_add(self._fallback_if_current, gen, stream_type, message)

    def _fallback_if_current(self, gen, stream_type, message):
        if gen == self._gen:
            self._fallback(stream_type, message)

    def _on_timeout(self, gen, stream_type):
        if gen == self._gen and not self._playing:
            log.warning("Kein Bild nach %d s (%s)", self.CONNECT_TIMEOUT, stream_type)
            self._fallback(stream_type, "Die Kamera hat innerhalb von "
                                        f"{self.CONNECT_TIMEOUT} Sekunden kein Bild geschickt.")
        return GLib.SOURCE_REMOVE

    def _fallback(self, stream_type, message):
        if stream_type == "rtsp" and not self._tried_hls:
            log.info("Versuche Ersatz-Stream (%s)", getattr(self.account, "fallback_name", "HLS"))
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
                self._media.stop()
            except Exception:  # noqa: BLE001
                pass
        self._media = None
        self._playing = False
        self.picture.set_paintable(None)

    def _on_mute(self, btn):
        mute = btn.get_active()
        btn.set_icon_name("audio-volume-muted-symbolic" if mute else "audio-volume-high-symbolic")
        btn.set_tooltip_text("Ton an" if mute else "Ton aus")
        if self._media is not None:
            self._media.set_mute(mute)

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
        arrows = {Gdk.KEY_Up: (0, 1), Gdk.KEY_Down: (0, -1),
                  Gdk.KEY_Left: (-1, 0), Gdk.KEY_Right: (1, 0)}
        if self.ptz is not None and keyval in arrows:
            self._move(*arrows[keyval])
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
        theme.set_theme(config.load_settings().get("theme", theme.DEFAULT))
        Adw.StyleManager.get_default().set_color_scheme(
            Adw.ColorScheme.FORCE_DARK if theme.is_dark() else Adw.ColorScheme.FORCE_LIGHT)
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
    Gst.init(None)
    return CameraApp(args.device).run([sys.argv[0]])


if __name__ == "__main__":
    sys.exit(main())
