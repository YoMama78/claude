"""Hauptfenster: Bild öffnen oder hineinziehen, Ergebnis mit Begründung anzeigen."""

import threading

from gi.repository import Adw, Gdk, Gio, GLib, Gtk

from . import theme
from .check import BELEGT, KI, UNKLAR, check
from .config import APP_ID, APP_NAME, VERSION

REPO_URL = "https://github.com/YoMama78/claude/tree/main/slopcheck"
ABOUT_DETAILS = (
    "SlopCheck sucht in einem Bild nach Hinweisen darauf, woher es stammt: signierte Content Credentials "
    "(C2PA) und Metadaten, die Bildgeneratoren hinterlassen. Alles geschieht lokal, kein Bild verlässt den "
    "Rechner.\n\n"
    "Zusätzlich schätzen zwei Erkennungsmodelle anhand des Bildinhalts; nur wenn beide sehr sicher sind, "
    "erscheint ein Hinweis. Fehlende Hinweise beweisen nicht, dass ein Bild echt ist.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)
VERDICTS = {
    KI: ("Hinweise auf KI", "Das Bild gibt selbst an, mit KI erzeugt oder verändert worden zu sein."),
    BELEGT: ("Herkunft belegt", "Eine vertrauenswürdige Signatur nennt das Bild eine Kameraaufnahme."),
    UNKLAR: ("Nicht feststellbar", "Keine belastbaren Hinweise. Das heißt nicht, dass das Bild echt ist."),
}


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME, default_width=640, default_height=820)
        self.busy = False

        header = Adw.HeaderBar()
        header.pack_start(Gtk.Button(label="Öffnen …", action_name="win.open", tooltip_text="Bild öffnen (Strg+O)"))
        menu = Gio.Menu()
        themes = Gio.Menu()
        for key, label in theme.THEMES.items():
            themes.append(label, f"app.theme::{key}")
        menu.append_submenu("Design", themes)
        menu.append(f"Über {APP_NAME}", "win.about")
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                       tooltip_text="Hauptmenü"))
        self.spinner = Adw.Spinner(visible=False)
        header.pack_end(self.spinner)

        empty = Adw.StatusPage(icon_name=APP_ID, title="Bild prüfen",
                               description="Zieh ein Bild hierher oder wähle eine Datei aus.")
        button = Gtk.Button(label="Datei auswählen", action_name="win.open", halign=Gtk.Align.CENTER)
        button.add_css_class("pill")
        button.add_css_class("suggested-action")
        empty.set_child(button)

        self.picture = Gtk.Picture(height_request=260, content_fit=Gtk.ContentFit.CONTAIN)
        self.verdict = Gtk.Label(wrap=True, accessible_role=Gtk.AccessibleRole.STATUS)
        self.verdict.add_css_class("title-1")
        self.explanation = Gtk.Label(wrap=True, justify=Gtk.Justification.CENTER)
        self.facts_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        result = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                         margin_top=18, margin_bottom=18, margin_start=12, margin_end=12)
        for widget in (self.picture, self.verdict, self.explanation, self.facts_box):
            result.append(widget)

        self.stack = Gtk.Stack()
        self.stack.add_named(empty, "empty")
        self.stack.add_named(Gtk.ScrolledWindow(child=Adw.Clamp(child=result, maximum_size=600),
                                                hscrollbar_policy=Gtk.PolicyType.NEVER), "result")
        view = Adw.ToolbarView(content=self.stack)
        view.add_top_bar(header)
        self.toasts = Adw.ToastOverlay(child=view)
        self.set_content(self.toasts)

        for name, callback in (("open", self._choose), ("about", self._show_about)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, cb=callback: cb())
            self.add_action(action)
        app.set_accels_for_action("win.open", ["<Control>o"])

        drop = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        drop.connect("drop", self._on_drop)
        self.add_controller(drop)

    def _on_drop(self, _target, value, _x, _y):
        files = value.get_files()
        if files:
            self.open_file(files[0])
        return bool(files)

    def _choose(self):
        images = Gtk.FileFilter(name="Bilder")
        images.add_mime_type("image/*")
        filters = Gio.ListStore.new(Gtk.FileFilter)
        filters.append(images)
        dialog = Gtk.FileDialog(title="Bild öffnen", filters=filters)

        def done(dlg, res):
            try:
                self.open_file(dlg.open_finish(res))
            except GLib.Error:
                pass   # abgebrochen

        dialog.open(self, None, done)

    def open_file(self, file):
        path = file.get_path()
        if self.busy:
            return
        if not path:
            self.toasts.add_toast(Adw.Toast(title="Nur lokale Dateien lassen sich prüfen."))
            return
        self.busy = True
        self.spinner.set_visible(True)

        def work():
            try:
                result, error = check(path), None
            except (OSError, ValueError) as exc:
                result, error = None, str(exc)
            GLib.idle_add(self._show, file, result, error)

        threading.Thread(target=work, daemon=True).start()

    def _show(self, file, result, error):
        self.busy = False
        self.spinner.set_visible(False)
        if error:
            self.toasts.add_toast(Adw.Toast(title=GLib.markup_escape_text(error)))
            return False
        verdict, facts = result
        title, text = VERDICTS[verdict]
        self.picture.set_file(file)
        self.picture.set_alternative_text(file.get_basename())
        self.verdict.set_label(title)
        self.verdict.set_css_classes(["title-1", "verdict", verdict])
        self.explanation.set_label(text)
        group = Adw.PreferencesGroup(title="Gefunden")
        for name, value in facts or [("Metadaten", "Nichts Auffälliges")]:
            row = Adw.ActionRow(title=name, subtitle=value, use_markup=False, subtitle_selectable=True)
            row.set_title_lines(0)
            row.set_subtitle_lines(0)
            group.add(row)
        old = self.facts_box.get_first_child()
        if old:
            self.facts_box.remove(old)
        self.facts_box.append(group)
        self.stack.set_visible_child_name("result")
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
