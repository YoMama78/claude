import Clutter from 'gi://Clutter';
import Gio from 'gi://Gio';
import GLib from 'gi://GLib';
import Shell from 'gi://Shell';
import Soup from 'gi://Soup?version=3.0';
import St from 'gi://St';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';
import * as PanelMenu from 'resource:///org/gnome/shell/ui/panelMenu.js';
import * as PopupMenu from 'resource:///org/gnome/shell/ui/popupMenu.js';

import {WINDOWS, remaining, resetText} from './limits.js';

// Nicht offiziell dokumentiert; dieselbe Abfrage, die hinter /usage in Claude Code steckt.
const USAGE_URL = 'https://api.anthropic.com/api/oauth/usage';
const INTERVAL_S = 300;
const MIN_GAP_MS = 60_000;
const BAR_WIDTH = 260;
const DESKTOP_APP = 'com.anthropic.Claude.desktop';

Gio._promisify(Gio.File.prototype, 'load_contents_async');
Gio._promisify(Soup.Session.prototype, 'send_and_read_async');

export default class ClaudeLimitsExtension extends Extension {
    enable() {
        this._cancellable = new Gio.Cancellable();
        this._session = new Soup.Session({timeout: 15});
        this._data = null;
        this._left = null;
        this._lastTry = 0;

        this._button = new PanelMenu.Button(0.5, 'Claude-Limits');
        const panel = new St.BoxLayout({style_class: 'cl-panel'});
        const icon = new St.Icon({
            gicon: Gio.FileIcon.new(this.dir.get_child('icons').get_child('claude-symbolic.svg')),
            style_class: 'system-status-icon cl-icon',
            reactive: true,
        });
        // Eigene Geste: Sie kommt der des Knopfs zuvor, damit beim Klick aufs Symbol kein Menü aufgeht.
        const click = new Clutter.ClickGesture();
        click.set_recognize_on_press(true);
        click.connect('recognize', () => this._openApp());
        icon.add_action(click);
        panel.add_child(icon);
        this._ring = new St.DrawingArea({style_class: 'cl-ring', y_align: Clutter.ActorAlign.CENTER});
        this._ring.connect('repaint', area => this._drawRing(area));
        panel.add_child(this._ring);
        this._button.add_child(panel);

        this._rows = WINDOWS.map(([key, title]) => this._addRow(key, title));
        this._button.menu.addMenuItem(new PopupMenu.PopupSeparatorMenuItem());
        this._status = new PopupMenu.PopupMenuItem('Wird geladen …', {activate: false, hover: false, can_focus: false});
        this._button.menu.addMenuItem(this._status);
        this._button.menu.connect('open-state-changed', (_menu, open) => {
            if (open) {
                this._render();
                this._refresh();
            }
        });
        Main.panel.addToStatusArea(this.uuid, this._button);

        this._timer = GLib.timeout_add_seconds(GLib.PRIORITY_DEFAULT, INTERVAL_S, () => {
            this._refresh();
            return GLib.SOURCE_CONTINUE;
        });
        this._refresh();
    }

    disable() {
        this._cancellable.cancel();
        GLib.source_remove(this._timer);
        this._session.abort();
        this._button.destroy();
        this._cancellable = this._session = this._button = this._data = null;
        this._ring = this._left = this._rows = this._status = this._timer = null;
    }

    _openApp() {
        const app = Shell.AppSystem.get_default().lookup_app(DESKTOP_APP);
        if (app)
            app.activate();
        else
            Main.notify('Claude-Limits', 'Claude Desktop ist nicht installiert.');
    }

    /** Restkontingent als Tortenring in der Textfarbe der Leiste; ohne Wert ein Strich. */
    _drawRing(area) {
        const cr = area.get_context();
        const [w, h] = area.get_surface_size();
        const line = w / 6;
        const r = (Math.min(w, h) - line) / 2;
        const color = area.get_theme_node().get_foreground_color();
        cr.translate(w / 2, h / 2);
        cr.setLineWidth(line);
        cr.setSourceColor(color);
        cr.pushGroup();
        cr.arc(0, 0, r, 0, 2 * Math.PI);
        cr.stroke();
        cr.popGroupToSource();
        cr.paintWithAlpha(0.3);
        cr.setSourceColor(color);
        if (this._left === null) {
            cr.moveTo(-r / 2, 0);
            cr.lineTo(r / 2, 0);
        } else if (this._left > 0) {
            cr.arc(0, 0, r, -Math.PI / 2, -Math.PI / 2 + 2 * Math.PI * this._left / 100);
        }
        cr.stroke();
        cr.$dispose();
    }

