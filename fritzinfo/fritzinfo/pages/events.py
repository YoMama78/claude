"""Reiter „Ereignisse“: Ereignisprotokoll der FRITZ!Box."""

from datetime import date, timedelta

from gi.repository import Adw, Gtk

from ..widgets import plain_row, Page, clear_box, group, label

CATEGORY_ICONS = {
    "Internet": "fritz-internet-symbolic",
    "WLAN": "network-wireless-symbolic",
    "System": "emblem-system-symbolic",
    "Telefonie": "call-start-symbolic",
    "USB": "media-removable-symbolic",
    "Netzwerk": "fritz-lan-symbolic",
    "DECT": "phone-symbolic",
    "Smart Home": "lightbulb-symbolic",
}
WEEKDAYS = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MAX_ROWS = 500


def day_title(d):
    if d is None:
        return "Ohne Datum"
    today = date.today()
    if d == today:
        return "Heute"
    if d == today - timedelta(days=1):
        return "Gestern"
    return f"{WEEKDAYS[d.weekday()]}, {d:%d.%m.%Y}"


class EventsPage(Page):
    def __init__(self):
        super().__init__(error_icon="fritz-events-symbolic", max_width=1000)
        self.events = []
        self.categories = ["Alle"]

        bar = Gtk.Box(spacing=12)
        self.search = Gtk.SearchEntry(placeholder_text="Ereignisse durchsuchen", hexpand=True)
        self.search.connect("search-changed", lambda *_: self._render())
        bar.append(self.search)
        self.model = Gtk.StringList.new(self.categories)
        self.filter = Gtk.DropDown(model=self.model)
        self.filter.set_tooltip_text("Kategorie")
        self.filter.connect("notify::selected", lambda *_: self._render())
        bar.append(self.filter)
        self.content.append(bar)
        self.summary = label("", css=("dim-label", "caption"))
        self.content.append(self.summary)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=24)
        self.content.append(self.body)

    def update(self, events):
        self.events = sorted(events, key=lambda e: (e["dt"] is not None, e["dt"]), reverse=True)
        cats = sorted({e["category"] for e in self.events if e["category"]})
        current = self._selected()
        if ["Alle"] + cats != self.categories:
            self.categories = ["Alle"] + cats
            self.model.splice(0, self.model.get_n_items(), self.categories)
            self.filter.set_selected(self.categories.index(current) if current in self.categories else 0)
        self._render()
        self.show_content()

    def _selected(self):
        i = self.filter.get_selected()
        return self.categories[i] if 0 <= i < len(self.categories) else "Alle"

    def _render(self):
        clear_box(self.body)
        cat = self._selected()
        q = self.search.get_text().strip().lower()
        items = [e for e in self.events
                 if (cat == "Alle" or e["category"] == cat) and (not q or q in e["text"].lower())]
        n = len(items)
        self.summary.set_label(
            f"{n} von {len(self.events)} Ereignissen" + (f" – die neuesten {MAX_ROWS} werden angezeigt"
                                                         if n > MAX_ROWS else ""))
        if not items:
            st = Adw.StatusPage(icon_name="fritz-events-symbolic", title="Keine Ereignisse",
                                description="Für diesen Filter gibt es keine Einträge.")
            st.add_css_class("compact")
            self.body.append(st)
            return
        current_day, g = object(), None
        for e in items[:MAX_ROWS]:
            d = e["dt"].date() if e["dt"] else None
            if d != current_day:
                current_day = d
                g = group(day_title(d))
                self.body.append(g)
            row = plain_row(Adw.ActionRow, e["text"])
            row.set_title_lines(0)
            tm = e["dt"].strftime("%H:%M:%S") if e["dt"] else f"{e['date']} {e['time']}"
            row.set_subtitle(f"{tm} · {e['category']}")
            row.add_prefix(Gtk.Image.new_from_icon_name(
                CATEGORY_ICONS.get(e["category"], "dialog-information-symbolic")))
            g.add(row)
