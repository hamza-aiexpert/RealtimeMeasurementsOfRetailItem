"""The few things that need the operating system: folders, file dialogs and opening files."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PHOTO_TYPES = "*.jpg;*.jpeg;*.png;*.bmp;*.webp;*.tif;*.tiff"
VIDEO_TYPES = "*.mp4;*.avi;*.mov;*.mkv"


def output_folder() -> Path:
    documents = Path.home() / "Documents"
    if sys.platform == "win32":
        import ctypes

        # Asking Windows handles Documents folders that were moved to OneDrive or another drive.
        buffer = ctypes.create_unicode_buffer(260)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buffer) == 0:
            documents = Path(buffer.value)
    return documents / "Retail Measure"


def open_path(path: Path) -> bool:
    try:
        if sys.platform == "win32":
            os.startfile(path)
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(path)])
    except OSError:
        return False
    return True


def choose_media() -> str | None:
    """Show the system's file picker. Return None when the user cancels."""
    return _choose_windows() if sys.platform == "win32" else _choose_tk()


def _choose_windows() -> str | None:
    import ctypes
    from ctypes import wintypes

    class OpenFileName(ctypes.Structure):
        _fields_ = [
            ("lStructSize", wintypes.DWORD),
            ("hwndOwner", wintypes.HWND),
            ("hInstance", wintypes.HINSTANCE),
            ("lpstrFilter", wintypes.LPCWSTR),
            ("lpstrCustomFilter", wintypes.LPWSTR),
            ("nMaxCustFilter", wintypes.DWORD),
            ("nFilterIndex", wintypes.DWORD),
            ("lpstrFile", wintypes.LPWSTR),
            ("nMaxFile", wintypes.DWORD),
            ("lpstrFileTitle", wintypes.LPWSTR),
            ("nMaxFileTitle", wintypes.DWORD),
            ("lpstrInitialDir", wintypes.LPCWSTR),
            ("lpstrTitle", wintypes.LPCWSTR),
            ("Flags", wintypes.DWORD),
            ("nFileOffset", wintypes.WORD),
            ("nFileExtension", wintypes.WORD),
            ("lpstrDefExt", wintypes.LPCWSTR),
            ("lCustData", wintypes.LPARAM),
            ("lpfnHook", wintypes.LPVOID),
            ("lpTemplateName", wintypes.LPCWSTR),
            ("pvReserved", wintypes.LPVOID),
            ("dwReserved", wintypes.DWORD),
            ("FlagsEx", wintypes.DWORD),
        ]

    no_change_dir, hide_read_only = 0x8, 0x4
    file_must_exist, explorer = 0x1000, 0x80000
    chosen = ctypes.create_unicode_buffer(4096)
    request = OpenFileName()
    request.lStructSize = ctypes.sizeof(request)
    request.hwndOwner = ctypes.windll.user32.GetActiveWindow()
    types = f"{PHOTO_TYPES};{VIDEO_TYPES}"
    request.lpstrFilter = f"Photos and videos\0{types}\0All files\0*.*\0"
    request.lpstrFile = ctypes.cast(chosen, wintypes.LPWSTR)
    request.nMaxFile = len(chosen)
    request.lpstrTitle = "Choose a photo to measure"
    request.Flags = no_change_dir | hide_read_only | file_must_exist | explorer
    return chosen.value if ctypes.windll.comdlg32.GetOpenFileNameW(ctypes.byref(request)) else None


def _choose_tk() -> str | None:
    try:
        from tkinter import Tk, filedialog
    except ImportError:
        return None
    root = Tk()
    root.withdraw()
    try:
        return filedialog.askopenfilename(title="Choose a photo to measure") or None
    finally:
        root.destroy()
