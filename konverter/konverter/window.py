"""Hauptfenster: drei Reiter (Bilder, Video, Audio), Einstellungen rechts, Umwandeln unten."""

import os
import threading
from pathlib import Path

from gi.repository import Adw, Gdk, Gio, GLib, GObject, Gtk

from . import formats, theme
from .config import APP_ID, APP_NAME, VERSION
from .engine import Converter, Job, Tools, out_dir_for
from .engine import PDF_ENGINES
from .formats import AUDIO, DOC, IMAGE, KINDS, PDF, SHEET, SLIDES, TEXT, VIDEO

REPO_URL = "https://github.com/YoMama78/claude/tree/main/konverter"
ABOUT_DETAILS = (
    "Konverter wandelt Bilder, Videos, Audiodateien und Dokumente in andere Formate um – einzeln "
    "oder stapelweise, per Drag & Drop, über „Öffnen mit“ oder per Rechtsklick in Nautilus.\n\n"
    "Bilder: PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO und PDF, dazu Kamera-RAW wie ORF. "
    "Video: MP4, WebM, MKV, MOV, AVI, GIF und Real Video, auch nur die Tonspur. "
    "Audio: MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF und Real Audio. "
    "Dokumente: Texte, Tabellen und Präsentationen von Word bis PowerPoint; PDFs werden zu "
    "bearbeitbarem Word oder ODT, Scans laufen vorher durch eine Texterkennung.\n\n"
    "Die eigentliche Arbeit erledigen bewährte freie Werkzeuge: ffmpeg, ImageMagick, Pandoc, "
    "LibreOffice, poppler und ocrmypdf. Vorhandene Dateien werden nie überschrieben.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)
MAX_SIZES = [0, 3840, 2560, 1920, 1280, 800, 512, 256]
HEIGHTS = [0, 2160, 1440, 1080, 720, 480, 360]
QUALITIES = ["high", "medium", "small"]
BITRATES = [96, 128, 160, 192, 256, 320]
RATES = [0, 44100, 48000, 96000]
CHANNELS = [0, 2, 1]
PAPERS = ["a4", "a5", "letter"]
TARGET_KEYS = {IMAGE: "image_target", VIDEO: "video_target", AUDIO: "audio_target", DOC: "doc_target"}

FORMAT_HINTS = {
    IMAGE: "PNG, JPG, WebP, AVIF, HEIC, JPEG XL, GIF, TIFF, BMP, ICO, PDF, SVG und Kamera-RAW (ORF, DNG, CR2, NEF …)",
    VIDEO: "MP4, WebM, MKV, MOV, AVI, GIF, Real Video (RM, RMVB), MPG, FLV, WMV, 3GP …",
    AUDIO: "MP3, M4A, AAC, WAV, FLAC, OGG, Opus, AIFF, Real Audio (RA), WMA …",
    DOC: "Texte (Word, ODT, RTF, Markdown, HTML, EPUB, LaTeX, Pages …), PDFs und Scans, Tabellen (Excel, ODS, CSV, "
         "Numbers) und Präsentationen (PowerPoint, ODP, Keynote) – mit Pandoc und LibreOffice",
}


class FileRow(Adw.ActionRow):
    def __init__(self, job, window):
        super().__init__(activatable=True, use_markup=False)
        self.job = job
        self.window = window
        self.add_css_class("file-row")
        self.set_title(job.path.name)
        self.set_title_lines(1)
        self.set_subtitle_lines(2)
        self.set_tooltip_text(str(job.path))

        icon = Gtk.Image.new_from_icon_name(formats.icon_for(job.path, job.kind))
        icon.set_pixel_size(24)
        self.add_prefix(icon)

        badge = Gtk.Label(label=(formats.ext_of(job.path) or "?").upper(), valign=Gtk.Align.CENTER)
        badge.add_css_class("kind-badge")
        self.add_suffix(badge)

        self.progress = Gtk.ProgressBar(valign=Gtk.Align.CENTER, visible=False)
        self.add_suffix(self.progress)
        self.state_icon = Gtk.Image(visible=False, valign=Gtk.Align.CENTER)
        self.state_icon.add_css_class("state-icon")
        self.add_suffix(self.state_icon)

        self.folder_btn = Gtk.Button(icon_name="folder-open-symbolic", valign=Gtk.Align.CENTER,
                                     tooltip_text="Im Ordner zeigen", visible=False)
        self.folder_btn.add_css_class("flat")
        self.folder_btn.connect("clicked", lambda *_: self.window.show_in_folder(self.job))
        self.add_suffix(self.folder_btn)

        self.remove_btn = Gtk.Button(icon_name="window-close-symbolic", valign=Gtk.Align.CENTER,
                                     tooltip_text="Aus der Liste entfernen")
        self.remove_btn.add_css_class("flat")
        self.remove_btn.add_css_class("circular")
        self.remove_btn.connect("clicked", lambda *_: self.window.remove_job(self.job))
        self.add_suffix(self.remove_btn)
        self.connect("activated", lambda *_: self.window.open_result(self.job))
        self.update()

    def update(self):
        j = self.job
        for s in ("wait", "run", "done", "fail", "cancel"):
            self.remove_css_class(f"state-{s}")
        self.add_css_class(f"state-{j.state}")
        running = j.state == Job.RUNNING
        self.progress.set_visible(running)
        self.remove_btn.set_sensitive(not running)
        self.folder_btn.set_visible(j.state == Job.DONE)
        if running and j.progress is not None:
            self.progress.set_fraction(j.progress)
        if j.state == Job.WAITING:
            parent = j.path.parent.name or str(j.path.parent)
            self.set_subtitle(f"{formats.human_size(j.size)} · {parent}")
            self.state_icon.set_visible(False)
        elif running:
            self.set_subtitle("Wird umgewandelt …" if j.progress is None else f"Wird umgewandelt … {int(j.progress * 100)} %")
            self.state_icon.set_visible(False)
        elif j.state == Job.DONE:
            sizes = sum(p.stat().st_size for p in j.outputs if p.is_file())
            self.set_subtitle(f"→ {j.message} · {formats.human_size(sizes)}")
            self.state_icon.set_from_icon_name("object-select-symbolic")
            self.state_icon.set_tooltip_text("Fertig")
            self.state_icon.set_visible(True)
        elif j.state == Job.FAILED:
            self.set_subtitle(j.message)
            self.state_icon.set_from_icon_name("dialog-error-symbolic")
            self.state_icon.set_tooltip_text(j.message)
            self.state_icon.set_visible(True)
        else:
            self.set_subtitle("Abgebrochen")
            self.state_icon.set_from_icon_name("media-playback-stop-symbolic")
            self.state_icon.set_visible(True)


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title=APP_NAME)
        self.app = app
        self.settings = app.settings
        self.set_default_size(1020, 720)
        self.set_size_request(360, 480)
        self.tools = None
        self.converter = None
        self.running = False
        self.jobs = {k: [] for k in KINDS}
        self.lists = {}
        self.empty_stacks = {}
        self.pages = {}
        self.target_rows = {}
        self.pending_paths = []
        self._pulse_id = 0

        self._build()
        self._setup_actions()
        self._setup_drop()
        self._refresh_counts()
        threading.Thread(target=self._detect_tools, daemon=True).start()

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------

    def _build(self):
        self.toasts = Adw.ToastOverlay()
        tv = Adw.ToolbarView()
        self.toasts.set_child(tv)
        self.set_content(self.toasts)

        header = Adw.HeaderBar()
        add_btn = Gtk.Button(icon_name="list-add-symbolic", action_name="win.add",
                             tooltip_text="Dateien hinzufügen (Strg+O)")
        header.pack_start(add_btn)

        self.stack = Adw.ViewStack()
        self.switcher = Adw.ViewSwitcher(stack=self.stack, policy=Adw.ViewSwitcherPolicy.WIDE)
        header.set_title_widget(self.switcher)

        menu = Gio.Menu()
        sec = Gio.Menu()
        sec.append("Dateien hinzufügen …", "win.add")
        sec.append("Liste leeren", "win.clear")
        menu.append_section(None, sec)
        design = Gio.Menu()
        for key, title in theme.THEMES.items():
            design.append(title, f"app.theme::{key}")
        look = Gio.Menu()
        look.append_submenu("Design", design)
        menu.append_section(None, look)
        sec2 = Gio.Menu()
        sec2.append("Werkzeuge und Formate", "win.tools")
        sec2.append("Tastenkürzel", "win.shortcuts")
        sec2.append(f"Über {APP_NAME}", "win.about")
        menu.append_section(None, sec2)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                                       tooltip_text="Hauptmenü"))
        self.sidebar_btn = Gtk.ToggleButton(icon_name="sidebar-show-right-symbolic",
                                            tooltip_text="Einstellungen (F9)", active=True)
        header.pack_end(self.sidebar_btn)
        tv.add_top_bar(header)

        # Inhalt: Liste links, Einstellungen rechts
        self.split = Adw.OverlaySplitView(sidebar_position=Gtk.PackType.END, min_sidebar_width=330,
                                          max_sidebar_width=400, sidebar_width_fraction=0.36)
        self.split.bind_property("show-sidebar", self.sidebar_btn, "active",
                                 GObject.BindingFlags.BIDIRECTIONAL | GObject.BindingFlags.SYNC_CREATE)
        self.settings_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.split.set_sidebar(self.settings_stack)
        self.split.set_content(self.stack)
        tv.set_content(self.split)

        for kind in KINDS:
            self._build_kind_page(kind)
        self._build_output_group()
        self.stack.connect("notify::visible-child-name", self._on_page_changed)
        self.stack.set_visible_child_name(IMAGE)
        self._on_page_changed()

        # Unten: Umschalter für schmale Fenster und Aktionsleiste
        self.switcher_bar = Adw.ViewSwitcherBar(stack=self.stack)
        tv.add_bottom_bar(self.switcher_bar)
        bar = Gtk.ActionBar()
        self.summary = Gtk.Label(xalign=0, ellipsize=3)
        self.summary.add_css_class("summary")
        bar.pack_start(self.summary)
        self.convert_btn = Gtk.Button(label="Umwandeln", action_name="win.convert")
        self.convert_btn.add_css_class("suggested-action")
        self.convert_btn.add_css_class("pill")
        self.cancel_btn = Gtk.Button(label="Abbrechen", visible=False)
        self.cancel_btn.add_css_class("destructive-action")
        self.cancel_btn.add_css_class("pill")
        self.cancel_btn.connect("clicked", lambda *_: self._cancel())
        bar.pack_end(self.convert_btn)
        bar.pack_end(self.cancel_btn)
        tv.add_bottom_bar(bar)

        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 760sp"))
        bp.add_setter(self.split, "collapsed", True)
        bp.add_setter(self.split, "show-sidebar", False)
        bp.add_setter(self.switcher_bar, "reveal", True)
        bp.add_setter(self.switcher, "visible", False)
        self.add_breakpoint(bp)

    def _build_kind_page(self, kind):
        empty = Adw.StatusPage(icon_name=formats.ICONS[kind], title=f"{formats.TITLES[kind]} hierher ziehen",
                               description=FORMAT_HINTS[kind])
        empty.add_css_class("drop-hint")
        btn = Gtk.Button(label="Dateien auswählen …", halign=Gtk.Align.CENTER, action_name="win.add")
        btn.add_css_class("pill")
        btn.add_css_class("suggested-action")
        empty.set_child(btn)

        listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START)
        listbox.add_css_class("boxed-list")
        listbox.add_css_class("file-list")
        clamp = Adw.Clamp(maximum_size=900, child=listbox)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, child=clamp, vexpand=True)

        st = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        st.add_named(empty, "empty")
        st.add_named(scroll, "list")
        page = self.stack.add_titled_with_icon(st, kind, formats.TITLES[kind], formats.ICONS[kind])
        self.pages[kind] = page
        self.lists[kind] = listbox
        self.empty_stacks[kind] = st

        prefs = Adw.PreferencesPage()
        self.settings_stack.add_named(prefs, kind)
        {IMAGE: self._image_settings, VIDEO: self._video_settings, AUDIO: self._audio_settings,
         DOC: self._doc_settings}[kind](prefs)

    # --- Hilfen für Einstellungszeilen ---
    def _combo(self, title, labels, values, key, subtitle=None, on_change=None):
        row = Adw.ComboRow(title=title, model=Gtk.StringList.new(labels))
        if subtitle:
            row.set_subtitle(subtitle)
        cur = self.settings.get(key)
        row.set_selected(values.index(cur) if cur in values else 0)

        def changed(r, _p):
            i = r.get_selected()
            if 0 <= i < len(values):
                self.settings.set(key, values[i])
            if on_change:
                on_change()
        row.connect("notify::selected", changed)
        return row

    def _spin(self, title, lo, hi, step, key, subtitle=None):
        row = Adw.SpinRow.new_with_range(lo, hi, step)
        row.set_title(title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_value(int(self.settings.get(key)))
        row.connect("notify::value", lambda r, _p: self.settings.set(key, int(r.get_value())))
        return row

    def _switch(self, title, key, subtitle=None):
        row = Adw.SwitchRow(title=title)
        if subtitle:
            row.set_subtitle(subtitle)
        row.set_active(bool(self.settings.get(key)))
        row.connect("notify::active", lambda r, _p: self.settings.set(key, r.get_active()))
        return row

    def _target_row(self, kind, prefs):
        keys = formats.target_keys(kind)
        labels = [formats.target_info(kind, k)[0] for k in keys]
        key = TARGET_KEYS[kind]
        if self.settings.get(key) not in keys:
            self.settings.set(key, keys[0])
        row = self._combo("Umwandeln in", labels, keys, key, on_change=lambda: self._on_target_changed(kind))
        row.set_use_subtitle(False)
        self.target_rows[kind] = (row, keys)
        group = Adw.PreferencesGroup(title="Zielformat")
        group.add(row)
        prefs.add(group)
        return group

    def _image_settings(self, prefs):
        self._target_row(IMAGE, prefs)
        g = Adw.PreferencesGroup(title="Bild")
        g.add(self._spin("Qualität", 1, 100, 1, "image_quality",
                         "JPG, WebP, AVIF, HEIC, JPEG XL – 100 ist bei WebP verlustfrei"))
        g.add(self._combo("Maximale Größe",
                          ["Original"] + [f"{s} px" for s in MAX_SIZES[1:]],
                          MAX_SIZES, "image_max", "Längste Seite, nur verkleinern"))
        g.add(self._switch("Metadaten entfernen", "image_strip", "EXIF, GPS-Position, Kameradaten"))
        prefs.add(g)
        g2 = Adw.PreferencesGroup(title="PDF")
        self.merge_row = self._switch("Mehrere Bilder in eine PDF", "pdf_merge",
                                      "Reihenfolge wie in der Liste")
        g2.add(self.merge_row)
        g2.add(self._spin("Auflösung beim Zerlegen", 72, 600, 25, "pdf_dpi",
                          "dpi, wenn PDF-Seiten zu Bildern werden"))
        prefs.add(g2)

    def _video_settings(self, prefs):
        self._target_row(VIDEO, prefs)
        g = Adw.PreferencesGroup(title="Video")
        self.video_rows = [
            self._combo("Qualität", ["Hoch", "Mittel", "Klein"], QUALITIES, "video_quality",
                        "Hoch = größere Datei"),
            self._combo("Auflösung", ["Original"] + [f"{h}p" for h in HEIGHTS[1:]], HEIGHTS, "video_height",
                        "Nur verkleinern, Seitenverhältnis bleibt"),
            self._switch("Ton entfernen", "video_noaudio"),
        ]
        for r in self.video_rows:
            g.add(r)
        prefs.add(g)
        g2 = Adw.PreferencesGroup(title="GIF")
        self.gif_row = self._spin("Bilder pro Sekunde", 5, 30, 1, "gif_fps",
                                  "Ohne Auflösung wird ein GIF höchstens 640 px breit")
        g2.add(self.gif_row)
        prefs.add(g2)
        self.video_note = Adw.PreferencesGroup(
            description="Tonqualität, Abtastrate und Kanäle stellst du im Reiter Audio ein.")
        prefs.add(self.video_note)

    def _audio_settings(self, prefs):
        self._target_row(AUDIO, prefs)
        g = Adw.PreferencesGroup(title="Ton")
        self.bitrate_row = self._combo("Bitrate", [f"{b} kbit/s" for b in BITRATES], BITRATES, "audio_bitrate",
                                       "Gilt nicht für WAV, FLAC und AIFF")
        g.add(self.bitrate_row)
        self.rate_row = self._combo("Abtastrate", ["Original", "44,1 kHz", "48 kHz", "96 kHz"], RATES, "audio_rate")
        g.add(self.rate_row)
        self.channel_row = self._combo("Kanäle", ["Original", "Stereo", "Mono"], CHANNELS, "audio_channels")
        g.add(self.channel_row)
        prefs.add(g)

    def _doc_settings(self, prefs):
        group = Adw.PreferencesGroup(title="Zielformat",
                                     description="Jede Datei bekommt das Ziel ihrer Art.")
        self.doc_target_rows = {}
        for cat, title, setting, table, prefix in (
                (TEXT, "Texte", "doc_target", formats.DOC_TARGETS, ""),
                (SHEET, "Tabellen", "sheet_target", formats.SHEET_TARGETS, formats.SHEET_PREFIX),
                (SLIDES, "Präsentationen", "slide_target", formats.SLIDE_TARGETS, formats.SLIDE_PREFIX),
                (PDF, "PDF-Dateien", "pdf_target", formats.PDF_TARGETS, formats.PDF_PREFIX)):
            keys = list(table)
            if self.settings.get(setting) not in keys:
                self.settings.set(setting, keys[0])
            row = self._combo(title, [table[k][0] for k in keys], keys, setting,
                              on_change=lambda: self._on_target_changed(DOC))
            row.set_use_subtitle(False)
            row.add_prefix(Gtk.Image.new_from_icon_name(formats.CATEGORY_ICONS[cat]))
            self.doc_target_rows[cat] = (row, keys, prefix)
            group.add(row)
        self.target_rows[DOC] = self.doc_target_rows[TEXT][:2]
        prefs.add(group)

        go = Adw.PreferencesGroup(title="Office")
        go.add(self._switch("Layout mit LibreOffice erhalten", "doc_use_lo",
                            "Kopfzeilen, Seitenumbrüche und Layout bleiben. Aus: Pandoc mit Formatvorlage"))
        self.sheet_all_row = self._switch("Jedes Tabellenblatt als CSV", "sheet_all",
                                          "Aus: nur das erste Blatt")
        go.add(self.sheet_all_row)
        prefs.add(go)
        self.office_group = go

        gp = Adw.PreferencesGroup(title="PDF und Scans")
        gp.add(self._combo("Texterkennung (OCR)", ["Automatisch", "Bei jeder PDF", "Nie"],
                           ["auto", "always", "never"], "pdf_ocr",
                           "Automatisch = nur Scans ohne Text"))
        gp.add(self._combo("Sprache der Texterkennung", ["Deutsch und Englisch", "Deutsch", "Englisch"],
                           ["deu+eng", "deu", "eng"], "pdf_ocr_lang"))
        prefs.add(gp)
        self.pdf_ocr_group = gp

        g = Adw.PreferencesGroup(title="Dokument")
        g.add(self._switch("Inhaltsverzeichnis", "doc_toc", "Aus den Überschriften erzeugen"))
        g.add(self._switch("Überschriften nummerieren", "doc_number", "1, 1.1, 1.2 …"))
        prefs.add(g)

        g2 = Adw.PreferencesGroup(title="Formatvorlage",
                                  description="Schriften, Farben und Absatzformate aus einer eigenen Datei "
                                              "übernehmen – für Word, ODT und PowerPoint.")
        self.ref_row = Adw.ActionRow(title="Vorlage", activatable=True, use_markup=False)
        self.ref_clear = Gtk.Button(icon_name="edit-clear-symbolic", valign=Gtk.Align.CENTER,
                                    tooltip_text="Keine Vorlage verwenden")
        self.ref_clear.add_css_class("flat")
        self.ref_clear.connect("clicked", lambda *_: (self.settings.set("doc_reference", ""),
                                                       self._update_ref_row()))
        self.ref_row.add_suffix(self.ref_clear)
        self.ref_row.add_suffix(Gtk.Image.new_from_icon_name("document-open-symbolic"))
        self.ref_row.connect("activated", lambda *_: self._choose_reference())
        g2.add(self.ref_row)
        prefs.add(g2)
        self.ref_group = g2

        g3 = Adw.PreferencesGroup(title="PDF")
        self.engine_row = self._combo("PDF-Programm", ["Automatisch"] + PDF_ENGINES, ["auto"] + PDF_ENGINES,
                                      "doc_pdf_engine", on_change=lambda: self._on_target_changed(DOC))
        g3.add(self.engine_row)
        g3.add(self._combo("Papierformat", ["A4", "A5", "US Letter"], PAPERS, "doc_paper"))
        prefs.add(g3)
        self.pdf_group = g3
        self._update_ref_row()

    def _update_ref_row(self):
        ref = self.settings.get("doc_reference")
        self.ref_row.set_subtitle(Path(ref).name if ref else "Keine – Pandoc-Standard")
        self.ref_clear.set_visible(bool(ref))

    def _choose_reference(self):
        dlg = Gtk.FileDialog(title="Formatvorlage wählen", modal=True)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        f = Gtk.FileFilter(name="Word, ODT, PowerPoint")
        for e in ("docx", "dotx", "odt", "ott", "pptx", "potx"):
            f.add_suffix(e)
        filters.append(f)
        dlg.set_filters(filters)

        def done(d, res):
            try:
                file = d.open_finish(res)
            except GLib.Error:
                return
            if file and file.get_path():
                self.settings.set("doc_reference", file.get_path())
                self._update_ref_row()
                self._on_target_changed(DOC)
        dlg.open(self, None, done)

    def _build_output_group(self):
        g = Adw.PreferencesGroup(title="Speichern")
        mode = self._combo("Speicherort", ["Neben der Originaldatei", "In einem Ordner"], ["same", "folder"],
                           "out_mode", on_change=self._update_output_rows)
        g.add(mode)
        self.folder_row = Adw.ActionRow(title="Ordner", activatable=True, use_markup=False)
        self.folder_row.add_suffix(Gtk.Image.new_from_icon_name("folder-open-symbolic"))
        self.folder_row.connect("activated", lambda *_: self._choose_folder())
        g.add(self.folder_row)
        g.add(self._spin("Gleichzeitige Umwandlungen", 1, 8, 1, "parallel",
                         "Mehr ist schneller, braucht aber mehr Rechenleistung"))
        self.output_group = g
        self._update_output_rows()

    def _update_output_rows(self):
        self.folder_row.set_sensitive(self.settings.get("out_mode") == "folder")
        self.folder_row.set_subtitle(_short_path(self.settings.get("out_dir")))

    def _on_page_changed(self, *_):
        kind = self.stack.get_visible_child_name() or IMAGE
        self.settings_stack.set_visible_child_name(kind)
        prefs = self.settings_stack.get_child_by_name(kind)
        parent = self.output_group.get_parent()
        if parent is not None:
            page = parent
            while page is not None and not isinstance(page, Adw.PreferencesPage):
                page = page.get_parent()
            if page is prefs:
                return
            if page is not None:
                page.remove(self.output_group)
        prefs.add(self.output_group)
        self._on_target_changed(kind)

    def _on_target_changed(self, kind):
        row, keys = self.target_rows[kind]
        key = keys[row.get_selected()]
        desc = formats.target_info(kind, key)[2]
        row.remove_css_class("missing")
        if self.tools:
            ok, hint = self.tools.target_ok(kind, key)
            if ok and kind == DOC and key == "pdf":
                desc = f"{desc} · mit {self.tools.pdf_engine(self.settings.get('doc_pdf_engine'))}"
            if not ok:
                desc = f"Nicht verfügbar: {hint}"
                row.add_css_class("missing")
        row.set_subtitle(desc)
        if kind == IMAGE:
            self.merge_row.set_sensitive(key == "pdf")
        elif kind == VIDEO:
            audio_only = key.startswith(formats.VIDEO_AUDIO_PREFIX)
            quality, size, noaudio = self.video_rows
            quality.set_sensitive(not audio_only and key != "gif")
            size.set_sensitive(not audio_only)
            noaudio.set_sensitive(not audio_only and key != "gif")
            self.gif_row.set_sensitive(key == "gif")
            self.video_note.set_visible(audio_only)
        elif kind == DOC:
            for cat in (SHEET, SLIDES, PDF):
                crow, ckeys, prefix = self.doc_target_rows[cat]
                ckey = ckeys[crow.get_selected()]
                cdesc = formats.target_info(DOC, prefix + ckey)[2]
                crow.remove_css_class("missing")
                if self.tools:
                    cok, chint = self.tools.target_ok(DOC, prefix + ckey)
                    if not cok:
                        cdesc = f"Nicht verfügbar: {chint}"
                        crow.add_css_class("missing")
                crow.set_subtitle(cdesc)
            sheet_key = self.doc_target_rows[SHEET][1][self.doc_target_rows[SHEET][0].get_selected()]
            self.sheet_all_row.set_sensitive(sheet_key == "csv")
            self.pdf_group.set_sensitive(key == "pdf")
            self.ref_group.set_sensitive(key in ("docx", "odt", "pptx"))
            want = self.settings.get("doc_pdf_engine")
            if self.tools and want != "auto" and want not in self.tools.pdf_engines:
                self.engine_row.set_subtitle(f"{want} ist nicht installiert – nehme "
                                             f"{self.tools.pdf_engine() or 'keins'}")
                self.engine_row.add_css_class("missing")
            else:
                self.engine_row.set_subtitle("")
                self.engine_row.remove_css_class("missing")
        elif kind == AUDIO:
            self.bitrate_row.set_sensitive(key not in formats.LOSSLESS_AUDIO and key != "ra")
            self.rate_row.set_sensitive(key != "ra")
            self.channel_row.set_sensitive(key != "ra")
        self._refresh_counts()

    # ------------------------------------------------------------------
    # Aktionen
    # ------------------------------------------------------------------

    def _setup_actions(self):
        def add(name, cb, accels=()):
            a = Gio.SimpleAction.new(name, None)
            a.connect("activate", lambda *_: cb())
            self.add_action(a)
            if accels:
                self.app.set_accels_for_action(f"win.{name}", list(accels))
            return a
        add("add", self._choose_files, ["<Control>o"])
        self.convert_action = add("convert", self._start, ["<Control>Return"])
        self.clear_action = add("clear", self._clear, ["<Control><Shift>BackSpace"])
        add("tools", self._show_tools)
        add("about", self._show_about)
        add("shortcuts", self._show_shortcuts, ["<Control>question"])
        add("toggle-sidebar", lambda: self.split.set_show_sidebar(not self.split.get_show_sidebar()), ["F9"])
        for i, kind in enumerate(KINDS, 1):
            add(f"page-{kind}", lambda k=kind: self.stack.set_visible_child_name(k), [f"<Alt>{i}"])
        self.convert_action.set_enabled(False)

    def _setup_drop(self):
        target = Gtk.DropTarget.new(Gdk.FileList, Gdk.DragAction.COPY)
        target.connect("drop", self._on_drop)
        self.add_controller(target)

    def _on_drop(self, _target, value, _x, _y):
        files = value.get_files() if hasattr(value, "get_files") else []
        self.add_paths([f.get_path() for f in files if f.get_path()])
        return True

    def _choose_files(self):
        dlg = Gtk.FileDialog(title="Dateien zum Umwandeln", modal=True)
        filters = Gio.ListStore.new(Gtk.FileFilter)
        all_f = Gtk.FileFilter(name="Alle unterstützten Dateien")
        for kind in KINDS:
            for e in formats.INPUT_EXT[kind]:
                all_f.add_suffix(e)
        filters.append(all_f)
        for kind in KINDS:
            f = Gtk.FileFilter(name=formats.TITLES[kind])
            for e in sorted(formats.INPUT_EXT[kind]):
                f.add_suffix(e)
            filters.append(f)
        dlg.set_filters(filters)
        dlg.set_default_filter(all_f)

        def done(d, res):
            try:
                files = d.open_multiple_finish(res)
            except GLib.Error:
                return
            self.add_paths([files.get_item(i).get_path() for i in range(files.get_n_items())])
        dlg.open_multiple(self, None, done)

    def _choose_folder(self):
        dlg = Gtk.FileDialog(title="Zielordner wählen", modal=True)
        start = Path(self.settings.get("out_dir"))
        if start.is_dir():
            dlg.set_initial_folder(Gio.File.new_for_path(str(start)))

        def done(d, res):
            try:
                folder = d.select_folder_finish(res)
            except GLib.Error:
                return
            if folder and folder.get_path():
                self.settings.set("out_dir", folder.get_path())
                self._update_output_rows()
        dlg.select_folder(self, None, done)

    # ------------------------------------------------------------------
    # Dateiliste
    # ------------------------------------------------------------------

    def add_paths(self, paths):
        current = self.stack.get_visible_child_name() or IMAGE
        expanded = []
        for p in paths:
            p = Path(p)
            if p.is_dir():
                for root, _dirs, names in os.walk(p):
                    expanded += [Path(root) / n for n in sorted(names)]
                    if len(expanded) > 5000:
                        break
            elif p.is_file():
                expanded.append(p)
        added = {k: 0 for k in KINDS}
        skipped = 0
        for p in expanded:
            kinds = formats.kinds_for(p)
            if not kinds:
                skipped += 1
                continue
            if self.tools and DOC in kinds and not self.tools.doc_can_read(formats.ext_of(p)):
                kinds.remove(DOC)
                if not kinds:
                    skipped += 1
                    continue
            # PDFs passen in Bilder und Dokumente: im passenden Reiter bleiben, sonst Dokumente
            fallback = DOC if formats.ext_of(p) == "pdf" and DOC in kinds else kinds[0]
            kind = current if current in kinds else fallback
            if any(j.path == p for j in self.jobs[kind]):
                continue
            job = Job(p, kind)
            job.row = FileRow(job, self)
            self.jobs[kind].append(job)
            self.lists[kind].append(job.row)
            added[kind] += 1
        total = sum(added.values())
        if total and not added[current]:
            # Alles landete in einem anderen Reiter – dorthin wechseln
            self.stack.set_visible_child_name(max(added, key=added.get))
        if skipped:
            self.toast(f"{skipped} Datei(en) übersprungen – Format wird nicht unterstützt")
        self._refresh_counts()

    def remove_job(self, job):
        if job.state == Job.RUNNING:
            return
        self.jobs[job.kind].remove(job)
        self.lists[job.kind].remove(job.row)
        self._refresh_counts()

    def _clear(self):
        if self.running:
            return
        kind = self.stack.get_visible_child_name() or IMAGE
        for job in list(self.jobs[kind]):
            self.lists[kind].remove(job.row)
        self.jobs[kind].clear()
        self._refresh_counts()

    def _refresh_counts(self):
        total = 0
        for kind in KINDS:
            n = len(self.jobs[kind])
            total += n
            self.pages[kind].set_badge_number(n)
            self.empty_stacks[kind].set_visible_child_name("list" if n else "empty")
        if self.running:
            return
        if hasattr(self, "convert_action"):
            self.convert_action.set_enabled(total > 0 and self.converter is not None)
            self.clear_action.set_enabled(total > 0)
        parts = []
        for kind in KINDS:
            n = len(self.jobs[kind])
            if n and kind == DOC and hasattr(self, "doc_target_rows"):
                for cat in (TEXT, SHEET, SLIDES, PDF):
                    c = sum(1 for j in self.jobs[DOC] if formats.doc_category(j.path) == cat)
                    if c:
                        row, keys, prefix = self.doc_target_rows[cat]
                        word = formats.CATEGORY_TITLES[cat] if c > 1 else formats.CATEGORY_SINGULAR[cat]
                        parts.append(f"{c} {word} → "
                                     f"{formats.target_info(DOC, prefix + keys[row.get_selected()])[0]}")
            elif n:
                row, keys = self.target_rows[kind]
                parts.append(f"{n} {formats.TITLES[kind]} → {formats.target_info(kind, keys[row.get_selected()])[0]}")
        if hasattr(self, "summary"):
            if self.converter is None:
                self.summary.set_label("Suche Werkzeuge …")
            else:
                self.summary.set_label(" · ".join(parts) if parts else "Dateien hinzufügen oder ins Fenster ziehen")

    # ------------------------------------------------------------------
    # Umwandeln
    # ------------------------------------------------------------------

    def _detect_tools(self):
        tools = Tools()
        GLib.idle_add(self._tools_ready, tools)

    def _tools_ready(self, tools):
        self.tools = tools
        threading.Thread(target=tools.write_cache, daemon=True).start()
        self.converter = Converter(tools)
        for kind in KINDS:
            self._on_target_changed(kind)
        if not tools.ffmpeg or not tools.im:
            missing = " und ".join(n for n, ok in (("ffmpeg", tools.ffmpeg), ("ImageMagick", tools.im)) if not ok)
            toast = Adw.Toast(title=f"{missing} nicht gefunden", timeout=0, button_label="Details")
            toast.connect("button-clicked", lambda *_: self._show_tools())
            self.toasts.add_toast(toast)
        self._refresh_counts()
        return False

    def _out_dir_for(self, job):
        return out_dir_for(self.settings.data, job)

    def _start(self):
        if self.running or self.converter is None:
            return
        todo = [j for k in KINDS for j in self.jobs[k] if j.state != Job.DONE]
        if not todo:  # alles fertig → mit den aktuellen Einstellungen noch einmal
            todo = [j for k in KINDS for j in self.jobs[k]]
        if not todo:
            return
        opts = dict(self.settings.data)
        imgs = [j for j in todo if j.kind == IMAGE]
        merge = opts["image_target"] == "pdf" and opts.get("pdf_merge") and len(imgs) > 1
        for j in todo:
            j.group = 1 if (merge and j.kind == IMAGE) else None
            j.state, j.progress = Job.WAITING, None
            j.row.update()
        self.running = True
        self.convert_action.set_enabled(False)
        self.clear_action.set_enabled(False)
        self.convert_btn.set_visible(False)
        self.cancel_btn.set_visible(True)
        self.summary.set_label(f"Wandle {len(todo)} Datei(en) um …")
        self._pulse_id = GLib.timeout_add(120, self._pulse)
        self.converter.run_batch(todo, lambda kind: opts, self._out_dir_for, opts.get("parallel", 2),
                                 lambda job: GLib.idle_add(self._job_update, job),
                                 lambda: GLib.idle_add(self._finished, todo))

    def _pulse(self):
        for k in KINDS:
            for j in self.jobs[k]:
                if j.state == Job.RUNNING and j.progress is None:
                    j.row.progress.pulse()
        return True

    def _job_update(self, job):
        if job.row is not None:
            job.row.update()
        return False

    def _cancel(self):
        if self.converter:
            self.converter.cancel()
            self.cancel_btn.set_sensitive(False)
            self.summary.set_label("Breche ab …")

    def _finished(self, todo):
        if self._pulse_id:
            GLib.source_remove(self._pulse_id)
            self._pulse_id = 0
        self.running = False
        self.convert_btn.set_visible(True)
        self.cancel_btn.set_visible(False)
        self.cancel_btn.set_sensitive(True)
        for j in todo:
            j.row.update()
        done = sum(1 for j in todo if j.state == Job.DONE)
        failed = sum(1 for j in todo if j.state == Job.FAILED)
        self._refresh_counts()
        if failed:
            self.toast(f"{done} fertig, {failed} mit Fehler – Details in der Liste")
        elif done:
            outs = {p for j in todo for p in j.outputs}
            toast = Adw.Toast(title=f"{done} Datei(en) umgewandelt", button_label="Ordner öffnen")
            first = next((j for j in todo if j.state == Job.DONE), None)
            toast.connect("button-clicked", lambda *_: self.show_in_folder(first))
            self.toasts.add_toast(toast)
            self._notify(f"{len(outs)} Datei(en) fertig")
        return False

    def _notify(self, text):
        if self.is_active():
            return
        n = Gio.Notification.new(APP_NAME)
        n.set_body(text)
        self.app.send_notification("fertig", n)

    def show_in_folder(self, job):
        if not job or not job.outputs:
            return
        launcher = Gtk.FileLauncher.new(Gio.File.new_for_path(str(job.outputs[0])))
        launcher.open_containing_folder(self, None, None)

    def open_result(self, job):
        if job.state != Job.DONE or not job.outputs:
            return
        Gtk.FileLauncher.new(Gio.File.new_for_path(str(job.outputs[0]))).launch(self, None, None)

    def toast(self, text):
        self.toasts.add_toast(Adw.Toast(title=text))

    # ------------------------------------------------------------------
    # Dialoge
    # ------------------------------------------------------------------

    def _show_tools(self):
        if self.tools is None:
            self.toast("Werkzeuge werden noch gesucht …")
            return
        t = self.tools
        dlg = Adw.Dialog(title="Werkzeuge und Formate", content_width=520, content_height=680)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        page = Adw.PreferencesPage()
        tv.set_content(page)
        dlg.set_child(tv)

        def status_row(title, ok, subtitle):
            row = Adw.ActionRow(title=title, subtitle=subtitle or "", use_markup=False)
            icon = Gtk.Image.new_from_icon_name("object-select-symbolic" if ok else "window-close-symbolic")
            icon.add_css_class("tool-ok" if ok else "tool-missing")
            row.add_suffix(icon)
            return row

        g = Adw.PreferencesGroup(title="Programme")
        progs = [
            ("ffmpeg", t.ffmpeg, t.ffmpeg_version or "Video und Audio"),
            ("ImageMagick", t.im, t.im_version or "Bilder"),
            ("pdftoppm (poppler)", t.pdftoppm, "PDF-Seiten in Bilder"),
            ("libheif (heif-enc, heif-dec)", t.heif_enc or t.heif_dec, "HEIC/AVIF, falls ImageMagick es nicht kann"),
            ("libjxl (cjxl, djxl)", t.cjxl or t.djxl, "JPEG XL, falls ImageMagick es nicht kann"),
            ("darktable-cli / rawtherapee-cli", t.darktable or t.rawtherapee,
             "Kamera-RAW, falls ImageMagick es nicht lesen kann"),
            ("Pandoc", t.pandoc, ("Version " + ".".join(map(str, t.pandoc_version))) if t.pandoc_version
             else "Dokumente"),
            ("PDF-Programm für Dokumente", t.pdf_engines,
             ", ".join(t.pdf_engines) if t.pdf_engines else "typst, WeasyPrint oder LaTeX"),
            ("LibreOffice", t.lo, t.lo_version or "Office-Layouts, Tabellen, Präsentationen"),
            ("ocrmypdf + Tesseract", t.ocrmypdf, ("Texterkennung für Scans · Sprachen: " +
                                                  ", ".join(sorted(t.tess_langs & {"deu", "eng"})))
             if t.ocrmypdf else "Texterkennung für Scans"),
        ]
        for name, ok, sub in progs:
            g.add(status_row(name, bool(ok), sub))
        page.add(g)

        sections = [(k, formats.TITLES[k], "") for k in (IMAGE, VIDEO, AUDIO)] + [
            (DOC, "Texte", ""), (DOC, "Tabellen", formats.SHEET_PREFIX),
            (DOC, "Präsentationen", formats.SLIDE_PREFIX), (DOC, "PDF-Dateien", formats.PDF_PREFIX)]
        for kind, title, prefix in sections:
            gk = Adw.PreferencesGroup(title=f"Zielformate {title}")
            for key in formats.target_keys(kind):
                if key.startswith(formats.VIDEO_AUDIO_PREFIX):
                    continue
                if kind == DOC and (":" in key) != bool(prefix) or (prefix and not key.startswith(prefix)):
                    continue
                ok, how = t.target_ok(kind, key)
                gk.add(status_row(formats.target_info(kind, key)[0], ok, how))
            page.add(gk)

        gr = Adw.PreferencesGroup(title="Lesen", description="Eingabeformate, die nicht direkt über ffmpeg laufen")
        for name, fmt, alt in (("HEIC", "HEIC", t.heif_dec), ("AVIF", "AVIF", t.heif_dec),
                               ("JPEG XL", "JXL", t.djxl), ("ORF (Olympus RAW)", "ORF", t.darktable or t.rawtherapee),
                               ("SVG", "SVG", None)):
            ok = t.im_can_read(fmt) or bool(alt)
            how = "ImageMagick" if t.im_can_read(fmt) else (Path(alt).name if alt else "fehlt")
            gr.add(status_row(name, ok, how))
        page.add(gr)

        if t.pandoc or t.lo:
            gd = Adw.PreferencesGroup(title="Dokumente lesen")
            for cat in (TEXT, SHEET, SLIDES, PDF):
                exts = [e for e in t.doc_input_exts() if formats.doc_category(e) == cat]
                gd.add(status_row(formats.CATEGORY_TITLES[cat], bool(exts),
                                  ", ".join("." + e for e in exts) if exts else "LibreOffice fehlt"))
            page.add(gd)

        gi_ = Adw.PreferencesGroup(title="Nachinstallieren")
        hint = Gtk.Label(selectable=True, wrap=True, xalign=0, label=(
            "Fedora:\n"
            "sudo dnf install ffmpeg-free ImageMagick ImageMagick-heic \\\n"
            "    poppler-utils libheif-tools libjxl-utils pandoc typst \\\n"
            "    libreoffice-writer libreoffice-calc libreoffice-impress \\\n"
            "    libreoffice-pdfimport ocrmypdf tesseract-langpack-deu\n\n"
            "Mit RPM Fusion (H.264 über x264, HEIC schreiben):\n"
            "sudo dnf swap ffmpeg-free ffmpeg --allowerasing\n"
            "sudo dnf install libheif-freeworld"))
        hint.add_css_class("install-hint")
        gi_.add(hint)
        page.add(gi_)
        dlg.present(self)

    def _show_about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", REPO_URL)
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self)

    def _show_shortcuts(self):
        dlg = Adw.Dialog(title="Tastenkürzel", content_width=420)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup()
        for keys, what in (("Strg+O", "Dateien hinzufügen"), ("Strg+Eingabe", "Umwandeln"),
                           ("Alt+1 / 2 / 3 / 4", "Reiter Bilder, Video, Audio, Dokumente"), ("F9", "Einstellungen ein/aus"),
                           ("Strg+Umschalt+Rücktaste", "Liste leeren"), ("Strg+Q", "Beenden")):
            row = Adw.ActionRow(title=what)
            lbl = Gtk.Label(label=keys)
            lbl.add_css_class("dim-label")
            row.add_suffix(lbl)
            g.add(row)
        page.add(g)
        tv.set_content(page)
        dlg.set_child(tv)
        dlg.present(self)


def _short_path(p):
    p = str(p)
    home = str(Path.home())
    return "~" + p[len(home):] if p.startswith(home) else p
