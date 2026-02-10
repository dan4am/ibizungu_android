"""
Android/iOS entrypoint.

Buildozer/python-for-android expects a single entrypoint script. Keep the mobile
client separate from the desktop pygame `main.py`.
"""

from __future__ import annotations

import traceback

from client_kivy.main import IbizunguKivyApp


def main() -> None:
    IbizunguKivyApp().run()


if __name__ == "__main__":
    try:
        print("Starting Ibizungu mobile entrypoint...", flush=True)
        main()
    except Exception:
        traceback.print_exc()
        raise
