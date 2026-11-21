/* Mailnag - GNOME-Shell extension frontend
*
* Copyright 2013 - 2021 Patrick Ulbrich <zulu99@gmx.net>
*
* This program is free software; you can redistribute it and/or modify
* it under the terms of the GNU General Public License as published by
* the Free Software Foundation; either version 2 of the License, or
* (at your option) any later version.
*
* This program is distributed in the hope that it will be useful,
* but WITHOUT ANY WARRANTY; without even the implied warranty of
* MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
* GNU General Public License for more details.
*
* You should have received a copy of the GNU General Public License
* along with this program; if not, write to the Free Software
* Foundation, Inc., 51 Franklin Street, Fifth Floor, Boston,
* MA 02110-1301, USA.
*/

import Gio from 'gi://Gio';
import GLib from 'gi://GLib';

import {Extension} from 'resource:///org/gnome/shell/extensions/extension.js';
import * as Main from 'resource:///org/gnome/shell/ui/main.js';

import {MailnagIndicator} from './indicator.js';
import * as Opts from './opts.js';

Gio._promisify(Gio.Subprocess.prototype, 'communicate_utf8_async', 'communicate_utf8_finish');

const AVATAR_ICON_SIZE = 38;

const SHOW_AVATARS_KEY					= 'show-avatars';
const MAX_VISIBLE_MAILS_KEY				= 'max-visible-mails';
const SHOW_DATES_KEY					= 'show-dates';
const SHOW_MARK_ALL_AS_READ_BUTTON_KEY	= 'show-mark-all-as-read-button';
const SHOW_CHECK_FOR_MAIL_BUTTON_KEY	= 'show-check-for-mail-button';
const SHOW_SETTINGS_BUTTON_KEY			= 'show-settings-button';
const SHOW_QUIT_BUTTON_KEY				= 'show-quit-button';
const GROUP_BY_ACCOUNT_KEY				= 'group-by-account';
const REMOVE_INDICATOR_KEY				= 'remove-indicator';

const KeyActionMap = new Map([
	[ SHOW_MARK_ALL_AS_READ_BUTTON_KEY,	Opts.ACTION_FLAGS.MARK_ALL_AS_READ ],
	[ SHOW_CHECK_FOR_MAIL_BUTTON_KEY,	Opts.ACTION_FLAGS.CHECK_FOR_MAIL ],
	[ SHOW_SETTINGS_BUTTON_KEY,			Opts.ACTION_FLAGS.SETTINGS ],
	[ SHOW_QUIT_BUTTON_KEY,				Opts.ACTION_FLAGS.QUIT ]
]);

const MailnagIface =
'<node>\
	<interface name="mailnag.MailnagService">\
		<method name="GetMails">\
			<arg type="aa{sv}" direction="out" />\
		</method>\
		<method name="GetMailCount">\
			<arg type="u" direction="out" />\
		</method>\
		<method name="Shutdown" />\
		<method name="CheckForMails" />\
		<method name="MarkMailAsRead">\
			<arg type="s" direction="in" />\
		</method>\
		<signal name="MailsAdded">\
			<arg type="aa{sv}" />\
			<arg type="aa{sv}" />\
		</signal>\
		<signal name="MailsRemoved">\
			<arg type="aa{sv}" />\
		</signal>\
	</interface>\
</node>';

const MailnagDbus = Gio.DBusProxy.makeProxyWrapper(MailnagIface);

class MailnagFrontend {
	constructor(options) {

		this._mails = [];
		this._opts = options;
		this._indicator = null;
		this._proxy = null;
		this._disposed = false;
		this._onMailsAddedId = -1;
		this._onMailsRemovedId = -1;

		const proxy_ready_cb = (proxy, error) => {
			if (error) {
				console.error(`Mailnag: failed to create the DBus proxy: ${error.message}`);
				return;
			}

			// The extension may have been disposed while the proxy was created asynchronously.
			if (this._disposed)
				return;

			this._proxy = proxy;
			this._onMailsAddedId = this._proxy.connectSignal('MailsAdded', this._onMailsAdded.bind(this));
			this._onMailsRemovedId = this._proxy.connectSignal('MailsRemoved', this._onMailsRemoved.bind(this));

			// TODO : what if Mailnag sends a MailsAdded signal here or after GetMailsRemote()
			// (should happen *extremely* rarely)?
			// Is it possible to prevent the extension from notifying twice?

			// Mailnag possibly fired a 'MailsAdded' signal before this extension was started,
			// so check if Mailnag fetched mails already and pull them manually.
			this._proxy.GetMailsRemote(([mails], error) => {
					if (this._disposed)
						return;

					if (!error) {
						if ((mails.length > 0) || !this._opts.removeIndicator) {
							this._handle_new_mails(mails, mails);
						}
					}
				});
		};

		new MailnagDbus(Gio.DBus.session,
			'mailnag.MailnagService', '/mailnag/MailnagService', proxy_ready_cb);
	}

