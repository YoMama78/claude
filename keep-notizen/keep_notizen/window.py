"""Hauptfenster: Notizliste links, Editor rechts."""

from gi.repository import Adw, Gio, GLib, Gtk, Pango

import gkeepapi

from . import theme
from .colors import COLORS, css_class
from .config import APP_ID, APP_NAME, VERSION
from .editor import NoteEditor
from .login import LoginDialog

ListNode = gkeepapi.node.List

FILTER_NOTES, FILTER_ARCHIVE, FILTER_TRASH = range(3)


def _sort_key(note):
    try:
        s = int(note.sort)
    except (TypeError, ValueError):
        s = 0
    return (not note.pinned, -s)


def _updated_key(note):
    try:
        return -note.timestamps.updated.timestamp()
    except Exception:
        return 0


def is_empty(note):
    if note.title:
        return False
    if isinstance(note, ListNode):
        return not any(i.text for i in note.items)
    return not note.text


class NoteRow(Gtk.ListBoxRow):
    def __init__(self, note):
        super().__init__()
        self.note = note
        self.note_id = note.id

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        card.add_css_class("note-card")
        card.add_css_class(css_class(note.color))
        self.set_child(card)

        top = Gtk.Box(spacing=6)
        title = Gtk.Label(
            label=note.title or ("Checkliste" if isinstance(note, ListNode) else "Notiz"),
            xalign=0,
            hexpand=True,
            ellipsize=Pango.EllipsizeMode.END,
        )
        title.add_css_class("card-title")
        if not note.title:
            title.add_css_class("dim-label")
        top.append(title)
        if note.pinned:
            top.append(Gtk.Image(icon_name="keep-pin-symbolic", tooltip_text="Angeheftet"))
        if isinstance(note, ListNode):
            top.append(Gtk.Image(icon_name="keep-checklist-symbolic", tooltip_text="Checkliste"))
        card.append(top)

        preview = self._preview(note)
        if preview:
            lbl = Gtk.Label(
                label=preview,
                xalign=0,
                wrap=True,
                wrap_mode=Pango.WrapMode.WORD_CHAR,
                lines=4,
                ellipsize=Pango.EllipsizeMode.END,
            )
            lbl.add_css_class("card-preview")
            card.append(lbl)

        labels = sorted((l.name for l in note.labels.all()), key=str.lower)
        if labels:
            lab = Gtk.Label(
                label="  ".join("#" + n for n in labels),
                xalign=0,
                ellipsize=Pango.EllipsizeMode.END,
            )
            lab.add_css_class("caption")
            lab.add_css_class("dim-label")
            card.append(lab)

    @staticmethod
    def _preview(note):
        if isinstance(note, ListNode):
            lines = []
            unchecked = note.unchecked
            for it in unchecked[:5]:
                lines.append(("    " if it.indented else "") + "☐ " + it.text)
            done = len(note.checked)
            if len(unchecked) > 5:
                lines.append(f"… und {len(unchecked) - 5} weitere")
            if done:
                lines.append(f"✓ {done} erledigt")
            return "\n".join(lines)
        return (note.text or "").strip()

    def matches(self, query):
        if not query:
            return True
        n = self.note
        hay = (n.title or "") + "\n" + (n.text or "")
        return query in hay.lower()


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app, backend):
        super().__init__(
            application=app, title=APP_NAME, default_width=1100, default_height=760,
            width_request=360, height_request=420,
        )
        self.backend = backend
        self.filter = FILTER_NOTES
        self.label_filter = None
        self._label_names = []
        self._refresh_pending = 0
        self._selecting = False
        self._closing = False
        self._created_ids = set()

        self._build_ui()
        self._setup_actions()

        backend.connect("sync-started", lambda *_: self._set_syncing(True))
        backend.connect("synced", self._on_synced)
        backend.connect("sync-failed", self._on_sync_failed)
        backend.connect("login-done", self._on_login_done)
        backend.connect("changed", lambda *_: self.queue_refresh())
        self.connect("close-request", self._on_close_request)

        if backend.has_saved_login():
            self.stack.set_visible_child_name("notes")
            self.refresh_list()
            backend.login_saved()
        else:
            self.stack.set_visible_child_name("welcome")

    # ============================================================ Aufbau
    def _build_ui(self):
        self.toasts = Adw.ToastOverlay()
        self.set_content(self.toasts)
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        self.toasts.set_child(self.stack)

        # ---- Willkommen
        welcome_tv = Adw.ToolbarView()
        welcome_tv.add_top_bar(Adw.HeaderBar())
        btn = Gtk.Button(label="Mit Google anmelden", halign=Gtk.Align.CENTER)
        btn.add_css_class("pill")
        btn.add_css_class("suggested-action")
        btn.connect("clicked", lambda *_: self.show_login())
        welcome = Adw.StatusPage(
            icon_name=APP_ID,
            title=APP_NAME,
            description="Deine Google-Keep-Notizen und Checklisten unter GNOME.",
            child=btn,
        )
        welcome_tv.set_content(welcome)
        self.stack.add_named(welcome_tv, "welcome")

        # ---- Hauptansicht
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.banner = Adw.Banner()
        self.banner.connect("button-clicked", self._on_banner_button)
        outer.append(self.banner)

        self.split = Adw.NavigationSplitView(vexpand=True, min_sidebar_width=300, max_sidebar_width=400)
        self.split.set_sidebar_width_fraction(0.34)
        outer.append(self.split)
        self.stack.add_named(outer, "notes")

        bp = Adw.Breakpoint.new(Adw.BreakpointCondition.parse("max-width: 640sp"))
        bp.add_setter(self.split, "collapsed", True)
        self.add_breakpoint(bp)

        self.split.set_sidebar(self._build_sidebar())
        self.split.set_content(self._build_content())
        bp.add_setter(self.content_title, "visible", False)

    def _build_sidebar(self):
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.win_title = Adw.WindowTitle(title=APP_NAME)
        header.set_title_widget(self.win_title)

        new_menu = Gio.Menu()
        new_menu.append("Neue Notiz", "win.new-note")
        new_menu.append("Neue Checkliste", "win.new-list")
        new_btn = Gtk.MenuButton(icon_name="list-add-symbolic", menu_model=new_menu)
        new_btn.set_tooltip_text("Neu")
        header.pack_start(new_btn)

        main_menu = Gio.Menu()
        sec = Gio.Menu()
        sec.append("Jetzt synchronisieren", "win.sync")
        main_menu.append_section(None, sec)
        design = Gio.Menu()
        for key, title in theme.THEMES.items():
            design.append(title, f"app.theme::{key}")
        look = Gio.Menu()
        look.append_submenu("Design", design)
        main_menu.append_section(None, look)
        sec2 = Gio.Menu()
        sec2.append("Tastenkürzel", "win.shortcuts")
        sec2.append(f"Über {APP_NAME}", "win.about")
        sec2.append("Abmelden", "win.logout")
        main_menu.append_section(None, sec2)
        header.pack_end(Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=main_menu, primary=True))

        self.sync_stack = Gtk.Stack()
        sync_btn = Gtk.Button(icon_name="view-refresh-symbolic", action_name="win.sync")
        sync_btn.set_tooltip_text("Synchronisieren (Strg+R)")
        self.sync_stack.add_named(sync_btn, "idle")
        self.sync_stack.add_named(Gtk.Spinner(spinning=True), "busy")
        header.pack_end(self.sync_stack)
        tv.add_top_bar(header)

        # Suche und Filter
        tools = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        tools.set_margin_start(8)
        tools.set_margin_end(8)
        tools.set_margin_bottom(6)
        self.search = Gtk.SearchEntry(placeholder_text="Notizen durchsuchen")
        self.search.connect("search-changed", lambda *_: self.listbox.invalidate_filter())
        tools.append(self.search)

        row = Gtk.Box(spacing=6)
        seg = Gtk.Box(hexpand=True, homogeneous=True)
        seg.add_css_class("linked")
        self.filter_buttons = []
        group = None
        for idx, (label, tip) in enumerate(
            [("Notizen", "Aktive Notizen"), ("Archiv", "Archivierte Notizen"), ("Papierkorb", "Gelöschte Notizen")]
        ):
            b = Gtk.ToggleButton(label=label, tooltip_text=tip)
            if group:
                b.set_group(group)
            else:
                group = b
            b.connect("toggled", self._on_filter_toggled, idx)
            seg.append(b)
            self.filter_buttons.append(b)
        self.filter_buttons[0].set_active(True)
        row.append(seg)
        tools.append(row)

        self.label_drop = Gtk.DropDown.new_from_strings(["Alle Labels"])
        self.label_drop.connect("notify::selected", self._on_label_selected)
        tools.append(self.label_drop)
        tv.add_top_bar(tools)

        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.SINGLE)
        self.listbox.add_css_class("note-list")
        self.listbox.add_css_class("navigation-sidebar")
        self.listbox.set_filter_func(self._filter_func)
        self.listbox.connect("row-selected", self._on_row_selected)
        self.empty_status = Adw.StatusPage(icon_name="keep-note-symbolic", title="Keine Notizen")
        self.empty_status.add_css_class("compact")
        self.listbox.set_placeholder(self.empty_status)
        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroller.set_child(self.listbox)
        tv.set_content(scroller)

        self.trash_bar = Gtk.ActionBar(revealed=False)
        empty_btn = Gtk.Button(label="Papierkorb leeren", hexpand=True)
        empty_btn.add_css_class("destructive-action")
        empty_btn.connect("clicked", lambda *_: self._empty_trash())
        self.trash_bar.set_center_widget(empty_btn)
        tv.add_bottom_bar(self.trash_bar)

        return Adw.NavigationPage(title=APP_NAME, child=tv)

    def _build_content(self):
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.content_title = Adw.WindowTitle(title="")
        header.set_title_widget(self.content_title)

        # Aktionen für aktive Notizen
        self.note_actions = Gtk.Box(spacing=4)
        self.pin_btn = Gtk.ToggleButton(icon_name="keep-pin-symbolic", tooltip_text="Anheften")
        self.pin_btn.connect("toggled", self._on_pin_toggled)
        self.note_actions.append(self.pin_btn)

        self.color_btn = Gtk.MenuButton(tooltip_text="Farbe")
        self.color_dot = Gtk.Box(valign=Gtk.Align.CENTER, halign=Gtk.Align.CENTER)
        self.color_dot.add_css_class("color-dot")
        self.color_btn.set_child(self.color_dot)
        self.color_btn.set_popover(self._build_color_popover())
        self.note_actions.append(self.color_btn)

        self.label_btn = Gtk.MenuButton(icon_name="keep-label-symbolic", tooltip_text="Labels")
        self.label_pop = Gtk.Popover()
        self.label_pop.connect("show", lambda *_: self._fill_label_popover())
        self.label_btn.set_popover(self.label_pop)
        self.note_actions.append(self.label_btn)

        self.archive_btn = Gtk.Button(icon_name="keep-archive-symbolic", tooltip_text="Archivieren")
        self.archive_btn.connect("clicked", lambda *_: self._toggle_archive())
        self.note_actions.append(self.archive_btn)

        trash_btn = Gtk.Button(icon_name="user-trash-symbolic", tooltip_text="In den Papierkorb")
        trash_btn.connect("clicked", lambda *_: self._trash_note())
        self.note_actions.append(trash_btn)
        header.pack_end(self.note_actions)

        # Aktionen im Papierkorb
        self.trash_actions = Gtk.Box(spacing=4)
        restore = Gtk.Button(icon_name="edit-undo-symbolic", tooltip_text="Wiederherstellen")
        restore.connect("clicked", lambda *_: self._restore_note())
        self.trash_actions.append(restore)
        delete = Gtk.Button(icon_name="edit-delete-symbolic", tooltip_text="Endgültig löschen")
        delete.add_css_class("destructive-action")
        delete.connect("clicked", lambda *_: self._delete_forever())
        self.trash_actions.append(delete)
        header.pack_end(self.trash_actions)
        tv.add_top_bar(header)

        self.content_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)
        empty = Adw.StatusPage(
            icon_name="keep-note-symbolic",
            title="Keine Notiz ausgewählt",
            description="Wähle links eine Notiz aus oder lege mit Strg+N eine neue an.",
        )
        self.content_stack.add_named(empty, "empty")
        self.editor = NoteEditor(self.backend)
        self.content_stack.add_named(self.editor, "editor")
        tv.set_content(self.content_stack)
        self._update_note_actions()
        return Adw.NavigationPage(title="Notiz", child=tv)

    def _build_color_popover(self):
        pop = Gtk.Popover()
        grid = Gtk.FlowBox(
            max_children_per_line=6,
            min_children_per_line=6,
            selection_mode=Gtk.SelectionMode.NONE,
            column_spacing=6,
            row_spacing=6,
        )
        grid.add_css_class("swatch-grid")
        grid.set_margin_top(6)
        grid.set_margin_bottom(6)
        grid.set_margin_start(6)
        grid.set_margin_end(6)
        self.swatches = {}
        for color, (name, *_rest) in COLORS.items():
            b = Gtk.Button(tooltip_text=name)
            b.add_css_class("swatch")
            b.add_css_class(css_class(color))
            b.connect("clicked", self._on_color_clicked, color, pop)
            grid.append(b)
            self.swatches[color] = b
        pop.set_child(grid)
        return pop

    # ============================================================ Aktionen
    def _setup_actions(self):
        def add(name, cb):
            act = Gio.SimpleAction.new(name, None)
            act.connect("activate", lambda *_: cb())
            self.add_action(act)

        add("new-note", lambda: self.new_note(False))
        add("new-list", lambda: self.new_note(True))
        add("sync", self._manual_sync)
        add("logout", self._logout)
        add("about", self._about)
        add("search", self._focus_search)
        add("shortcuts", self._shortcuts)

        app = self.get_application()
        app.set_accels_for_action("win.new-note", ["<Control>n"])
        app.set_accels_for_action("win.new-list", ["<Control><Shift>n", "<Control>l"])
        app.set_accels_for_action("win.sync", ["<Control>r", "F5"])
        app.set_accels_for_action("win.search", ["<Control>f"])
        app.set_accels_for_action("window.close", ["<Control>w"])

    def show_login(self):
        LoginDialog(self, self.backend).present()

    def new_note(self, is_list):
        if not self.backend.logged_in and not self.backend.notes():
            self.show_login()
            return
        if self.filter != FILTER_NOTES:
            self.filter_buttons[0].set_active(True)
        self.search.set_text("")
        result = {}

        def fn():
            node = self.backend.create_note(is_list)
            if self.label_filter is not None:
                node.labels.add(self.label_filter)
            result["id"] = node.id
            self._created_ids.add(node.id)

        def then():
            self.refresh_list(select_id=result.get("id"))
            self.split.set_show_content(True)
            if is_list:
                self.editor.append_item()
            else:
                GLib.idle_add(lambda: (self.editor.focus_title(), False)[1])

        self.backend.mutate(fn, then)

    def _manual_sync(self):
        if not self.backend.logged_in:
            if self.backend.has_saved_login():
                self.backend.login_saved()
            else:
                self.show_login()
            return
        self.editor.flush_now()
        self.backend.sync()

    def _focus_search(self):
        self.split.set_show_content(False)
        self.search.grab_focus()

    def _logout(self):
        dlg = Adw.AlertDialog(
            heading="Abmelden?",
            body=(
                "Der gespeicherte Zugang und die lokale Kopie deiner Notizen werden "
                "von diesem Rechner entfernt. In Google Keep bleibt alles erhalten."
            ),
        )
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("logout", "Abmelden")
        dlg.set_response_appearance("logout", Adw.ResponseAppearance.DESTRUCTIVE)

        def on_resp(_d, resp):
            if resp == "logout":
                self.editor.set_note(None, force=True)
                self.backend.logout()
                self.win_title.set_subtitle("")
                self.banner.set_revealed(False)
                self.refresh_list()
                self.stack.set_visible_child_name("welcome")

        dlg.connect("response", on_resp)
        dlg.present(self)

    def _about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", "https://github.com/YoMama78/claude/tree/main/keep-notizen")
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self)

    def _shortcuts(self):
        dlg = Adw.AlertDialog(heading="Tastenkürzel")
        dlg.set_body(
            "Strg+N  Neue Notiz\n"
            "Strg+L / Strg+Umschalt+N  Neue Checkliste\n"
            "Strg+F  Suchen\n"
            "Strg+R / F5  Synchronisieren\n"
            "Strg+W  Fenster schließen\n\n"
            "In Checklisten:\n"
            "Enter  Neuer Eintrag darunter\n"
            "Rücktaste (leerer Eintrag)  Eintrag löschen\n"
            "Tab / Umschalt+Tab  Einrücken / Ausrücken\n"
            "Pfeil hoch/runter  Zwischen Einträgen wechseln"
        )
        dlg.add_response("ok", "OK")
        dlg.present(self)

    # =========================================================== Notizliste
    def queue_refresh(self):
        if not self._refresh_pending:
            self._refresh_pending = GLib.idle_add(self._do_refresh)

    def _do_refresh(self):
        self._refresh_pending = 0
        self.refresh_list()
        return False

    def refresh_list(self, select_id=None):
        current = self.editor.note
        if select_id is None and current is not None:
            select_id = current.id
        self._refresh_labels()

        notes = self.backend.notes()
        if self.filter == FILTER_NOTES:
            notes = [n for n in notes if not n.trashed and not n.archived]
            notes.sort(key=_sort_key)
        elif self.filter == FILTER_ARCHIVE:
            notes = [n for n in notes if not n.trashed and n.archived]
            notes.sort(key=_updated_key)
        else:
            notes = [n for n in notes if n.trashed]
            notes.sort(key=_updated_key)
        if self.label_filter is not None:
            notes = [n for n in notes if n.labels.get(self.label_filter.id)]

        self._selecting = True
        self.listbox.remove_all()
        selected_row = None
        for note in notes:
            row = NoteRow(note)
            self.listbox.append(row)
            if note.id == select_id:
                selected_row = row
        if selected_row is not None:
            self.listbox.select_row(selected_row)
        self._selecting = False

        empty_titles = {
            FILTER_NOTES: ("Keine Notizen", "keep-note-symbolic"),
            FILTER_ARCHIVE: ("Archiv ist leer", "keep-archive-symbolic"),
            FILTER_TRASH: ("Papierkorb ist leer", "user-trash-symbolic"),
        }
        t, icon = empty_titles[self.filter]
        self.empty_status.set_title(t)
        self.empty_status.set_icon_name(icon)
        self.trash_bar.set_revealed(self.filter == FILTER_TRASH and bool(notes))

        if selected_row is not None:
            note = selected_row.note
            if note is not self.editor.note:
                self.editor.set_note(note)
            else:
                self.editor.refresh_from_model()
            self.content_stack.set_visible_child_name("editor")
        elif current is not None and select_id == current.id:
            # Notiz ist aus der aktuellen Ansicht verschwunden
            self.editor.set_note(None)
            self.content_stack.set_visible_child_name("empty")
        self._update_note_actions()

    def _refresh_labels(self):
        labels = self.backend.labels()
        names = [l.name for l in labels]
        self._labels = labels
        if names == self._label_names:
            return
        self._label_names = names
        cur = self.label_filter.id if self.label_filter else None
        self.label_drop.set_model(Gtk.StringList.new(["Alle Labels"] + names))
        idx = 0
        self.label_filter = None
        for i, l in enumerate(labels):
            if l.id == cur:
                idx = i + 1
                self.label_filter = l
        self.label_drop.set_selected(idx)
        self.label_drop.set_visible(bool(names))

    def _on_label_selected(self, drop, _pspec):
        idx = drop.get_selected()
        labels = getattr(self, "_labels", [])
        new = labels[idx - 1] if 0 < idx <= len(labels) else None
        if (new and new.id) != (self.label_filter and self.label_filter.id):
            self.label_filter = new
            self.queue_refresh()

    def _filter_func(self, row):
        return row.matches(self.search.get_text().strip().lower())

    def _on_filter_toggled(self, btn, idx):
        if btn.get_active() and self.filter != idx:
            self.filter = idx
            self.editor.set_note(None)
            self.content_stack.set_visible_child_name("empty")
            self.refresh_list()

    def _on_row_selected(self, _lb, row):
        if self._selecting:
            return
        prev = self.editor.note
        if row is None:
            return
        self.editor.set_note(row.note)
        self.content_stack.set_visible_child_name("editor")
        self.split.set_show_content(True)
        self._update_note_actions()
        self._drop_if_empty(prev)

    def _drop_if_empty(self, note):
        """Leere, gerade neu angelegte Notizen nicht in Keep zurücklassen."""
        if note is None or note.id not in self._created_ids or note is self.editor.note:
            return
        self._created_ids.discard(note.id)
        if is_empty(note):
            self.backend.mutate(note.delete, then=self.queue_refresh)

    # ======================================================= Notizaktionen
    def _update_note_actions(self):
        note = self.editor.note
        has = note is not None
        self.note_actions.set_visible(has and not note.trashed)
        self.trash_actions.set_visible(has and note.trashed)
        if not has:
            self.content_title.set_title("")
            return
        kind = "Checkliste" if isinstance(note, ListNode) else "Notiz"
        state = " · archiviert" if note.archived and not note.trashed else ""
        self.content_title.set_title(kind + state)
        self._selecting = True
        self.pin_btn.set_active(note.pinned)
        self._selecting = False
        self.pin_btn.set_tooltip_text("Lösen" if note.pinned else "Anheften")
        if note.archived:
            self.archive_btn.set_icon_name("keep-unarchive-symbolic")
            self.archive_btn.set_tooltip_text("Aus dem Archiv holen")
        else:
            self.archive_btn.set_icon_name("keep-archive-symbolic")
            self.archive_btn.set_tooltip_text("Archivieren")
        for c in list(self.color_dot.get_css_classes()):
            if c.startswith("keep-"):
                self.color_dot.remove_css_class(c)
        self.color_dot.add_css_class(css_class(note.color))
        for color, b in self.swatches.items():
            if color == note.color:
                b.add_css_class("selected")
            else:
                b.remove_css_class("selected")

    def _note_op(self, fn, toast=None, undo=None):
        note = self.editor.note
        if note is None:
            return
        self.editor.flush_now()

        def then():
            self.refresh_list()
            self.editor.refresh_from_model()
            self._update_note_actions()
            if toast:
                t = Adw.Toast(title=toast, timeout=5)
                if undo:
                    t.set_button_label("Rückgängig")
                    t.connect(
                        "button-clicked",
                        lambda *_: self.backend.mutate(lambda: undo(note), then=lambda: self.refresh_list(select_id=note.id)),
                    )
                self.toasts.add_toast(t)

        self.backend.mutate(lambda: fn(note), then=then)

    def _on_pin_toggled(self, btn):
        if self._selecting or self.editor.note is None:
            return
        value = btn.get_active()

        def fn(n):
            n.pinned = value

        self._note_op(fn)

    def _on_color_clicked(self, _btn, color, pop):
        pop.popdown()

        def fn(n):
            n.color = color

        self._note_op(fn)

    def _toggle_archive(self):
        note = self.editor.note
        if note is None:
            return
        archiving = not note.archived

        def fn(n):
            n.archived = archiving
            if archiving:
                n.pinned = False

        def undo(n):
            n.archived = not archiving

        self._note_op(fn, "Archiviert" if archiving else "Aus dem Archiv geholt", undo)

    def _trash_note(self):
        def fn(n):
            n.trash()

        def undo(n):
            n.untrash()

        self._created_ids.discard(getattr(self.editor.note, "id", None))
        self._note_op(fn, "In den Papierkorb verschoben", undo)

    def _restore_note(self):
        def fn(n):
            n.untrash()

        self._note_op(fn, "Wiederhergestellt")

    def _delete_forever(self):
        note = self.editor.note
        if note is None:
            return
        dlg = Adw.AlertDialog(
            heading="Endgültig löschen?",
            body="Die Notiz wird auch in Google Keep unwiderruflich gelöscht.",
        )
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("delete", "Löschen")
        dlg.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)

        def on_resp(_d, resp):
            if resp == "delete":
                self._note_op(lambda n: n.delete())

        dlg.connect("response", on_resp)
        dlg.present(self)

    def _empty_trash(self):
        trashed = [n for n in self.backend.notes() if n.trashed]
        if not trashed:
            return
        dlg = Adw.AlertDialog(
            heading="Papierkorb leeren?",
            body=f"{len(trashed)} Notiz(en) werden auch in Google Keep unwiderruflich gelöscht.",
        )
        dlg.add_response("cancel", "Abbrechen")
        dlg.add_response("delete", "Leeren")
        dlg.set_response_appearance("delete", Adw.ResponseAppearance.DESTRUCTIVE)

        def on_resp(_d, resp):
            if resp != "delete":
                return

            def fn():
                for n in trashed:
                    n.delete()

            self.editor.set_note(None)
            self.content_stack.set_visible_child_name("empty")
            self.backend.mutate(fn, then=self.refresh_list)

        dlg.connect("response", on_resp)
        dlg.present(self)

    # ---------------------------------------------------------- Labels
    def _fill_label_popover(self):
        note = self.editor.note
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_margin_top(8)
        box.set_margin_bottom(8)
        box.set_margin_start(8)
        box.set_margin_end(8)
        head = Gtk.Label(label="Labels", xalign=0)
        head.add_css_class("heading")
        box.append(head)

        scroller = Gtk.ScrolledWindow(
            propagate_natural_height=True, max_content_height=320, hscrollbar_policy=Gtk.PolicyType.NEVER
        )
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        for label in self.backend.labels():
            cb = Gtk.CheckButton(label=label.name, active=bool(note and note.labels.get(label.id)))
            cb.connect("toggled", self._on_label_toggled, label)
            inner.append(cb)
        scroller.set_child(inner)
        box.append(scroller)

        entry = Gtk.Entry(placeholder_text="Neues Label …")
        entry.connect("activate", self._on_new_label)
        box.append(entry)
        self.label_pop.set_child(box)

    def _on_label_toggled(self, cb, label):
        value = cb.get_active()

        def fn(n):
            if value:
                n.labels.add(label)
            else:
                n.labels.remove(label)

        self._note_op(fn)

    def _on_new_label(self, entry):
        name = entry.get_text().strip()
        if not name:
            return
        existing = {l.name.lower(): l for l in self.backend.labels()}

        def fn(n):
            label = existing.get(name.lower()) or self.backend.create_label(name)
            n.labels.add(label)

        self.label_pop.popdown()
        self._note_op(fn)

    # =============================================================== Sync
    def _set_syncing(self, busy):
        self.sync_stack.set_visible_child_name("busy" if busy else "idle")

    def _on_synced(self, *_):
        self._set_syncing(False)
        if self.backend.online and self.banner.get_revealed() and not self._auth_problem:
            self.banner.set_revealed(False)
        self.queue_refresh()

    _auth_problem = False

    def _on_sync_failed(self, _b, msg):
        self._set_syncing(False)
        self._show_banner(msg)

    def _show_banner(self, msg):
        self._auth_problem = "Anmeldung" in msg
        if self._auth_problem:
            self.banner.set_title("Anmeldung bei Google abgelaufen – Änderungen bleiben lokal gespeichert.")
            self.banner.set_button_label("Neu anmelden")
        else:
            self.banner.set_title("Offline – Änderungen werden später übertragen.")
            self.banner.set_button_label("Erneut versuchen")
        self.banner.set_revealed(True)

    def _on_banner_button(self, *_):
        if self._auth_problem:
            self.show_login()
        else:
            self._manual_sync()

    def _on_login_done(self, _b, ok, msg):
        self._set_syncing(False)
        if ok:
            self._auth_problem = False
            self.banner.set_revealed(False)
            self.win_title.set_subtitle(self.backend.email or "")
            self.stack.set_visible_child_name("notes")
            self.refresh_list()
        elif self.stack.get_visible_child_name() == "notes":
            self._show_banner(msg)

    # ======================================================== Schließen
    def _on_close_request(self, *_):
        if self._closing:
            return False
        self.editor.flush_now()
        prev = self.editor.note
        if prev is not None and prev.id in self._created_ids and is_empty(prev):
            self.backend.mutate(prev.delete)
        self.backend.save_cache()
        if not (self.backend.logged_in and self.backend.has_local_changes()):
            return False

        # Noch nicht übertragene Änderungen hochladen, dann schließen
        self._closing = True
        self.set_sensitive(False)
        self.toasts.add_toast(Adw.Toast(title="Speichere Änderungen in Google Keep …", timeout=0))
        GLib.timeout_add_seconds(20, self._force_close)

        def try_sync(*_):
            if self.backend.syncing:
                return True
            self.backend.sync(on_done=lambda _e: self._force_close())
            return False

        GLib.timeout_add(100, try_sync)
        return True

    def _force_close(self):
        self.backend.save_cache()
        self.destroy()
        return False


ABOUT_DETAILS = (
    "Keep-Notizen bringt Google Keep auf den GNOME-Desktop: Notizen und Checklisten ansehen, "
    "bearbeiten und neu anlegen – ohne Browser.\n\n"
    "Checklisten funktionieren wie in Keep: abhaken, mit Tab einrücken, Enter für den nächsten "
    "Eintrag, erledigte Punkte in eigenem Bereich. Notizen lassen sich anheften, einfärben, mit Labels "
    "ordnen, archivieren und aus dem Papierkorb wiederherstellen; Suche und Label-Filter helfen beim "
    "Finden.\n\n"
    "Änderungen werden kurz nach jeder Bearbeitung und jede Minute mit Google Keep abgeglichen. Eine "
    "Offline-Kopie hält alles griffbereit, Änderungen ohne Verbindung werden später übertragen. Der "
    "Zugang liegt im GNOME-Schlüsselbund.\n\n"
    "Hinweis: Google bietet für private Konten keine Keep-Schnittstelle an; die App nutzt deshalb die "
    "inoffizielle Bibliothek gkeepapi.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)
