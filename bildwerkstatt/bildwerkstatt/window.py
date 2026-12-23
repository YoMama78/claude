"""Hauptfenster: Bildfläche links, Werkzeuge rechts."""

import threading
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import image, theme
from .canvas import Canvas
from .config import APP_ID, APP_NAME, VERSION

REPO_URL = "https://github.com/YoMama78/claude/tree/main/bildwerkstatt"
# Seitenverhältnisse zum Zuschneiden: lange durch kurze Seite, None = frei oder vom Bild abhängig
RATIOS = {"Frei": None, "Original": None, "Quadrat": 1, "5:4": 5 / 4, "4:3": 4 / 3, "3:2": 3 / 2, "16:9": 16 / 9}
UNDO_STEPS = 10   # shortcut: jeder Schritt hält das ganze Bild im Speicher, bei Bedarf auf Dateien auslagern
ABOUT_DETAILS = """Bilder zuschneiden, drehen, spiegeln, vergrößern, verkleinern, vom Hintergrund befreien, den Hintergrund unscharf stellen und mit KI hochskalieren.

Alles läuft auf deinem Rechner, auch das Freistellen mit dem KI-Modell IS-Net und das Hochskalieren mit \
Real-ESRGAN auf der Grafikkarte: Kein Bild wird hochgeladen. \
Deine Originaldatei bleibt unverändert, solange du sie beim Speichern nicht selbst als Ziel wählst.

Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."""


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME, default_width=1070, default_height=1100)
        self.set_size_request(720, 480)
        self.path = None
        self.history = []    # letzter Eintrag = aktuelles Bild
        self.saved = None    # zuletzt geöffnetes oder gespeichertes Bild
        self.busy = False
        self._syncing = False
        self._mask = (None, None)   # (Bild, Maske), damit das Modell beim Ausprobieren nicht neu rechnet
        self._build()
        self._update()
        self.connect("close-request", self._on_close)

    # Aufbau

    def _build(self):
        for name, callback, keys in (
            ("open", self._choose_open, "<Control>o"), ("save", self._choose_save, "<Control>s"),
            ("undo", self._undo, "<Control>z"), ("rotate-left", lambda: self._rotate(False), "<Control><Shift>r"),
            ("rotate-right", lambda: self._rotate(True), "<Control>r"),
            ("mirror-horizontal", lambda: self._mirror(True), None),
            ("mirror-vertical", lambda: self._mirror(False), None),
            ("crop", self._crop, "<Control>Return"), ("resize", self._resize, None),
            ("cutout", self._cutout, None), ("blur", self._blur, None), ("upscale-2", lambda: self._upscale(2), None),
            ("upscale-4", lambda: self._upscale(4), None), ("about", self._show_about, None),
        ):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, cb=callback: cb())
            self.add_action(action)
            if keys:
                self.get_application().set_accels_for_action(f"win.{name}", [keys])

        for name, value in (("ratio", "Frei"), ("format", "quer")):
            action = Gio.SimpleAction.new_stateful(name, GLib.VariantType.new("s"), GLib.Variant("s", value))
            action.connect("change-state", self._on_ratio)
            self.add_action(action)

        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=APP_NAME)
        header.set_title_widget(self.title)
        header.pack_start(Gtk.Button(label="Öffnen", action_name="win.open", tooltip_text="Bild öffnen (Strg+O)"))
        header.pack_start(Gtk.Button(icon_name="edit-undo-symbolic", action_name="win.undo",
                                     tooltip_text="Rückgängig (Strg+Z)"))
        menu = Gio.Menu()
        themes = Gio.Menu()
        for key, label in theme.THEMES.items():
            themes.append(label, f"app.theme::{key}")
        menu.append_submenu("Design", themes)
        menu.append(f"Über {APP_NAME}", "win.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                       tooltip_text="Hauptmenü"))
        save = Gtk.Button(label="Speichern …", action_name="win.save", tooltip_text="Speichern unter (Strg+S)")
        save.add_css_class("suggested-action")
        header.pack_end(save)
        self.spinner = Adw.Spinner(visible=False)
        header.pack_end(self.spinner)

        self.canvas = Canvas()
        self.canvas.connect("selection-changed", lambda *_: self._sync_selection())
        empty = Adw.StatusPage(icon_name="image-x-generic-symbolic", title="Bild öffnen",
                               description="Zieh ein Bild hierher oder wähle eine Datei aus.")
        button = Gtk.Button(label="Datei auswählen", action_name="win.open", halign=Gtk.Align.CENTER)
        button.add_css_class("pill")
        button.add_css_class("suggested-action")
        empty.set_child(button)
        self.stack = Gtk.Stack(hexpand=True)
        self.stack.add_named(empty, "empty")
        self.stack.add_named(self.canvas, "image")

        self.tools = self._build_tools()
        content = Gtk.Box()
        content.append(self.stack)
        content.append(self.tools)

        view = Adw.ToolbarView(content=content)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=view)
        self.set_content(self.toasts)

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._on_drop)
        self.add_controller(drop)
        keys = Gtk.EventControllerKey()
        keys.connect("key-pressed", self._on_key)
        self.canvas.add_controller(keys)

    def _build_tools(self):
        page = Adw.PreferencesPage(width_request=330, hexpand=False)

        def button(label, action):
            return Gtk.Button(label=label, action_name=f"win.{action}", hexpand=True)

        def icon_button(icon, label, action):
            b = Gtk.Button(icon_name=icon, action_name=f"win.{action}", tooltip_text=label)
            b.update_property([Gtk.AccessibleProperty.LABEL], [label])
            return b

        def toggle(label, action, value):
            return Gtk.ToggleButton(label=label, action_name=f"win.{action}", hexpand=True, css_classes=["choice"],
                                    action_target=GLib.Variant("s", value))

        def group(title, description, rows, *buttons):
            g = Adw.PreferencesGroup(title=title or "", description=description)
            for row in rows:
                g.add(row)
            if buttons:
                box = Gtk.Box(spacing=8, homogeneous=True, margin_top=12 if rows else 0)
                for b in buttons:
                    box.append(b)
                g.add(box)
            page.add(g)

        group("Drehen und spiegeln", None, [],
              icon_button("object-rotate-left-symbolic", "Nach links drehen (Strg+Umschalt+R)", "rotate-left"),
              icon_button("object-rotate-right-symbolic", "Nach rechts drehen (Strg+R)", "rotate-right"),
              icon_button("object-flip-horizontal-symbolic", "Waagerecht spiegeln", "mirror-horizontal"),
              icon_button("object-flip-vertical-symbolic", "Senkrecht spiegeln", "mirror-vertical"))

        blur = Gtk.Box(spacing=8)
        blur.append(Gtk.Label(label="Unschärfe"))
        self.blur_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 1, 10, 1)
        self.blur_scale.set_value(5)
        self.blur_scale.set_digits(0)
        self.blur_scale.set_draw_value(True)
        self.blur_scale.set_value_pos(Gtk.PositionType.RIGHT)
        self.blur_scale.set_hexpand(True)
        self.blur_scale.update_property([Gtk.AccessibleProperty.LABEL], ["Stärke der Unschärfe"])
        blur.append(self.blur_scale)
        remove, unsharp = button("Entfernen", "cutout"), button("Unscharf stellen", "blur")
        remove.set_tooltip_text("Alles außer dem Motiv wird durchsichtig")
        unsharp.set_tooltip_text("Alles außer dem Motiv wird weichgezeichnet, Stärke mit dem Regler")
        group("Hintergrund", "Erkennt das Motiv mit KI", [blur], remove, unsharp)

        # Pixel und Prozent je als Zeile, Breite und Höhe nebeneinander
        size = Gtk.Grid(row_spacing=6, column_spacing=8)
        for col, text in ((1, "Breite"), (2, "Höhe")):
            size.attach(Gtk.Label(label=text, xalign=0, css_classes=["dim-label"]), col, 0, 1, 1)
        self.size_spins = {}
        for row, unit in ((1, "Pixel"), (2, "Prozent")):
            size.attach(Gtk.Label(label=unit, xalign=0), 0, row, 1, 1)
            for col, is_width in ((1, True), (2, False)):
                spin = Gtk.SpinButton.new_with_range(1, 1, 1)
                spin.set_hexpand(True)
                spin.update_property([Gtk.AccessibleProperty.LABEL],
                                     [f"{'Breite' if is_width else 'Höhe'} in {unit}"])
                spin.connect("value-changed", self._on_size_spin, unit == "Prozent", is_width)
                size.attach(spin, col, row, 1, 1)
                self.size_spins[unit, is_width] = spin
        percents = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True, margin_top=6)
        for i, pct in enumerate((25, 50, 75, 150, 200, 300)):
            b = Gtk.Button(label=f"{pct} %")
            b.connect("clicked", lambda _b, p=pct: self._set_size(round(self.current.width * p / 100)))
            percents.attach(b, i % 3, i // 3, 1, 1)
        size.attach(percents, 0, 3, 3, 1)
        size.attach(Gtk.Label(label="Mit KI", xalign=0, margin_top=6), 0, 4, 1, 1)
        for col, factor in ((1, 2), (2, 4)):
            b = button(f"{factor}-fach", f"upscale-{factor}")
            b.set_margin_top(6)
            b.set_tooltip_text(f"{factor}-fach vergrößern und dabei schärfen (Real-ESRGAN, rechnet auf der Grafikkarte)")
            size.attach(b, col, 4, 1, 1)
        group("Größe", "Seitenverhältnis bleibt erhalten", [size], button("Größe ändern", "resize"))

        self.sel_rows = [Adw.SpinRow.new_with_range(0, 1, 1) for _ in range(4)]
        for row, title in zip(self.sel_rows, ("Abstand links", "Abstand oben", "Breite", "Höhe")):
            row.set_title(title)
            row.connect("notify::value", self._on_selection_row)
        exact = Adw.ExpanderRow(title="Genaue Werte in Pixeln")
        for row in self.sel_rows:
            exact.add_row(row)
        ratios = Gtk.Grid(row_spacing=6, column_spacing=6, column_homogeneous=True)
        for i, name in enumerate(RATIOS):
            ratios.attach(toggle(name, "ratio", name), i % 2, i // 2, 1, 1)
        ratios.attach(toggle("Querformat", "format", "quer"), 0, 4, 1, 1)
        ratios.attach(toggle("Hochformat", "format", "hoch"), 1, 4, 1, 1)
        group("Zuschneiden", "Verhältnis wählen oder Rahmen aufziehen", [ratios])
        group(None, None, [exact], button("Zuschneiden", "crop"))
        return page

    # Zustand

    @property
    def current(self):
        return self.history[-1] if self.history else None

    @property
    def dirty(self):
        return self.current is not self.saved

    def _update(self):
        """Titel, Knöpfe und Felder an das aktuelle Bild anpassen."""
        im, ready = self.current, not self.busy
        for name in ("save", "rotate-left", "rotate-right", "mirror-horizontal", "mirror-vertical", "cutout",
                     "blur", "upscale-2", "upscale-4"):
            self.lookup_action(name).set_enabled(ready and im is not None)
        self.lookup_action("open").set_enabled(ready)
        self.lookup_action("undo").set_enabled(ready and len(self.history) > 1)
        self.tools.set_visible(im is not None)
        self.tools.set_sensitive(ready)
        self.canvas.set_sensitive(ready)
        self.spinner.set_visible(self.busy)
        self.stack.set_visible_child_name("image" if im else "empty")
        if im:
            self.title.set_title(("• " if self.dirty else "") + self.path.name)
            self.title.set_subtitle(f"{im.width} × {im.height} Pixel")
        self._sync_crop_actions()

    def _sync_crop_actions(self):
        im, ready = self.current, not self.busy
        self.lookup_action("crop").set_enabled(
            ready and im is not None and self.canvas.selection not in (None, (0, 0, *im.size)))
        self.lookup_action("resize").set_enabled(
            ready and im is not None and self._target_size() != im.size)

    def _show_image(self):
        im = self.current
        self.canvas.set_image(im)
        self.lookup_action("format").set_state(GLib.Variant("s", "quer" if im.width >= im.height else "hoch"))
        self._set_ratio("Frei")
        top = image.max_width(im)
        self._syncing = True
        self.size_spins["Pixel", True].set_range(1, top)
        self.size_spins["Pixel", False].set_range(1, max(im.height, round(top * im.height / im.width)))
        for is_width in (True, False):
            self.size_spins["Prozent", is_width].set_range(1, max(100, top * 100 // im.width))
        self._syncing = False
        self._set_size(im.width)
        self._update()

    def _push(self, im):
        self.history = [*self.history, im][-UNDO_STEPS - 1:]
        self._show_image()

    def _run(self, work, done):
        """work() im Thread ausführen, danach done(ergebnis) in der Oberfläche; Fehler werden zur Meldung."""
        if self.busy:
            return
        self.busy = True
        self._update()

        def finish(result, error):
            self.busy = False
            if error:
                self._toast(error)
                self._update()
            else:
                done(result)

        def thread():
            try:
                result, error = work(), None
            except image.ImageError as e:
                result, error = None, str(e)
            except Exception as e:  # noqa: BLE001 – sonst bliebe das Fenster für immer gesperrt
                result, error = None, f"Das hat nicht geklappt: {e}"
            GLib.idle_add(finish, result, error)

        threading.Thread(target=thread, daemon=True).start()

    def _toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(text)))

    # Felder und Auswahl

    def _sync_selection(self):
        if self.current is None:
            return
        width, height = self.current.size
        x, y, w, h = self.canvas.selection or (0, 0, width, height)
        self._syncing = True
        for row, value, low, high in zip(self.sel_rows, (x, y, w, h), (0, 0, 1, 1),
                                         (width - 1, height - 1, width, height)):
            row.set_range(low, high)
            row.set_value(value)
        self._syncing = False
        self._sync_crop_actions()

    def _set_ratio(self, name):
        self.lookup_action("ratio").set_state(GLib.Variant("s", name))
        self.lookup_action("format").set_enabled(name not in ("Frei", "Quadrat"))
        width, height = self.current.size
        ratio = max(width, height) / min(width, height) if name == "Original" else RATIOS[name]
        if ratio and self.lookup_action("format").get_state().get_string() == "hoch":
            ratio = 1 / ratio
        self.canvas.ratio = ratio

    def _on_ratio(self, action, value):
        action.set_state(value)
        self._set_ratio(self.lookup_action("ratio").get_state().get_string())
        if self.canvas.ratio:
            self.canvas.set_selection(image.largest(self.current.size, self.canvas.ratio))

    def _on_selection_row(self, changed, _pspec):
        if self._syncing or self.current is None:
            return
        width, height = self.current.size
        x, y, w, h = (int(r.get_value()) for r in self.sel_rows)
        if ratio := self.canvas.ratio:
            wanted = h * ratio if changed is self.sel_rows[3] else w
            wanted = min(wanted, width - x, (height - y) * ratio)
            w, h = max(1, round(wanted)), max(1, round(wanted / ratio))
        self.canvas.set_selection((x, y, min(w, width - x), min(h, height - y)))
        self._sync_selection()   # begrenzte Werte auch dann zeigen, wenn der Rahmen gleich bleibt

    def _on_size_spin(self, spin, percent, is_width):
        if self._syncing or self.current is None:
            return
        im = self.current
        value = spin.get_value() * (im.width if is_width else im.height) / 100 if percent else spin.get_value()
        self._set_size(round(value if is_width else value * im.width / im.height))

    def _set_size(self, width):
        """Alle vier Größenfelder auf eine Zielbreite setzen, die Höhe folgt dem Seitenverhältnis."""
        im = self.current
        width = max(1, min(width, int(self.size_spins["Pixel", True].get_adjustment().get_upper())))
        height = max(1, round(width * im.height / im.width))
        self._syncing = True
        for (unit, is_width), spin in self.size_spins.items():
            px, full = (width, im.width) if is_width else (height, im.height)
            spin.set_value(px if unit == "Pixel" else round(px * 100 / full))
        self._syncing = False
        self._sync_crop_actions()

    def _target_size(self):
        return int(self.size_spins["Pixel", True].get_value()), int(self.size_spins["Pixel", False].get_value())

    def _on_key(self, _ctrl, key, _code, _state):
        if key == Gdk.KEY_Escape and self.canvas.selection:
            self.canvas.set_selection(None)
            return True
        return False

    # Bearbeiten

    def _rotate(self, clockwise):
        im = self.current
        self._run(lambda: image.rotate(im, clockwise), self._push)

    def _mirror(self, horizontal):
        im = self.current
        self._run(lambda: image.mirror(im, horizontal), self._push)

    def _crop(self):
        im, sel = self.current, self.canvas.selection
        self._run(lambda: image.crop(im, sel), self._push)

    def _resize(self):
        im, size = self.current, self._target_size()
        self._run(lambda: image.resize(im, *size), self._push)

    def _mask_for(self, im):
        """Maske aus dem Zwischenspeicher oder neu vom Modell (läuft im Hintergrund-Thread)."""
        if self._mask[0] is not im:
            self._mask = (im, image.foreground_mask(im))
        return self._mask[1]

    def _cutout(self, blur=False):
        if not image.can_remove_background():
            dlg = Adw.AlertDialog(heading="Motiverkennung ist nicht eingerichtet",
                                  body="Es fehlen das KI-Modell oder seine Python-Umgebung. "
                                       "Starte dafür install.sh aus dem Ordner der Bildwerkstatt.")
            dlg.add_response("ok", "Schließen")
            dlg.present(self)
            return
        im, strength = self.current, self.blur_scale.get_value()
        if blur:
            self._run(lambda: image.blur_background(im, self._mask_for(im), strength), self._push)
        else:
            self._run(lambda: image.apply_mask(im, self._mask_for(im)), self._push)

    def _blur(self):
        self._cutout(blur=True)

    def _upscale(self, factor):
        if not image.can_upscale():
            dlg = Adw.AlertDialog(heading="Hochskalieren ist nicht eingerichtet",
                                  body="Es fehlen das Programm Real-ESRGAN oder sein KI-Modell. "
                                       "Starte dafür install.sh aus dem Ordner der Bildwerkstatt.")
            dlg.add_response("ok", "Schließen")
            dlg.present(self)
            return
        im = self.current
        self._run(lambda: image.upscale(im, factor), self._push)

    def _undo(self):
        self.history.pop()
        self._show_image()

    # Dateien

    def _confirm_discard(self, then):
        if not self.dirty:
            then()
            return
        dlg = Adw.AlertDialog(heading="Änderungen verwerfen?",
                              body=f"„{self.path.name}“ hat Änderungen, die noch nicht gespeichert sind.")
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("discard", "Verwerfen")
        dlg.set_response_appearance("discard", Adw.ResponseAppearance.DESTRUCTIVE)
        dlg.set_close_response("cancel")
        dlg.connect("response", lambda _d, r: then() if r == "discard" else None)
        dlg.present(self)

    def open_file(self, gfile):
        path = gfile.get_path()
        if path is None:
            self._toast("Nur Dateien auf diesem Rechner lassen sich öffnen")
            return

        def opened(im):
            self.path = Path(path)
            self.history = [im]
            self.saved = im
            self._show_image()

        self._confirm_discard(lambda: self._run(lambda: image.load(path), opened))

    def _on_drop(self, _target, files, _x, _y):
        if self.busy or not files.get_files():
            return False
        self.open_file(files.get_files()[0])
        return True

    def _choose_open(self):
        images = Gtk.FileFilter(name="Bilder")
        images.add_pixbuf_formats()
        images.add_mime_type("image/*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(images)
        dlg = Gtk.FileDialog(title="Bild öffnen", filters=filters)

        def chosen(dialog, result):
            try:
                self.open_file(dialog.open_finish(result))
            except GLib.Error:   # abgebrochen
                pass

        dlg.open(self, None, chosen)

    def _choose_save(self):
        im = self.current
        suffix = self.path.suffix.lower()
        if suffix not in image.FORMATS or (im.mode == "RGBA" and suffix in (".jpg", ".jpeg")):
            suffix = ".png"
        dlg = Gtk.FileDialog(title="Bild speichern", initial_name=f"{self.path.stem}-bearbeitet{suffix}",
                             initial_folder=Gio.File.new_for_path(str(self.path.parent)))

        def chosen(dialog, result):
            try:
                path = dialog.save_finish(result).get_path()
            except GLib.Error:   # abgebrochen
                return
            if path is None:
                self._toast("Speichern geht nur auf diesem Rechner")
                return
            self.save_to(path)

        dlg.save(self, None, chosen)

    def save_to(self, path):
        im = self.current

        def saved(_result):
            self.saved = im
            self._update()
            white = im.mode == "RGBA" and Path(path).suffix.lower() in (".jpg", ".jpeg")
            self._toast(f"Gespeichert: {Path(path).name}"
                        + (" (JPG kennt keine Transparenz, Hintergrund ist weiß)" if white else ""))

        self._run(lambda: image.save(im, path), saved)

    def _on_close(self, *_):
        if self.busy:
            self._toast("Bitte kurz warten, das Bild wird noch bearbeitet")
            return True
        if self.dirty:
            self._confirm_discard(self.destroy)
            return True
        return False

    def _show_about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", REPO_URL)
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self)
