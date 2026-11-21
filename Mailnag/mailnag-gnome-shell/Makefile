CC = valac $(foreach w,$(CFLAGS) $(LDFLAGS),-X $(w))
LIBS = folks
UUID = mailnag@pulb.github.com
DOMAIN = mailnag-gnome-shell
FILES = aggregate-avatars.vala
DATA = extension.js indicator.js utils.js prefs.js opts.js stylesheet.css metadata.json
DATADIR = share/gnome-shell/extensions/$(UUID)
SCHEMAS = schemas/org.gnome.shell.extensions.mailnag.gschema.xml
SCHEMASDIR = share/glib-2.0/schemas
PROGRAMS = aggregate-avatars

# Translations (gettext). Add a language by creating po/<lang>.po
# (e.g. `msginit -l fr -i po/$(DOMAIN).pot -o po/fr.po`) and listing it in po/LINGUAS.
PODIR = po
LINGUAS = $(shell cat $(PODIR)/LINGUAS)
MOFILES = $(foreach l,$(LINGUAS),locale/$(l)/LC_MESSAGES/$(DOMAIN).mo)

prefix = /usr

$(PROGRAMS): $(FILES)
	$(CC) --pkg $(LIBS) $(FILES)


locale/%/LC_MESSAGES/$(DOMAIN).mo: $(PODIR)/%.po
	mkdir --parents $(dir $@)
	msgfmt --check --output-file=$@ $<


.PHONY: locale
locale: $(MOFILES)


# Regenerate the translation template from the sources listed in po/POTFILES.in.
.PHONY: pot
pot:
	xgettext --from-code=UTF-8 --keyword=_ --add-comments \
		--package-name=$(DOMAIN) \
		--msgid-bugs-address=https://github.com/pulb/mailnag-gnome-shell/issues \
		--files-from=$(PODIR)/POTFILES.in --output=$(PODIR)/$(DOMAIN).pot


# Merge the current template into the existing translations.
.PHONY: update-po
update-po: pot
	for l in $(LINGUAS); do \
		msgmerge --update --backup=none $(PODIR)/$$l.po $(PODIR)/$(DOMAIN).pot; \
	done


.PHONY: install
install: $(PROGRAMS) $(DATA) $(SCHEMAS) $(MOFILES)
	test -d $(prefix)/bin || mkdir --parents $(prefix)/bin
	for p in $(PROGRAMS); do \
		install -m 0755 $$p $(prefix)/bin; \
	done

	test -d $(prefix)/$(DATADIR) || mkdir --parents $(prefix)/$(DATADIR)
	for d in $(DATA); do \
		install -m 0644 $$d $(prefix)/$(DATADIR); \
	done

	test -d $(prefix)/$(SCHEMASDIR) || mkdir --parents $(prefix)/$(SCHEMASDIR)
	for d in $(SCHEMAS); do \
		install -m 0644 $$d $(prefix)/$(SCHEMASDIR); \
	done

	for l in $(LINGUAS); do \
		mkdir --parents $(prefix)/share/locale/$$l/LC_MESSAGES; \
		install -m 0644 locale/$$l/LC_MESSAGES/$(DOMAIN).mo $(prefix)/share/locale/$$l/LC_MESSAGES; \
	done


install-local: $(PROGRAMS) $(DATA) $(SCHEMAS) $(MOFILES)
	test -d ~/.local/$(DATADIR) || mkdir --parents ~/.local/$(DATADIR)

	for p in $(PROGRAMS); do \
		install -m 0755 $$p ~/.local/$(DATADIR); \
	done

	for d in $(DATA); do \
		install -m 0644 $$d ~/.local/$(DATADIR); \
	done

	test -d ~/.local/$(DATADIR)/schemas || mkdir --parents ~/.local/$(DATADIR)/schemas
	for d in $(SCHEMAS); do \
		install -m 0644 $$d ~/.local/$(DATADIR)/schemas; \
	done

	glib-compile-schemas ~/.local/$(DATADIR)/schemas

	for l in $(LINGUAS); do \
		mkdir --parents ~/.local/$(DATADIR)/locale/$$l/LC_MESSAGES; \
		install -m 0644 locale/$$l/LC_MESSAGES/$(DOMAIN).mo ~/.local/$(DATADIR)/locale/$$l/LC_MESSAGES; \
	done


.PHONY: clean
clean:
	rm -f $(PROGRAMS)
	rm -rf locale
