"""Work out where the video is from the address a phone camera app displays."""

from __future__ import annotations

import re
import socket
from urllib.parse import urlsplit, urlunsplit

PHONE_PORT = 8080  # the default of IP Webcam and most similar apps
DEFAULT_PORTS = {"http": 80, "https": 443, "rtsp": 554}

# Phone apps show the address of their web page. The video is on another path.
_WEB_PAGES = {"", "/", "/index.html", "/browser.html", "/browserfs.html", "/js.html", "/jsfs.html"}
_SNAPSHOTS = {"/shot.jpg", "/photo.jpg", "/photoaf.jpg"}
_VIDEO_PATH = {"http": "/video", "https": "/video", "rtsp": "/h264_ulaw.sdp"}

_BARE_ADDRESS = re.compile(r"^(?:[^/@\s]+@)?(?:\d{1,3}(?:\.\d{1,3}){3}|localhost)(?::\d+)?(?:/.*)?$")


def is_address(text: str) -> bool:
    text = text.strip()
    return "://" in text or bool(_BARE_ADDRESS.match(text))


def normalize_address(text: str) -> str:
    """Tidy up what a person typed, such as ``192.168.1.5`` or ``HTTP://192.168.1.5:8080``."""
    text = text.strip().strip("\"'<>").strip()
    typed_scheme = "://" in text
    try:
        parts = urlsplit(text if typed_scheme else f"http://{text}")
        netloc = parts.netloc
        if not typed_scheme and parts.hostname and parts.port is None and parts.path in _WEB_PAGES:
            netloc += f":{PHONE_PORT}"
    except ValueError:
        return text  # left for the connection attempt to report
    return urlunsplit(parts._replace(netloc=netloc))


def candidates(url: str) -> list[str]:
    """The addresses to try for video, most likely first."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return [url]
    video = _VIDEO_PATH.get(parts.scheme)
    path = parts.path.lower()
    if not video or parts.query or path not in _WEB_PAGES | _SNAPSHOTS:
        return [url]
    stream = urlunsplit(parts._replace(path=video, fragment=""))
    # Some apps do stream from the root, so the address as typed is the fallback.
    return [stream] if path in _SNAPSHOTS else [stream, url]


def can_connect(url: str, timeout: float = 4.0) -> bool:
    """Whether anything answers there. This fails in seconds, where OpenCV can take a minute."""
    try:
        parts = urlsplit(url)
        if parts.scheme not in DEFAULT_PORTS:
            return True  # a protocol we cannot check, so let OpenCV try
        if not parts.hostname:
            return False
        with socket.create_connection((parts.hostname, parts.port or DEFAULT_PORTS[parts.scheme]), timeout):
            return True
    except (OSError, ValueError):
        return False
