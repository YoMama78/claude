"""Editor für Notizen und Checklisten."""

from gi.repository import Adw, Gdk, GLib, Gtk

import gkeepapi

from .colors import css_class

ListNode = gkeepapi.node.List
SORT_DELTA = gkeepapi.node.List.SORT_DELTA
FLUSH_MS = 600


def snapshot(note):
    """Kompakter Fingerabdruck des Inhalts, um Fremdänderungen zu erkennen."""
    if note is None:
        return None
    if isinstance(note, ListNode):
        body = tuple(
            (i.id, i.text, i.checked, i.parent_item.id if i.parent_item else None)
            for i in note.items
        )
    else:
        body = note.text
    return (note.title, body)


def _sort(item) -> int:
    try:
        return int(item.sort)
    except (TypeError, ValueError):
        return 0


class ItemRow(Gtk.ListBoxRow):
    def __init__(self, editor, item):
        super().__init__(activatable=False, selectable=False)
        self.editor = editor
        self.item = item
        self.item_id = item.id
        self.add_css_class("check-item")

        box = Gtk.Box(spacing=6)
        box.set_margin_start(36 if item.indented else 6)
        box.set_margin_end(6)
        self.set_child(box)

        self.check = Gtk.CheckButton(active=item.checked, valign=Gtk.Align.CENTER)
        self.check.connect("toggled", self._on_toggled)
        box.append(self.check)

        self.entry = Gtk.Entry(text=item.text, hexpand=True, has_frame=False)
        self.entry.add_css_class("item-entry")
        if item.checked:
            self.entry.add_css_class("item-done")
        self.entry.connect("changed", self._on_changed)
        self.entry.connect("activate", lambda *_: editor.insert_after(self.item_id))
        keys = Gtk.EventControllerKey(propagation_phase=Gtk.PropagationPhase.CAPTURE)
        keys.connect("key-pressed", self._on_key)
        self.entry.add_controller(keys)
        box.append(self.entry)

        remove = Gtk.Button(icon_name="window-close-symbolic", valign=Gtk.Align.CENTER)
        remove.add_css_class("flat")
        remove.add_css_class("circular")
        remove.add_css_class("item-remove")
        remove.set_tooltip_text("Eintrag löschen")
        remove.connect("clicked", lambda *_: editor.delete_item(self.item_id, focus_prev=False))
        box.append(remove)

    def _on_toggled(self, btn):
        self.editor.set_checked(self.item_id, btn.get_active())

    def _on_changed(self, entry):
        self.editor.pending_items[self.item_id] = entry.get_text()
        self.editor.queue_flush()

    def _on_key(self, ctrl, keyval, keycode, state):
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        if keyval == Gdk.KEY_BackSpace and self.entry.get_text() == "":
            self.editor.delete_item(self.item_id, focus_prev=True)
            return True
        if keyval in (Gdk.KEY_Tab, Gdk.KEY_ISO_Left_Tab):
            if shift or keyval == Gdk.KEY_ISO_Left_Tab:
                self.editor.dedent(self.item_id)
            else:
                self.editor.indent(self.item_id)
            return True
        if keyval == Gdk.KEY_Up:
            self.editor.move_focus(self, -1)
            return True
        if keyval == Gdk.KEY_Down:
            self.editor.move_focus(self, +1)
            return True
        return False


