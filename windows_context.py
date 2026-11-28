"""Register the optional Explorer command for the current Windows user."""

import ctypes
import sys
from pathlib import Path

from scanner import IMAGE_EXTENSIONS, VIDEO_EXTENSIONS


def configure_context_menu(install):
    import winreg

    launcher = f'"{sys.executable}"'
    if not getattr(sys, "frozen", False):
        launcher += f' "{Path(__file__).with_name("server.py")}"'

    for extension in sorted(IMAGE_EXTENSIONS | VIDEO_EXTENSIONS):
        key_path = rf"Software\Classes\SystemFileAssociations\{extension}\shell\SaveYourStorage"
        if install:
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as verb:
                winreg.SetValueEx(verb, "", 0, winreg.REG_SZ, "Comprimi con SaveYourStorage")
                winreg.SetValueEx(verb, "MultiSelectModel", 0, winreg.REG_SZ, "Single")
                with winreg.CreateKey(verb, "command") as command:
                    winreg.SetValueEx(command, "", 0, winreg.REG_SZ, f'{launcher} --open "%1"')
        else:
            for subkey in (key_path + r"\command", key_path):
                try:
                    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, subkey)
                except FileNotFoundError:
                    pass

    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0, None, None)
