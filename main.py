"""
Cross-platform launcher.

This repository currently has two frontends:
- Desktop: pygame client in `desktop_pygame.py`
- Mobile: Kivy client in `client_kivy/` (packaged with Buildozer/p4a)

Buildozer has historically packaged `main.py` as the Android entrypoint, so we
route to the mobile client when running under python-for-android.
"""
from __future__ import annotations

import os


def _is_android() -> bool:
    return "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ or os.environ.get("P4A_BOOTSTRAP")


def main() -> None:
    if _is_android():
        from main_mobile import main as mobile_main

        mobile_main()
        return

if __name__ == "__main__":
    main()

