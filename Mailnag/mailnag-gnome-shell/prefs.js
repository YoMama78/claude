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

import Adw from 'gi://Adw';
import Gio from 'gi://Gio';
import Gtk from 'gi://Gtk';

import {ExtensionPreferences, gettext as _} from 'resource:///org/gnome/Shell/Extensions/js/extensions/prefs.js';

const MAX_VISIBLE_MAILS_LIMIT = 20;

export default class MailnagPreferences extends ExtensionPreferences {
	fillPreferencesWindow(window) {
		const settings = this.getSettings();

		const page = new Adw.PreferencesPage();
		window.add(page);

		const group = new Adw.PreferencesGroup();
		page.add(group);

		// Maximum number of visible mails
		const spinRow = new Adw.SpinRow({
			title: _('Maximum number of visible mails'),
			adjustment: new Gtk.Adjustment({
				lower: 1,
				upper: MAX_VISIBLE_MAILS_LIMIT,
				step_increment: 1,
				page_increment: 5,
				value: settings.get_int('max-visible-mails')
			})
		});
		settings.bind('max-visible-mails', spinRow, 'value', Gio.SettingsBindFlags.DEFAULT);
		group.add(spinRow);

		// Boolean options
		const switches = [
			['remove-indicator',				_('Remove indicator icon if maillist is empty')],
			['group-by-account',				_('Group mails by account')],
			['show-avatars',					_('Show avatars')],
			['show-dates',						_('Show dates')],
			['show-mark-all-as-read-button',	_('Show Mark-All-As-Read button')],
			['show-check-for-mail-button',		_('Show Check-For-Mail button')],
			['show-settings-button',			_('Show Settings button')],
			['show-quit-button',				_('Show Quit button')]
		];

		for (const [key, title] of switches) {
			const row = new Adw.SwitchRow({ title });
			settings.bind(key, row, 'active', Gio.SettingsBindFlags.DEFAULT);
			group.add(row);
		}

		// Keep a reference to the settings object as long as the window lives.
		window._settings = settings;
	}
}
