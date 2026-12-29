import sys

from .cli import main

if len(sys.argv) == 1:  # `python -m kitsmith` alone prints the API reference
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    from .reference import reference

    print(reference(), end="")
    raise SystemExit(0)
raise SystemExit(main())
