"""Hauptfenster: Startseite mit Suche und Favoriten, Haltestellen-Seite mit allen Abfahrten."""

from datetime import datetime, timezone

from gi.repository import Adw, Gio, GLib, Gtk

from . import api, disruptions, theme
from .config import APP_ID, APP_NAME, REPO_URL, VERSION
from .widgets import PRODUCT_SHORT, DepartureRow, FavoriteCard, line_badge, product_badges, run_async

FAV_DURATION = 120     # Minuten Vorschau für Favoriten (damit nachts auch 5 Abfahrten kommen)
FAV_FETCH = 15         # mehr Abfahrten holen als angezeigt – liefert mehr Störungsmeldungen, gleiche Anzahl Anfragen
STOP_DURATION = 90

ABOUT_DETAILS = (
    "Abfahrten zeigt die nächsten Abfahrten an Berliner Haltestellen – S-Bahn, U-Bahn, Tram, Bus, "
    "Fähren und Regionalzüge – mit Echtzeitdaten, Verspätungen, Gleisänderungen, Ausfällen und Störungsmeldungen.\n\n"
    "Haltestellen findest du über die Suche; mit dem Stern landen sie als Favoriten auf der Startseite, "
    "jeweils mit den nächsten fünf Abfahrten. Meldet die BVG bei diesen Haltestellen Störungen oder Bauarbeiten, "
    "fasst ein Hinweis oben auf der Startseite sie zusammen – mit betroffenen Linien und Haltestellen. Pro Haltestelle lässt sich auf bestimmte Verkehrsmittel filtern, "
    "die Auswahl gilt dann auch für den Favoriten. Die Anzeige aktualisiert sich automatisch, die Minuten "
    "bis zur Abfahrt laufen dazwischen live mit.\n\n"
    "Die Daten kommen von v6.bvg.transport.rest, einem freien Dienst von Jannis Redmann, der die "
    "Fahrplanauskunft der BVG bereitstellt (ohne Anmeldung, höchstens 100 Anfragen pro Minute). "
    "Die App speichert nur deine Favoriten und Einstellungen lokal in ~/.config/abfahrten.\n\n"
    "Realisiert von Andreas Rohr mit Claude AI, dem KI-Assistenten von Anthropic."
)

REFRESH_CHOICES = (("30", "Alle 30 Sekunden"), ("60", "Jede Minute"), ("120", "Alle 2 Minuten"), ("0", "Aus"))