	_onMailsAdded(proxy, sender, [new_mails, all_mails]) {
		this._handle_new_mails(new_mails, all_mails);
	}

	_onMailsRemoved(proxy, sender, [remaining_mails]) {
		// TODO : not only support removal of *all* mails
		if (remaining_mails.length == 0) {
			this._mails = [];

			if (this._indicator != null) {
				if ((this._mails.length == 0) && this._opts.removeIndicator) {
					this._destroyIndicator();
				} else {
					this._indicator.setMails(this._mails);
				}
			}
		}
	}

	_handle_new_mails(new_mails, all_mails) {
		this._mails = all_mails;

		if (this._indicator == null) {
			this._createIndicator();
		} else {
			this._indicator.setMails(all_mails);
		}
	}

	_createIndicator() {
		this._indicator = new MailnagIndicator(this._opts, this);
		this._indicator.setMails(this._mails);
		Main.panel.addToStatusArea('mailnag-indicator', this._indicator, 0);
	}

	_destroyIndicator() {
		if (this._indicator != null) {
			this._indicator.destroy();
			this._indicator = null;
		}
	}

	markMailAsRead(mail_id) {
		// Find the mail object with the specified mail_id
		let idx = -1;
		for (let i = 0; i < this._mails.length; i++) {
			let [id, size] = this._mails[i]['id'].get_string();
			if (id == mail_id) {
				idx = i;
				break;
			}
		}

		// There is no mail object with the specified mail_id -> return
		if (idx == -1)
			return;

		// Remove mail from local mail list
		this._mails.splice(idx, 1);

		// Notify the Mailnag daemon to mark the mail as read
		if (this._proxy != null) {
			this._proxy.MarkMailAsReadRemote(mail_id, (result, error) => {
				if (error) {
					console.error("Mailnag: markMailAsReadRemote() failed.");
				}
			});
		}

		// Update Panel Indicator
		if ((this._mails.length == 0) && this._opts.removeIndicator) {
			this._destroyIndicator();
		} else {
			if (this._indicator != null)
				this._indicator.setMails(this._mails);
		}
	}

	markAllMailsAsRead() {
		// TODO: add a markAllMailsAsRead() method to the DBus interface
		for (let i = 0; i < this._mails.length; i++) {
			let [id, size] = this._mails[i]['id'].get_string();

			// Notify the Mailnag daemon to mark the mail as read
			if (this._proxy != null) {
				this._proxy.MarkMailAsReadRemote(id, (result, error) => {
					if (error) {
						console.error("Mailnag: markMailAsReadRemote() failed.");
					}
				});
			}
		}

		this._mails = [];

		if (this._opts.removeIndicator) {
			this._destroyIndicator();
		} else {
			if (this._indicator != null)
				this._indicator.setMails(this._mails);
		}
	}

	checkForMails() {
		if (this._proxy == null)
			return;

		this._proxy.CheckForMailsRemote((result, error) => {
			if (error) {
				console.error("Mailnag: checkForMailsRemote() failed.");
			}
		});
	}

	shutdown() {
		if (this._proxy == null)
			return;

		this._proxy.ShutdownRemote((result, error) => {
			if (error) {
				console.error("Mailnag: shutdownRemote() failed.");
			}
		});
	}

	dispose() {
		this._disposed = true;

		if (this._proxy != null) {
			if (this._onMailsAddedId > -1) {
				this._proxy.disconnectSignal(this._onMailsAddedId);
				this._onMailsAddedId = -1;
			}

			if (this._onMailsRemovedId > -1) {
				this._proxy.disconnectSignal(this._onMailsRemovedId);
				this._onMailsRemovedId = -1;
			}
		}

		this._destroyIndicator();
	}
}

export default class MailnagShellExtension extends Extension {
	constructor(metadata) {
		super(metadata);
		
		// Incremented whenever pending async work becomes obsolete
		// (daemon vanished / reappeared, extension disabled).
		// Never reset, so stale callbacks can't match a newer generation.
		this._generation = 0;
		
		this._resetState();
	}
	
	_resetState() {
		this._ext = null;
		this._watchId = -1;
		this._settings = null;
		this._settingsChangedId = -1;
		this._cancellable = null;
		this._cachedAvatars = null;
		this._reloadInProgress = false;
	}
	