    _addRow(key, title) {
        const item = new PopupMenu.PopupBaseMenuItem({activate: false, hover: false, can_focus: false});
        const box = new St.BoxLayout({orientation: Clutter.Orientation.VERTICAL, style_class: 'cl-row'});
        const head = new St.BoxLayout();
        const value = new St.Label({text: '—', style_class: 'cl-value'});
        head.add_child(new St.Label({text: title, x_expand: true}));
        head.add_child(value);
        const track = new St.BoxLayout({style_class: 'cl-track', width: BAR_WIDTH});
        const fill = new St.Widget({style_class: 'cl-fill', width: 0});
        track.add_child(fill);
        const caption = new St.Label({style_class: 'cl-caption'});
        box.add_child(head);
        box.add_child(track);
        box.add_child(caption);
        item.add_child(box);
        this._button.menu.addMenuItem(item);
        return {key, value, fill, caption};
    }

    async _token() {
        // Nur lesen: Erneuern und Zurückschreiben bleibt Claude Code überlassen.
        const path = GLib.build_filenamev([GLib.get_home_dir(), '.claude', '.credentials.json']);
        let oauth;
        try {
            const [bytes] = await Gio.File.new_for_path(path).load_contents_async(this._cancellable);
            oauth = JSON.parse(new TextDecoder().decode(bytes)).claudeAiOauth;
        } catch {
            oauth = null;
        }
        if (!oauth?.accessToken)
            throw new Error('Nicht angemeldet. Bitte in Claude Code anmelden.');
        if (oauth.expiresAt && oauth.expiresAt < Date.now())
            throw new Error('Anmeldung abgelaufen. Claude Code kurz benutzen.');
        return oauth.accessToken;
    }

    async _fetch() {
        const token = await this._token();
        const msg = Soup.Message.new('GET', USAGE_URL);
        msg.request_headers.append('Authorization', `Bearer ${token}`);
        msg.request_headers.append('anthropic-beta', 'oauth-2025-04-20');
        const bytes = await this._session.send_and_read_async(msg, GLib.PRIORITY_DEFAULT, this._cancellable);
        if (msg.status_code !== 200)
            throw new Error(`Abfrage fehlgeschlagen (HTTP ${msg.status_code}).`);
        return JSON.parse(new TextDecoder().decode(bytes.get_data()));
    }

    async _refresh() {
        if (Date.now() - this._lastTry < MIN_GAP_MS)
            return;
        this._lastTry = Date.now();
        const cancellable = this._cancellable;
        let data, error;
        try {
            data = await this._fetch();
        } catch (e) {
            error = e.message;
        }
        // Inzwischen abgeschaltet: nichts mehr anfassen.
        if (cancellable.is_cancelled())
            return;
        if (data) {
            this._data = data;
            this._stamp = GLib.DateTime.new_now_local().format('%H:%M');
        }
        this._error = error;
        this._render();
    }

    _render() {
        for (const {key, value, fill, caption} of this._rows) {
            const win = this._data?.[key];
            const left = remaining(win);
            value.text = left === null ? '—' : `${left} % frei`;
            fill.width = BAR_WIDTH * (left ?? 0) / 100;
            fill.style_class = left !== null && left <= 10 ? 'cl-fill cl-low'
                : left !== null && left <= 25 ? 'cl-fill cl-warn' : 'cl-fill';
            caption.text = resetText(win?.resets_at);
        }
        const five = remaining(this._data?.five_hour);
        // Bei einem Fehler keine alten Zahlen in der Leiste als aktuell ausgeben.
        this._left = this._error ? null : five;
        this._ring.queue_repaint();
        // Der Ring allein sagt einem Bildschirmleser nichts.
        this._button.accessible_name = this._left === null ? 'Claude-Limits: unbekannt' : `Claude-Limits: ${this._left} % frei`;
        this._status.label.text = this._error ?? `Stand: ${this._stamp} Uhr`;
    }
}