class MainWindow(Adw.ApplicationWindow):
    def __init__(self, app):
        w, h = app.settings.get("window")
        super().__init__(application=app, title=APP_NAME, default_width=w, default_height=h)
        self.app = app
        self.settings = app.settings
        self.cards = {}
        self.search_gen = 0
        self.fav_gen = 0
        self.stop_page = None
        self._search_timer = 0
        self._refresh_timer = 0
        self._syncing = False
        self.fav_data = {}
        self.disruptions = []

        self.toasts = Adw.ToastOverlay()
        self.nav = Adw.NavigationView()
        self.nav.connect("popped", self._on_popped)
        self.toasts.set_child(self.nav)
        self.set_content(self.toasts)
        self.nav.add(self._build_home())

        self._actions()
        self.rebuild_favorites()
        self._restart_refresh()
        GLib.timeout_add_seconds(15, self._tick)
        self.connect("close-request", self._on_close)

    # ------------------------------------------------------------ Aufbau
    def _build_home(self):
        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.home_title = Adw.WindowTitle(title=APP_NAME, subtitle="BVG-Abfahrten")
        header.set_title_widget(self.home_title)
        refresh = Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Aktualisieren (Strg+R)",
                             action_name="win.refresh")
        header.pack_start(refresh)
        header.pack_end(self._main_menu())
        tv.add_top_bar(header)

        self.search = Gtk.SearchEntry(placeholder_text="Haltestelle suchen, z. B. Alexanderplatz", hexpand=True)
        self.search.add_css_class("big-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        self.search.connect("stop-search", lambda *_: self.search.set_text(""))
        clamp = Adw.Clamp(maximum_size=760, child=self.search, margin_start=12, margin_end=12,
                          margin_top=6, margin_bottom=6)
        tv.add_top_bar(clamp)

        # Hinweis auf Störungen bei den Favoriten
        self.banner = Adw.Banner(button_label="Anzeigen", revealed=False)
        self.banner.add_css_class("stoer-banner")
        self.banner.connect("button-clicked", lambda *_: self._show_disruptions())
        tv.add_top_bar(self.banner)

        self.home_stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE)

        # Favoriten
        self.fav_grid = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True,
                                    min_children_per_line=1, max_children_per_line=2,
                                    column_spacing=12, row_spacing=12, valign=Gtk.Align.START)
        self.fav_grid.add_css_class("fav-grid")
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sc.set_child(Adw.Clamp(maximum_size=1200, child=self.fav_grid, css_classes=["page-content"]))
        self.home_stack.add_named(sc, "favs")

        empty = Adw.StatusPage(icon_name="starred-symbolic", title="Noch keine Favoriten",
                               description="Suche oben nach einer Haltestelle und tippe auf den Stern – "
                                           "dann erscheinen hier ihre nächsten Abfahrten.")
        self.home_stack.add_named(empty, "empty")

        # Suchergebnisse
        res_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.results = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.results.add_css_class("boxed-list")
        self.results.connect("row-activated", lambda _lb, row: self.open_stop(row.stop))
        res_box.append(self.results)
        self.result_status = Adw.StatusPage(icon_name="system-search-symbolic", vexpand=True)
        sc2 = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sc2.set_child(Adw.Clamp(maximum_size=760, child=res_box, css_classes=["page-content"]))
        self.home_stack.add_named(sc2, "results")
        self.home_stack.add_named(self.result_status, "result-status")

        tv.set_content(self.home_stack)
        page = Adw.NavigationPage(title=APP_NAME, tag="home", child=tv)
        return page

    def _main_menu(self):
        menu = Gio.Menu()
        sec = Gio.Menu()
        sec.append("Aktualisieren", "win.refresh")
        sec.append("Störungen bei Favoriten", "win.disruptions")
        menu.append_section(None, sec)
        look = Gio.Menu()
        design = Gio.Menu()
        for key, label in theme.THEMES.items():
            design.append(label, f"app.theme::{key}")
        look.append_submenu("Design", design)
        auto = Gio.Menu()
        for val, label in REFRESH_CHOICES:
            auto.append(label, f"win.refresh-interval::{val}")
        look.append_submenu("Automatisch aktualisieren", auto)
        menu.append_section(None, look)
        sec2 = Gio.Menu()
        sec2.append("Tastenkürzel", "win.shortcuts")
        sec2.append(f"Über {APP_NAME}", "win.about")
        sec2.append("Beenden", "app.quit")
        menu.append_section(None, sec2)
        return Gtk.MenuButton(icon_name="open-menu-symbolic", menu_model=menu, primary=True,
                              tooltip_text="Hauptmenü")

    def _actions(self):
        def add(name, cb, param=None, accels=()):
            act = Gio.SimpleAction.new(name, GLib.VariantType.new(param) if param else None)
            act.connect("activate", cb)
            self.add_action(act)
            if accels:
                self.app.set_accels_for_action(f"win.{name}", list(accels))
            return act

        add("refresh", lambda *_: self.refresh(manual=True), accels=("<Control>r", "F5"))
        add("search", lambda *_: self._focus_search(), accels=("<Control>f", "<Control>l"))
        add("about", lambda *_: self._show_about())
        add("disruptions", lambda *_: self._show_disruptions(), accels=("<Control>i",))
        add("shortcuts", lambda *_: self._show_shortcuts(), accels=("<Control>question",))
        add("fav-up", lambda _a, v: self._move_fav(v.get_string(), -1), "s")
        add("fav-down", lambda _a, v: self._move_fav(v.get_string(), 1), "s")
        add("fav-remove", lambda _a, v: self._remove_fav(v.get_string()), "s")
        add("toggle-fav", lambda *_: self.stop_page and self.stop_page.toggle_favorite(), accels=("<Control>d",))
        add("back", lambda *_: self._back(), accels=("<Alt>Left",))

        cur = str(self.settings.get("refresh"))
        ri = Gio.SimpleAction.new_stateful("refresh-interval", GLib.VariantType.new("s"), GLib.Variant("s", cur))
        ri.connect("change-state", self._on_interval)
        self.add_action(ri)

    # ------------------------------------------------------------ Favoriten
    def rebuild_favorites(self):
        while (c := self.fav_grid.get_first_child()) is not None:
            self.fav_grid.remove(c)
        self.cards = {}
        favs = self.settings.favorites()
        for fav in favs:
            card = FavoriteCard(fav, lambda f: self.open_stop(api.Stop.from_dict(f)),
                                self.settings.get("fav_results"))
            self.cards[fav["id"]] = card
            child = Gtk.FlowBoxChild(child=card, focusable=False)
            self.fav_grid.append(child)
        self.fav_grid.set_max_children_per_line(2 if len(favs) > 1 else 1)
        # Sterne in den Suchergebnissen angleichen
        self._syncing = True
        row = self.results.get_first_child()
        while row is not None:
            if hasattr(row, "star"):
                row.star.set_active(self.settings.is_favorite(row.stop.id))
            row = row.get_next_sibling()
        self._syncing = False
        if not self.search.get_text().strip():
            self.home_stack.set_visible_child_name("favs" if favs else "empty")
        self.refresh_favorites()

    def refresh_favorites(self):
        favs = self.settings.favorites()
        if not favs:
            self.fav_data = {}
            self._update_disruptions()
            return
        self.fav_gen += 1
        gen = self.fav_gen
        for f in favs:
            if f["id"] in self.cards:
                self.cards[f["id"]].set_loading(True)

        def load_all():
            # nacheinander statt parallel – schont das Anfragelimit der API
            out = []
            for f in favs:
                flt = set(f["filter"]) if f.get("filter") else None
                try:
                    n = max(FAV_FETCH, self.settings.get("fav_results"))
                    out.append((f["id"], api.departures(f["id"], n, FAV_DURATION, flt), None))
                except Exception as e:  # noqa: BLE001
                    out.append((f["id"], None, e))
                GLib.idle_add(self._fav_result, gen, *out[-1])
            return out

        run_async(load_all, (), lambda *_: self._fav_done(gen))

    def _fav_result(self, gen, stop_id, deps, err):
        card = self.cards.get(stop_id)
        if gen != self.fav_gen or card is None:
            return False
        card.set_loading(False)
        if err is not None:
            card.set_status(str(err) if isinstance(err, api.ApiError) else f"Fehler: {err}", error=True)
        else:
            card.show_departures(deps)
            self.fav_data[stop_id] = deps
        return False

    def _fav_done(self, gen):
        if gen == self.fav_gen:
            self.home_title.set_subtitle(f"Aktualisiert {datetime.now().strftime('%H:%M:%S')}")
            self._update_disruptions()

    # ------------------------------------------------------------ Störungen
    def _update_disruptions(self):
        favs = self.settings.favorites()
        ids = {f["id"] for f in favs}
        self.fav_data = {k: v for k, v in self.fav_data.items() if k in ids}   # entfernte Favoriten vergessen
        self.disruptions = disruptions.collect(
            [(f["name"], self.fav_data.get(f["id"], [])) for f in favs])
        n = len(self.disruptions)
        if n:
            self.banner.set_title(GLib.markup_escape_text(disruptions.banner_title(n)))
        self.banner.set_revealed(bool(n))

    def _show_disruptions(self):
        dlg = Adw.Dialog(title="Störungen bei deinen Favoriten", content_width=560, content_height=620)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        if not self.disruptions:
            tv.set_content(Adw.StatusPage(
                icon_name="emblem-ok-symbolic", title="Keine Störungen",
                description="Bei den nächsten Abfahrten deiner Favoriten meldet die BVG gerade nichts."))
        else:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
            for d in self.disruptions:
                box.append(_disruption_card(d))
            note = Gtk.Label(label="Die BVG-Schnittstelle bietet keine Übersicht für das ganze Netz. Hier stehen "
                                   "die Meldungen, die an den nächsten Abfahrten deiner Favoriten hängen.",
                             wrap=True, xalign=0)
            note.add_css_class("dim-label")
            note.add_css_class("updated")
            box.append(note)
            sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
            sc.set_child(Adw.Clamp(maximum_size=600, child=box, css_classes=["page-content"]))
            tv.set_content(sc)
        dlg.set_child(tv)
        dlg.present(self)

    def _move_fav(self, stop_id, delta):
        self.settings.move_favorite(stop_id, delta)
        self.rebuild_favorites()

    def _remove_fav(self, stop_id):
        favs = {f["id"]: f for f in self.settings.favorites()}
        fav = favs.get(stop_id)
        self.settings.remove_favorite(stop_id)
        self.rebuild_favorites()
        if fav:
            toast = Adw.Toast(title=f"„{fav['name']}“ entfernt", button_label="Rückgängig", timeout=6)
            toast.connect("button-clicked", lambda *_: self._undo_remove(fav))
            self.toasts.add_toast(toast)

    def _undo_remove(self, fav):
        self.settings.data["favorites"] = self.settings.favorites() + [fav]
        self.settings.save()
        self.rebuild_favorites()

    def favorites_changed(self):
        self.rebuild_favorites()

    # ------------------------------------------------------------ Suche
    def _focus_search(self):
        if self.nav.get_visible_page().get_tag() != "home":
            self.nav.pop_to_tag("home")
        self.search.grab_focus()

    def _on_search_changed(self, entry):
        if self._search_timer:
            GLib.source_remove(self._search_timer)
            self._search_timer = 0
        text = entry.get_text().strip()
        if not text:
            self.search_gen += 1
            self.home_stack.set_visible_child_name("favs" if self.settings.favorites() else "empty")
            return
        if len(text) < 2:
            return
        self._search_timer = GLib.timeout_add(350, self._run_search, text)

    def _run_search(self, text):
        self._search_timer = 0
        self.search_gen += 1
        gen = self.search_gen
        self.result_status.set_title("Suche …")
        self.result_status.set_description(None)
        self.result_status.set_icon_name("system-search-symbolic")
        if self.home_stack.get_visible_child_name() != "results":
            self.home_stack.set_visible_child_name("result-status")
        run_async(api.search_stops, (text,), lambda res, err: self._search_done(gen, text, res, err))
        return False

    def _search_done(self, gen, text, stops, err):
        if gen != self.search_gen:
            return
        while (c := self.results.get_first_child()) is not None:
            self.results.remove(c)
        if err is not None:
            self.result_status.set_icon_name("network-offline-symbolic")
            self.result_status.set_title("Suche nicht möglich")
            self.result_status.set_description(str(err))
            self.home_stack.set_visible_child_name("result-status")
            return
        if not stops:
            self.result_status.set_icon_name("system-search-symbolic")
            self.result_status.set_title("Keine Haltestelle gefunden")
            self.result_status.set_description(f"Zu „{GLib.markup_escape_text(text)}“ gibt es keine Treffer.")
            self.home_stack.set_visible_child_name("result-status")
            return
        for stop in stops:
            self.results.append(self._result_row(stop))
        self.home_stack.set_visible_child_name("results")

    def _result_row(self, stop):
        row = Adw.ActionRow(title=stop.name, activatable=True, use_markup=False)
        row.stop = stop
        row.add_css_class("result-row")
        row.add_prefix(Gtk.Image.new_from_icon_name("mark-location-symbolic"))
        row.add_suffix(product_badges(stop.products))
        star = Gtk.ToggleButton(valign=Gtk.Align.CENTER, active=self.settings.is_favorite(stop.id))
        star.add_css_class("fav-star")

        def sync(btn):
            on = btn.get_active()
            btn.set_icon_name("starred-symbolic" if on else "non-starred-symbolic")
            btn.set_tooltip_text("Aus Favoriten entfernen" if on else "Zu Favoriten hinzufügen")
        sync(star)

        def toggled(btn):
            sync(btn)
            if self._syncing:
                return
            if btn.get_active():
                self.settings.add_favorite(stop)
                self.toasts.add_toast(Adw.Toast(title=f"„{stop.name}“ ist jetzt ein Favorit", timeout=3))
            else:
                self.settings.remove_favorite(stop.id)
            self.rebuild_favorites()
        star.connect("toggled", toggled)
        row.add_suffix(star)
        row.star = star
        row.add_suffix(Gtk.Image.new_from_icon_name("go-next-symbolic"))
        return row

    def _on_search_activate(self, _entry):
        first = self.results.get_row_at_index(0)
        if first is not None and self.home_stack.get_visible_child_name() == "results":
            self.open_stop(first.stop)

    # ------------------------------------------------------------ Haltestelle
    def open_stop(self, stop):
        page = StopPage(self, stop)
        self.stop_page = page
        self.nav.push(page)
        page.load()

    def _on_popped(self, _nav, page):
        if page is self.stop_page:
            self.stop_page = None
        self.refresh_favorites()

    def _back(self):
        if self.nav.get_visible_page().get_tag() != "home":
            self.nav.pop()

    # ------------------------------------------------------------ Aktualisieren
    def refresh(self, manual=False):
        if self.stop_page is not None:
            self.stop_page.load()
        else:
            self.refresh_favorites()
        return True

    def _on_interval(self, action, value):
        action.set_state(value)
        self.settings.set("refresh", int(value.get_string()))
        self._restart_refresh()

    def _restart_refresh(self):
        if self._refresh_timer:
            GLib.source_remove(self._refresh_timer)
            self._refresh_timer = 0
        secs = int(self.settings.get("refresh") or 0)
        if secs > 0:
            self._refresh_timer = GLib.timeout_add_seconds(secs, self._auto_refresh)

    def _auto_refresh(self):
        if self.is_visible() and not self.is_suspended():
            self.refresh()
        return True

    def is_suspended(self):
        try:
            return Gtk.Window.is_suspended(self)   # GTK ≥ 4.12: minimiert/verdeckt
        except AttributeError:
            return False

    def _tick(self):
        now = datetime.now(timezone.utc)
        for card in self.cards.values():
            card.tick(now)
        if self.stop_page is not None:
            self.stop_page.tick(now)
        return True

    # ------------------------------------------------------------ Dialoge
    def _show_about(self):
        about = Adw.AboutDialog(
            application_name=APP_NAME, application_icon=APP_ID, version=VERSION,
            developer_name="Andreas Rohr", license_type=Gtk.License.GPL_3_0,
            comments=GLib.markup_escape_text(ABOUT_DETAILS),   # wird als Markup gelesen („&“!)
        )
        about.add_link("Quellcode auf GitHub", REPO_URL)
        about.add_link("Datenquelle: v6.bvg.transport.rest", "https://v6.bvg.transport.rest/")
        about.add_credit_section("Umgesetzt mit Claude AI", ["Claude, KI-Assistent von Anthropic https://claude.ai"])
        about.present(self)

    def _show_shortcuts(self):
        dlg = Adw.Dialog(title="Tastenkürzel", content_width=420)
        tv = Adw.ToolbarView()
        tv.add_top_bar(Adw.HeaderBar())
        page = Adw.PreferencesPage()
        g = Adw.PreferencesGroup()
        for keys, what in (("Strg+F", "Haltestelle suchen"), ("Eingabe", "Ersten Treffer öffnen"),
                           ("Strg+R / F5", "Aktualisieren"), ("Strg+I", "Störungen bei Favoriten"), ("Strg+D", "Haltestelle zu Favoriten / entfernen"),
                           ("Alt+← / Esc", "Zurück zur Startseite"), ("Strg+Q", "Beenden")):
            row = Adw.ActionRow(title=what)
            lbl = Gtk.Label(label=keys)
            lbl.add_css_class("dim-label")
            row.add_suffix(lbl)
            g.add(row)
        page.add(g)
        tv.set_content(page)
        dlg.set_child(tv)
        dlg.present(self)

    def _on_close(self, *_):
        self.settings.set("window", [self.get_width() or 980, self.get_height() or 760])
        return False


