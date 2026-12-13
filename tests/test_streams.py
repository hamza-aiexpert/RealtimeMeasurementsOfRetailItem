import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np
import pytest

from retail_measure import streams
from retail_measure.media import NO_VIDEO, UNREACHABLE, FrameSource

PHONE = "192.168.1.5:8080"


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        (f"https://{PHONE}", f"https://{PHONE}"),
        (f"  HTTP://{PHONE}/ ", f"http://{PHONE}/"),
        (f'"http://{PHONE}"', f"http://{PHONE}"),
        (PHONE, f"http://{PHONE}"),
        ("192.168.1.5", f"http://{PHONE}"),
        ("http://192.168.1.5", "http://192.168.1.5"),
        ("192.168.1.5/live", "http://192.168.1.5/live"),
        ("http://[broken", "http://[broken"),
    ],
)
def test_normalize_address(typed, expected):
    assert streams.normalize_address(typed) == expected


@pytest.mark.parametrize("page", ["", "/", "/index.html", "/browserfs.html"])
@pytest.mark.parametrize("scheme", ["http", "https"])
def test_web_page_leads_to_video(scheme, page):
    assert streams.candidates(f"{scheme}://{PHONE}{page}")[0] == f"{scheme}://{PHONE}/video"


def test_snapshot_leads_to_video():
    assert streams.candidates(f"http://{PHONE}/shot.jpg") == [f"http://{PHONE}/video"]


def test_rtsp_root_leads_to_video():
    assert streams.candidates(f"rtsp://{PHONE}")[0] == f"rtsp://{PHONE}/h264_ulaw.sdp"


def test_login_is_kept():
    assert streams.candidates(f"http://me:pw@{PHONE}")[0] == f"http://me:pw@{PHONE}/video"


@pytest.mark.parametrize("url", [f"http://{PHONE}/video", f"http://{PHONE}/live", f"http://{PHONE}/?a=1"])
def test_specific_address_is_left_alone(url):
    assert streams.candidates(url) == [url]


@pytest.mark.parametrize("text", [PHONE, "192.168.1.5", f"https://{PHONE}", "localhost:8080"])
def test_recognizes_addresses(text):
    assert streams.is_address(text)


@pytest.mark.parametrize("text", ["0", "photo.jpg", r"C:\videos\clip.mp4", "/home/me/clip.mp4"])
def test_recognizes_non_addresses(text):
    assert not streams.is_address(text)


@pytest.fixture
def serve():
    """A stand-in for a phone app: a web page at the root and, optionally, MJPEG at /video."""
    servers = []

    def start(with_video=True):
        jpeg = cv2.imencode(".jpg", np.full((120, 160, 3), 128, np.uint8))[1].tobytes()

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                try:
                    self.send_response(200)
                    if with_video and self.path == "/video":
                        self.send_header("Content-Type", "multipart/x-mixed-replace;boundary=frame")
                        self.end_headers()
                        for _ in range(300):
                            self.wfile.write(
                                b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n"
                                % len(jpeg)
                            )
                            self.wfile.write(jpeg + b"\r\n")
                            time.sleep(0.01)
                    else:
                        self.send_header("Content-Type", "text/html")
                        self.end_headers()
                        self.wfile.write(b"<html><body>Camera control page</body></html>")
                except OSError:
                    pass  # the client hung up

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.daemon_threads = True
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f"127.0.0.1:{server.server_port}"

    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def wait(source):
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        count, frame, error = source.latest()
        if count or error:
            return frame, error
        time.sleep(0.02)
    pytest.fail("The stream did not respond in time.")


@pytest.mark.parametrize("typed", ["http://{}", "http://{}/", "{}", "http://{}/shot.jpg"])
def test_connects_from_the_address_the_phone_shows(serve, typed):
    source = FrameSource(typed.format(serve())).start()
    frame, error = wait(source)
    source.stop()
    source.join(5)
    assert error is None
    assert frame.shape == (120, 160, 3)


def test_reports_a_server_without_video(serve):
    source = FrameSource(f"http://{serve(with_video=False)}").start()
    assert wait(source)[1]
    assert source.problem == NO_VIDEO


@pytest.mark.parametrize("url", ["http://127.0.0.1:9", "http://[broken", "http://127.0.0.1:99999"])
def test_reports_an_unreachable_phone(url):
    source = FrameSource(url).start()
    assert wait(source)[1]
    assert source.problem == UNREACHABLE
