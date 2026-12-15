import sys

if "--ziel" in sys.argv[1:]:
    # Ohne Fenster umwandeln (Kontextmenü in Nautilus, Terminal) – lädt kein GTK
    from .cli import main

    raise SystemExit(main(sys.argv[1:]))

from .main import main  # noqa: E402

raise SystemExit(main())
