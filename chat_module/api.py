"""Compatibility wrapper that forwards to the request sizing API.

This keeps older entrypoints (`python -m chat_module.api`) usable while
consolidating implementation in `sizer_core.api`.
"""

from __future__ import annotations

from sizer_core.api.app import create_app as create_app  # re-export
from sizer_core.api.__main__ import main as _main


def main() -> None:
    _main()


if __name__ == "__main__":
    main()