	// Runs the 'aggregate-avatars' helper and returns a Promise
	// that resolves to a { email: avatar file } map (empty on failure).
	async _aggregateAvatars() {
		const aggregator = 'aggregate-avatars';
		const avatars = {};

		// First look for the helper in $PATH (system wide installation),
		// then in the extension directory (local installation).
		const candidates = [
			[ aggregator ],
			[ GLib.build_filenamev([ this.path, aggregator ]) ]
		];

		for (const argv of candidates) {
			let stdout = null;

			try {
				const proc = Gio.Subprocess.new(argv,
					Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE);
				[stdout] = await proc.communicate_utf8_async(null, this._cancellable);
			} catch (ex) {
				if (ex.matches && ex.matches(Gio.IOErrorEnum, Gio.IOErrorEnum.CANCELLED))
					return avatars;

				// Helper not found / failed to spawn -> try next location.
				continue;
			}

			const line = (stdout || '').split('\n')[0].trim();

			if (line.length > 0) {
				const lst = line.split(';');
				for (let i = 0; i + 1 < lst.length; i += 2) {
					const email = lst[i].toLowerCase();
					const avatarFile = lst[i + 1];
					avatars[email] = avatarFile;
				}
			}

			return avatars;
		}

		console.error(`Mailnag: failed to spawn '${aggregator}'`);
		return avatars;
	}

	async _loadAvatars() {
		const avatars = await this._aggregateAvatars();
		this._cachedAvatars = avatars;
		return avatars;
	}

	_createExt(avatars) {
		const s = this._settings;
		const opts = new Opts.Options();

		opts.maxVisibleMails 		= s.get_int(MAX_VISIBLE_MAILS_KEY);
		opts.showDates				= s.get_boolean(SHOW_DATES_KEY);
		opts.groupMailsByAccount	= s.get_boolean(GROUP_BY_ACCOUNT_KEY);
		opts.removeIndicator		= s.get_boolean(REMOVE_INDICATOR_KEY);
		opts.avatars				= avatars;
		opts.avatarSize				= AVATAR_ICON_SIZE;
		opts.menuActions			= Opts.ACTION_FLAGS.NONE;
		opts.openExtensionSettings	= () => this.openPreferences();

		for (let [k, v] of KeyActionMap) {
			if (s.get_boolean(k))
				opts.menuActions |= v;
		}

		return new MailnagFrontend(opts);
	}

	_disposeExt() {
		if (this._ext != null) {
			this._ext.dispose();
			this._ext = null;
		}
	}

	// Restarts the frontend if settings have been changed, e.g. via prefs.js
	_onSettingsChanged(key) {
		if ((this._ext == null) || this._reloadInProgress)
			return;

		this._disposeExt();

		const generation = ++this._generation;
		const showAvatars = this._settings.get_boolean(SHOW_AVATARS_KEY);

		if ((this._cachedAvatars == null) && (key == SHOW_AVATARS_KEY) && showAvatars) {
			this._reloadInProgress = true;
			this._loadAvatars().then((avatars) => {
					if (generation != this._generation)
						return;

					this._ext = this._createExt(avatars);
				}).catch((ex) => {
					console.error(`Mailnag: failed to reload the extension: ${ex}`);
				}).finally(() => {
					if (generation == this._generation)
						this._reloadInProgress = false;
				});
		} else {
			this._ext = this._createExt(showAvatars ? this._cachedAvatars : {});
		}
	}

	// The Mailnag daemon is running -> create the frontend.
	_onMailnagAppeared() {
		this._disposeExt();

		const generation = ++this._generation;

		if (this._settings.get_boolean(SHOW_AVATARS_KEY)) {
			this._loadAvatars().then((avatars) => {
					if (generation != this._generation)
						return;

					this._ext = this._createExt(avatars);
				}).catch((ex) => {
					console.error(`Mailnag: failed to create the extension: ${ex}`);
				});
		} else {
			this._ext = this._createExt({});
		}
	}

	// The Mailnag daemon is gone -> remove the frontend.
	_onMailnagVanished() {
		this._generation++;
		this._reloadInProgress = false;
		this._disposeExt();
	}

	enable() {
		this._resetState();

		this._settings = this.getSettings();
		this._cancellable = new Gio.Cancellable();

		this._settingsChangedId = this._settings.connect('changed',
			(settings, key) => this._onSettingsChanged(key));

		// Register dbus watch handlers - create the extension
		// if the Mailnag daemon is running / remove it if the daemon is gone.
		this._watchId = Gio.DBus.session.watch_name('mailnag.MailnagService',
			Gio.BusNameWatcherFlags.NONE,
			() => this._onMailnagAppeared(),
			() => this._onMailnagVanished());
	}

	disable() {
		// Invalidate pending async work (avatar aggregation).
		this._generation++;

		if (this._cancellable != null) {
			this._cancellable.cancel();
			this._cancellable = null;
		}

		if (this._watchId > -1) {
			Gio.DBus.session.unwatch_name(this._watchId);
			this._watchId = -1;
		}

		if (this._settings != null) {
			if (this._settingsChangedId > -1)
				this._settings.disconnect(this._settingsChangedId);

			this._settings = null;
		}

		this._disposeExt();
		this._resetState();
	}
}