class StopPage(Adw.NavigationPage):
    """Alle nächsten Abfahrten einer Haltestelle, mit Filter nach Verkehrsmitteln und Stern."""

    def __init__(self, win, stop):
        super().__init__(title=stop.name, tag=f"stop-{stop.id}")
        self.win = win
        self.stop = stop
        self.gen = 0
        fav = next((f for f in win.settings.favorites() if f["id"] == stop.id), None)
        if not stop.products and fav:
            stop.products = fav.get("products", [])
        self.filter = set(fav["filter"]) if fav and fav.get("filter") else None

        tv = Adw.ToolbarView()
        header = Adw.HeaderBar()
        self.title = Adw.WindowTitle(title=stop.name, subtitle="Lade …")
        header.set_title_widget(self.title)
        self.star = Gtk.ToggleButton(active=win.settings.is_favorite(stop.id))
        self.star.add_css_class("fav-star")
        self._sync_star()
        self.star.connect("toggled", self._on_star)
        header.pack_end(self.star)
        header.pack_end(Gtk.Button(icon_name="view-refresh-symbolic", tooltip_text="Aktualisieren (Strg+R)",
                                   action_name="win.refresh"))
        self.spinner = Gtk.Spinner()
        header.pack_end(self.spinner)
        tv.add_top_bar(header)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        # Filterknöpfe – nur Verkehrsmittel, die hier halten
        prods = [p for p in api.PRODUCTS if p in (stop.products or api.PRODUCTS)]
        self.chips = {}
        if len(prods) > 1:
            bar = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=8,
                              column_spacing=6, row_spacing=6)
            bar.add_css_class("filter-bar")
            for p in prods:
                chip = Gtk.ToggleButton(active=self.filter is None or p in self.filter)
                chip.add_css_class("filter-chip")
                box = Gtk.Box(spacing=6)
                box.append(line_badge(PRODUCT_SHORT[p], p))
                box.append(Gtk.Label(label=api.PRODUCTS[p]))
                chip.set_child(box)
                chip.connect("toggled", self._on_chip, p)
                self.chips[p] = chip
                bar.append(Gtk.FlowBoxChild(child=chip, focusable=False))
            content.append(bar)
            self.filter_hint = Gtk.Label(xalign=0, wrap=True)
            self.filter_hint.add_css_class("dim-label")
            self.filter_hint.add_css_class("updated")
            content.append(self.filter_hint)
            self._update_hint()

        self.list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.list.add_css_class("boxed-list")
        content.append(self.list)
        self.status = Adw.StatusPage(vexpand=True, visible=False)
        content.append(self.status)

        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, vexpand=True)
        sc.set_child(Adw.Clamp(maximum_size=860, child=content, css_classes=["page-content"]))
        tv.set_content(sc)
        self.set_child(tv)

        esc = Gtk.ShortcutController(scope=Gtk.ShortcutScope.MANAGED)
        esc.add_shortcut(Gtk.Shortcut(trigger=Gtk.ShortcutTrigger.parse_string("Escape"),
                                      action=Gtk.CallbackAction.new(lambda *_: (win.nav.pop(), True)[1])))
        self.add_controller(esc)

    # Stern
    def _sync_star(self):
        on = self.star.get_active()
        self.star.set_icon_name("starred-symbolic" if on else "non-starred-symbolic")
        self.star.set_tooltip_text("Aus Favoriten entfernen (Strg+D)" if on else "Zu Favoriten hinzufügen (Strg+D)")

    def toggle_favorite(self):
        self.star.set_active(not self.star.get_active())

    def _on_star(self, btn):
        self._sync_star()
        s = self.win.settings
        if btn.get_active():
            s.add_favorite(self.stop)
            s.set_favorite_filter(self.stop.id, self.filter)
            self.win.toasts.add_toast(Adw.Toast(title="Zu den Favoriten hinzugefügt", timeout=3))
        else:
            s.remove_favorite(self.stop.id)
            self.win.toasts.add_toast(Adw.Toast(title="Aus den Favoriten entfernt", timeout=3))
        self._update_hint()
        self.win.rebuild_favorites()

    # Filter
    def _on_chip(self, chip, product):
        active = {p for p, c in self.chips.items() if c.get_active()}
        if not active:              # mindestens ein Verkehrsmittel bleibt an
            chip.set_active(True)
            return
        self.filter = None if len(active) == len(self.chips) else active
        if self.win.settings.is_favorite(self.stop.id):
            self.win.settings.set_favorite_filter(self.stop.id, self.filter)
            self.win.rebuild_favorites()
        self._update_hint()
        self.load()

    def _update_hint(self):
        if not hasattr(self, "filter_hint"):
            return
        if self.filter is None:
            txt = "Alle Verkehrsmittel. Tippe auf ein Verkehrsmittel, um es aus- oder einzublenden."
        else:
            txt = "Gefiltert: " + ", ".join(api.PRODUCTS[p] for p in api.PRODUCTS if p in self.filter) + "."
            if self.win.settings.is_favorite(self.stop.id):
                txt += " Gilt auch für den Favoriten auf der Startseite."
        self.filter_hint.set_label(txt)

    # Daten
    def load(self):
        self.gen += 1
        gen = self.gen
        self.spinner.set_spinning(True)
        run_async(api.departures, (self.stop.id, self.win.settings.get("stop_results"), STOP_DURATION, self.filter),
                  lambda res, err: self._done(gen, res, err))

    def _done(self, gen, deps, err):
        if gen != self.gen:
            return
        self.spinner.set_spinning(False)
        if err is not None:
            if self.list.get_first_child() is None:
                self._show_status("network-offline-symbolic", "Abfahrten nicht verfügbar", str(err))
            else:
                self.win.toasts.add_toast(Adw.Toast(title=str(err), timeout=4))
            self.title.set_subtitle("Aktualisierung fehlgeschlagen")
            return
        while (c := self.list.get_first_child()) is not None:
            self.list.remove(c)
        for d in deps:
            row = Gtk.ListBoxRow(activatable=False, child=DepartureRow(d, show_remarks=True))
            self.list.append(row)
        self.list.set_visible(bool(deps))
        if deps:
            self.status.set_visible(False)
        else:
            self._show_status("emblem-ok-symbolic", "Keine Abfahrten",
                              f"In den nächsten {STOP_DURATION} Minuten fährt hier nichts ab.")
        self.title.set_subtitle(f"Aktualisiert {datetime.now().strftime('%H:%M:%S')}")

    def _show_status(self, icon, title, desc):
        self.list.set_visible(False)
        self.status.set_icon_name(icon)
        self.status.set_title(title)
        self.status.set_description(GLib.markup_escape_text(desc))
        self.status.set_visible(True)

    def tick(self, now):
        row = self.list.get_first_child()
        while row is not None:
            nxt = row.get_next_sibling()
            dep_row = row.get_child()
            if dep_row.is_gone(now):
                self.list.remove(row)
            else:
                dep_row.update(now)
            row = nxt


def _disruption_card(d):
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    card.add_css_class("card")
    card.add_css_class("stoer-card")
    head = Gtk.Box(spacing=10)
    icon = Gtk.Image(icon_name="dialog-warning-symbolic", valign=Gtk.Align.START)
    icon.add_css_class("dep-warn")
    head.append(icon)
    title = Gtk.Label(label=d.summary, wrap=True, xalign=0, hexpand=True)
    title.add_css_class("stoer-title")
    head.append(title)
    card.append(head)
    lines = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=12,
                        column_spacing=4, row_spacing=4)
    lines.add_css_class("stoer-lines")
    for name, product in d.lines:
        lines.append(Gtk.FlowBoxChild(child=line_badge(name, product), focusable=False))
    card.append(lines)
    if d.text:
        txt = Gtk.Label(label=d.text, wrap=True, xalign=0)
        card.append(txt)
    where = Gtk.Label(label=("Haltestelle: " if len(d.stops) == 1 else "Haltestellen: ") + ", ".join(d.stops),
                      wrap=True, xalign=0)
    where.add_css_class("dim-label")
    where.add_css_class("updated")
    card.append(where)
    return card