class NoteEditor(Gtk.Box):
    def __init__(self, backend):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.backend = backend
        self.note = None
        self.pending_title = None
        self.pending_text = None
        self.pending_items = {}
        self._flush_timer = 0
        self._rendered = None
        self._color_class = None
        self._building = False
        self.add_css_class("note-editor")

        scroller = Gtk.ScrolledWindow(vexpand=True, hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.append(scroller)
        clamp = _clamp()
        scroller.set_child(clamp)

        self.content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.content.set_margin_top(18)
        self.content.set_margin_bottom(24)
        self.content.set_margin_start(12)
        self.content.set_margin_end(12)
        clamp.set_child(self.content)

        self.title = Gtk.Entry(placeholder_text="Titel", has_frame=False)
        self.title.add_css_class("note-title")
        self.title.connect("changed", self._on_title_changed)
        self.title.connect("activate", lambda *_: self._focus_body())
        self.content.append(self.title)

        self.body_slot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, vexpand=True)
        self.content.append(self.body_slot)

        self.footer = Gtk.Label(xalign=0, wrap=True)
        self.footer.add_css_class("dim-label")
        self.footer.add_css_class("caption")
        self.content.append(self.footer)

        self.textview = None
        self.items_list = None
        self.done_list = None

    # ------------------------------------------------------------ Laden
    def set_note(self, note, force=False):
        if note is self.note and not force:
            return
        self.flush_now()
        self.note = note
        self._build()

    def _build(self, focus=None):
        self._building = True
        note = self.note
        if self._color_class:
            self.remove_css_class(self._color_class)
            self._color_class = None
        child = self.body_slot.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.body_slot.remove(child)
            child = nxt
        self.textview = self.items_list = self.done_list = None
        if note is None:
            self._building = False
            return

        self._color_class = css_class(note.color)
        self.add_css_class(self._color_class)
        self.title.set_text(note.title or "")
        editable = not note.trashed
        self.title.set_editable(editable)

        if isinstance(note, ListNode):
            self._build_list(editable)
        else:
            self.textview = Gtk.TextView(
                wrap_mode=Gtk.WrapMode.WORD_CHAR,
                vexpand=True,
                editable=editable,
                accepts_tab=False,
            )
            self.textview.add_css_class("note-body")
            self.textview.get_buffer().set_text(note.text or "")
            self.textview.get_buffer().connect("changed", self._on_text_changed)
            self.body_slot.append(self.textview)

        self._update_footer()
        self._rendered = snapshot(note)
        self._building = False
        if focus:
            GLib.idle_add(self._restore_focus, focus)

    def _build_list(self, editable):
        note = self.note
        self.items_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.items_list.add_css_class("checklist")
        for item in note.unchecked:
            if item.parent_item is not None and item.parent_item.checked:
                continue
            self.items_list.append(ItemRow(self, item))
        self.body_slot.append(self.items_list)

        if editable:
            add = Gtk.Button(halign=Gtk.Align.START)
            add.add_css_class("flat")
            add.set_child(Adw.ButtonContent(icon_name="list-add-symbolic", label="Eintrag hinzufügen"))
            add.connect("clicked", lambda *_: self.append_item())
            self.body_slot.append(add)

        done = note.checked
        if done:
            exp = Gtk.Expander(label=f"{len(done)} erledigt", expanded=True)
            exp.add_css_class("done-expander")
            self.done_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
            self.done_list.add_css_class("checklist")
            for item in done:
                self.done_list.append(ItemRow(self, item))
            exp.set_child(self.done_list)
            self.body_slot.append(exp)

        if not editable:
            for lb in (self.items_list, self.done_list):
                if lb:
                    lb.set_sensitive(False)

    def _update_footer(self):
        note = self.note
        if note is None:
            self.footer.set_text("")
            return
        parts = []
        try:
            ts = note.timestamps.edited or note.timestamps.updated
            if ts and ts.year > 1970:
                parts.append("Bearbeitet " + ts.astimezone().strftime("%d.%m.%Y, %H:%M"))
        except Exception:
            pass
        labels = [l.name for l in note.labels.all()]
        if labels:
            parts.append("Labels: " + ", ".join(sorted(labels, key=str.lower)))
        if note.trashed:
            parts.append("Im Papierkorb – zum Bearbeiten wiederherstellen")
        self.footer.set_text("  ·  ".join(parts))

    # ---------------------------------------------------------- Fokus
    def current_focus(self):
        """Merkt sich, wo der Cursor steht, um ihn nach einem Neuaufbau zurückzusetzen."""
        root = self.get_root()
        w = root.get_focus() if root else None
        while w is not None and w is not self:
            if w is self.title:
                return ("title", self.title.get_position())
            if self.textview is not None and w is self.textview:
                buf = self.textview.get_buffer()
                return ("text", buf.get_iter_at_mark(buf.get_insert()).get_offset())
            if isinstance(w, ItemRow):
                return ("item", w.item_id, w.entry.get_position())
            w = w.get_parent()
        return None

    def _rows(self):
        rows = []
        for lb in (self.items_list, self.done_list):
            if lb is None:
                continue
            r = lb.get_first_child()
            while r:
                if isinstance(r, ItemRow):
                    rows.append(r)
                r = r.get_next_sibling()
        return rows

    def _restore_focus(self, focus):
        kind = focus[0]
        if kind == "title":
            self.title.grab_focus()
            self.title.set_position(focus[1])
        elif kind == "text" and self.textview is not None:
            self.textview.grab_focus()
            buf = self.textview.get_buffer()
            buf.place_cursor(buf.get_iter_at_offset(focus[1]))
        elif kind == "item":
            for row in self._rows():
                if row.item_id == focus[1]:
                    row.entry.grab_focus()
                    pos = focus[2] if focus[2] is not None else -1
                    row.entry.set_position(pos)
                    break
        return False

    def _focus_body(self):
        if self.textview is not None:
            self.textview.grab_focus()
        else:
            rows = self._rows()
            if rows:
                rows[0].entry.grab_focus()
            else:
                self.append_item()

    def focus_title(self):
        self.title.grab_focus()

    def move_focus(self, row, step):
        rows = self._rows()
        if row in rows:
            idx = rows.index(row) + step
            if 0 <= idx < len(rows):
                rows[idx].entry.grab_focus()
                rows[idx].entry.set_position(-1)
            elif idx < 0:
                self.title.grab_focus()

    # ------------------------------------------------------ Texteingaben
    def _on_title_changed(self, entry):
        if self._building or self.note is None:
            return
        self.pending_title = entry.get_text()
        self.queue_flush()

    def _on_text_changed(self, buf):
        if self._building or self.note is None:
            return
        self.pending_text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
        self.queue_flush()

    def queue_flush(self):
        if self._building:
            return
        if self._flush_timer:
            GLib.source_remove(self._flush_timer)
        self._flush_timer = GLib.timeout_add(FLUSH_MS, self._flush_timeout)

    def _flush_timeout(self):
        self._flush_timer = 0
        self.flush_now()
        return False

    def has_pending(self):
        return bool(
            self.pending_title is not None or self.pending_text is not None or self.pending_items
        )

    def _apply_pending(self, note):
        """Schreibt gesammelte Eingaben ins Modell. Läuft innerhalb von mutate()."""
        title, text, items = self.pending_title, self.pending_text, self.pending_items
        self.pending_title = self.pending_text = None
        self.pending_items = {}
        if note is None:
            return
        if title is not None and title != note.title:
            note.title = title
        if text is not None and not isinstance(note, ListNode) and text != note.text:
            note.text = text
        if items and isinstance(note, ListNode):
            by_id = {i.id: i for i in note.items}
            for item_id, value in items.items():
                it = by_id.get(item_id)
                if it is not None and it.text != value:
                    it.text = value

    def flush_now(self):
        if self._flush_timer:
            GLib.source_remove(self._flush_timer)
            self._flush_timer = 0
        if not self.has_pending():
            return
        note = self.note

        def fn():
            self._apply_pending(note)
            if note is self.note:
                self._rendered = snapshot(note)

        self.backend.mutate(fn, then=self._notify_list)

    def _notify_list(self):
        self.backend.emit("changed")

    # -------------------------------------------------- Strukturänderungen
    def _structural(self, op, focus_fn=None):
        note = self.note
        if note is None or note.trashed:
            return
        if self._flush_timer:
            GLib.source_remove(self._flush_timer)
            self._flush_timer = 0
        result = {}

        def fn():
            self._apply_pending(note)
            result["focus"] = op(note)

        def then():
            if note is not self.note:
                return
            focus = result.get("focus")
            if focus is None and focus_fn:
                focus = focus_fn()
            self._build(focus=focus)
            self._notify_list()

        self.backend.mutate(fn, then=then)

    def _item(self, note, item_id):
        for i in note.items:
            if i.id == item_id:
                return i
        return None

    def _renumber(self, note):
        items = note.items
        base = max((_sort(i) for i in items), default=0) + SORT_DELTA * (len(items) + 1)
        for idx, it in enumerate(items):
            it.sort = base - idx * SORT_DELTA

    def insert_after(self, item_id):
        def op(note):
            cur = self._item(note, item_id)
            if cur is None:
                return None
            order = note.items
            idx = order.index(cur)
            nxt = order[idx + 1] if idx + 1 < len(order) else None
            if nxt is not None and abs(_sort(cur) - _sort(nxt)) < 2:
                self._renumber(note)
            sort = (_sort(cur) + _sort(nxt)) // 2 if nxt else _sort(cur) - SORT_DELTA
            new = note.add("", False, sort=sort)
            if cur.parent_item is not None:
                cur.parent_item.indent(new)
            return ("item", new.id, 0)

        self._structural(op)

    def append_item(self):
        def op(note):
            new = note.add("", False, sort=gkeepapi.node.NewListItemPlacementValue.Bottom)
            return ("item", new.id, 0)

        self._structural(op)

    def delete_item(self, item_id, focus_prev):
        rows = [r for r in self._rows()]
        prev_focus = None
        for idx, r in enumerate(rows):
            if r.item_id == item_id:
                if focus_prev and idx > 0:
                    prev_focus = ("item", rows[idx - 1].item_id, None)
                elif focus_prev:
                    prev_focus = ("title", -1)
                break

        def op(note):
            it = self._item(note, item_id)
            if it is None:
                return prev_focus
            for child in list(it.subitems):
                it.dedent(child)
            it.delete()
            return prev_focus

        self._structural(op)

    def set_checked(self, item_id, value):
        if self._building:
            return

        def op(note):
            it = self._item(note, item_id)
            if it is None:
                return None
            it.checked = value
            for child in it.subitems:
                child.checked = value
            return None

        self._structural(op)

    def indent(self, item_id):
        def op(note):
            it = self._item(note, item_id)
            if it is None or it.indented or it.subitems:
                return ("item", item_id, None)
            visible = [r.item_id for r in self._rows()]
            if item_id not in visible:
                return None
            idx = visible.index(item_id)
            if idx == 0:
                return ("item", item_id, None)
            prev = self._item(note, visible[idx - 1])
            parent = prev.parent_item or prev
            if parent.checked != it.checked:
                return ("item", item_id, None)
            parent.indent(it)
            return ("item", item_id, None)

        self._structural(op)

    def dedent(self, item_id):
        def op(note):
            it = self._item(note, item_id)
            if it is not None and it.parent_item is not None:
                it.parent_item.dedent(it)
            return ("item", item_id, None)

        self._structural(op)

    # ---------------------------------------------- Fremdänderungen (Sync)
    def refresh_from_model(self):
        """Nach einem Sync: neu aufbauen, falls sich die Notiz auf dem Server geändert hat."""
        note = self.note
        if note is None:
            return
        if note.deleted:
            self.set_note(None, force=True)
            return
        self._update_footer()
        if self.has_pending():
            return
        if self._color_class != css_class(note.color):
            self.remove_css_class(self._color_class)
            self._color_class = css_class(note.color)
            self.add_css_class(self._color_class)
        if snapshot(note) != self._rendered:
            self._build(focus=self.current_focus())

    def rebuild(self):
        self._build(focus=self.current_focus())


def _clamp():
    return Adw.Clamp(maximum_size=760, tightening_threshold=560)
