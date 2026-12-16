"""Bausteine der Oberfläche: Linien-Kästchen, Abfahrtszeile, Favoritenkarte, Hintergrund-Aufgaben."""

import threading
from datetime import datetime, timezone

from gi.repository import GLib, Gtk, Pango

from .api import PRODUCTS
from .styles import badge_classes

PRODUCT_SHORT = {"suburban": "S", "subway": "U", "tram": "Tram", "bus": "Bus", "ferry": "Fähre",
                 "express": "ICE", "regional": "RE"}


def run_async(func, args, callback):
    """func(*args) im Hintergrund, danach callback(result, error) im GTK-Thread."""
    def worker():
        try:
            res, err = func(*args), None
        except Exception as e:  # noqa: BLE001 – Meldung geht an die Oberfläche
            res, err = None, e
        GLib.idle_add(lambda: (callback(res, err), False)[1])
    threading.Thread(target=worker, daemon=True).start()


def line_badge(text, product):
    lbl = Gtk.Label(label=text, valign=Gtk.Align.CENTER, halign=Gtk.Align.START)
    for c in badge_classes(text, product):
        lbl.add_css_class(c)
    return lbl


def product_badges(products):
    box = Gtk.Box(spacing=4, valign=Gtk.Align.CENTER)
    box.add_css_class("stop-products")
    for p in PRODUCTS:
        if p in products:
            b = line_badge(PRODUCT_SHORT[p], p)
            b.set_tooltip_text(PRODUCTS[p])
            box.append(b)
    return box


def clock(dt):
    return dt.astimezone().strftime("%H:%M") if dt else "–"


def minutes_until(dt, now=None):
    now = now or datetime.now(timezone.utc)
    return int((dt - now).total_seconds() // 60)


class DepartureRow(Gtk.Box):
    """Eine Abfahrt: Linie | Richtung, Gleis, Hinweise | in X min, Uhrzeit, Verspätung."""

    def __init__(self, dep, show_remarks=False):
        super().__init__(spacing=12)
        self.dep = dep
        self.add_css_class("dep-row")
        if dep.cancelled:
            self.add_css_class("dep-cancelled")

        badge = line_badge(dep.line, dep.product)
        badge.set_size_request(48, -1)
        self.append(badge)

        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, valign=Gtk.Align.CENTER)
        direction = Gtk.Label(label=dep.direction or "–", xalign=0, ellipsize=Pango.EllipsizeMode.END)
        direction.add_css_class("dep-dir")
        direction.set_tooltip_text(dep.direction)
        mid.append(direction)

        meta = Gtk.Box(spacing=6)
        meta.add_css_class("dep-meta")
        if dep.platform or dep.planned_platform:
            plat = dep.platform or dep.planned_platform
            txt = f"Gleis {plat}"
            changed = dep.platform and dep.planned_platform and dep.platform != dep.planned_platform
            if changed:
                txt += f" (statt {dep.planned_platform})"
            pl = Gtk.Label(label=txt, xalign=0)
            pl.add_css_class("dep-warn" if changed else "dim-label")
            meta.append(pl)
        if dep.remarks:
            icon = Gtk.Image.new_from_icon_name("dialog-warning-symbolic")
            icon.add_css_class("dep-warn")
            icon.set_tooltip_text("\n\n".join(dep.remarks))
            meta.append(icon)
            if show_remarks:
                rl = Gtk.Label(label=dep.remarks[0], xalign=0, ellipsize=Pango.EllipsizeMode.END, hexpand=True)
                rl.add_css_class("dep-warn")
                rl.set_tooltip_text("\n\n".join(dep.remarks))
                meta.append(rl)
        if meta.get_first_child():
            mid.append(meta)
        self.append(mid)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
        self.mins = Gtk.Label(xalign=1)
        self.mins.add_css_class("dep-mins")
        right.append(self.mins)
        sub = Gtk.Box(spacing=4, halign=Gtk.Align.END)
        self.clock = Gtk.Label(xalign=1)
        self.clock.add_css_class("dep-clock")
        self.clock.add_css_class("dim-label")
        sub.append(self.clock)
        if not dep.cancelled and dep.delay is not None:
            mins = round(dep.delay / 60)
            if mins > 0:
                d = Gtk.Label(label=f"+{mins}")
                d.add_css_class("dep-late")
                d.set_tooltip_text(f"{mins} Minute{'n' if mins != 1 else ''} später (Plan {clock(dep.planned)})")
            elif mins < 0:
                d = Gtk.Label(label=f"{mins}")
                d.add_css_class("dep-ontime")
                d.set_tooltip_text("früher als geplant")
            else:
                d = Gtk.Label(label="±0")
                d.add_css_class("dep-ontime")
                d.set_tooltip_text("pünktlich (Echtzeit)")
            sub.append(d)
        right.append(sub)
        self.append(right)
        self.update()

    def update(self, now=None):
        dep = self.dep
        self.clock.set_label(clock(dep.planned if dep.cancelled else dep.time))
        self.mins.remove_css_class("now")
        if dep.cancelled:
            self.mins.set_label("fällt aus")
            self.mins.add_css_class("dep-cancel-label")
            return
        if dep.time is None:
            self.mins.set_label("–")
            return
        m = minutes_until(dep.time, now)
        if m <= 0:
            self.mins.set_label("jetzt")
            self.mins.add_css_class("now")
        elif m < 60:
            self.mins.set_label(f"{m} min")
        else:
            self.mins.set_label(clock(dep.time))

    def is_gone(self, now=None):
        t = self.dep.planned if self.dep.cancelled else self.dep.time
        return t is not None and minutes_until(t, now) < -1


class FavoriteCard(Gtk.Box):
    """Karte auf der Startseite: Haltestelle mit den nächsten Abfahrten."""

    def __init__(self, fav, on_open, count):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, hexpand=True)
        self.fav = fav
        self.count = count
        self.add_css_class("card")
        self.add_css_class("fav-card")

        head = Gtk.Box(spacing=8)
        head.add_css_class("fav-head")
        titlebox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, hexpand=True, spacing=4)
        title = Gtk.Label(label=fav["name"], xalign=0, ellipsize=Pango.EllipsizeMode.END)
        title.add_css_class("fav-title")
        title.set_tooltip_text(fav["name"])
        titlebox.append(title)
        prods = fav.get("filter") or fav.get("products") or []
        row = Gtk.Box(spacing=8)
        row.append(product_badges(prods))
        if fav.get("filter"):
            fl = Gtk.Label(label="gefiltert")
            fl.add_css_class("dim-label")
            fl.add_css_class("fav-sub")
            row.append(fl)
        titlebox.append(row)
        head.append(titlebox)

        self.spinner = Gtk.Spinner(valign=Gtk.Align.CENTER)
        head.append(self.spinner)
        open_btn = Gtk.Button(icon_name="go-next-symbolic", valign=Gtk.Align.CENTER,
                              tooltip_text="Alle Abfahrten anzeigen")
        open_btn.add_css_class("flat")
        open_btn.connect("clicked", lambda *_: on_open(fav))
        head.append(open_btn)

        menu = _fav_menu(fav["id"])
        mb = Gtk.MenuButton(icon_name="view-more-symbolic", menu_model=menu, valign=Gtk.Align.CENTER,
                            tooltip_text="Favorit bearbeiten")
        mb.add_css_class("flat")
        head.append(mb)
        self.append(head)

        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.list.add_css_class("dep-list")
        self.append(self.list)
        self.status = Gtk.Label(xalign=0, wrap=True, visible=False)
        self.status.add_css_class("fav-status")
        self.status.add_css_class("dim-label")
        self.append(self.status)
        self.set_status("Lade Abfahrten …")

        # Ein Klick auf den Kopf öffnet die Haltestelle
        click = Gtk.GestureClick()
        click.connect("released", lambda *_: on_open(fav))
        titlebox.add_controller(click)
        titlebox.set_cursor_from_name("pointer")

    def set_loading(self, on):
        self.spinner.set_spinning(on)
        self.spinner.set_visible(on)

    def set_status(self, text, error=False):
        self.status.set_label(text or "")
        self.status.set_visible(bool(text))
        if error:
            self.status.remove_css_class("dim-label")
            self.status.add_css_class("dep-late")
        else:
            self.status.add_css_class("dim-label")
            self.status.remove_css_class("dep-late")

    def show_departures(self, deps):
        while (c := self.list.get_first_child()) is not None:
            self.list.remove(c)
        for d in deps[: self.count]:
            self.list.append(DepartureRow(d))
        self.set_status("" if deps else "Keine Abfahrten in den nächsten zwei Stunden.")

    def tick(self, now):
        child = self.list.get_first_child()
        while child is not None:
            nxt = child.get_next_sibling()
            if child.is_gone(now):
                self.list.remove(child)
            else:
                child.update(now)
            child = nxt


def _fav_menu(stop_id):
    from gi.repository import Gio
    menu = Gio.Menu()
    sec = Gio.Menu()
    for label, action in (("Nach vorne", "win.fav-up"), ("Nach hinten", "win.fav-down")):
        item = Gio.MenuItem.new(label, None)
        item.set_action_and_target_value(action, GLib.Variant("s", stop_id))
        sec.append_item(item)
    menu.append_section(None, sec)
    sec2 = Gio.Menu()
    item = Gio.MenuItem.new("Aus Favoriten entfernen", None)
    item.set_action_and_target_value("win.fav-remove", GLib.Variant("s", stop_id))
    sec2.append_item(item)
    menu.append_section(None, sec2)
    return menu
