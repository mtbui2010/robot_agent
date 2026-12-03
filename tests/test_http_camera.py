"""An `http` client connection with `is_camera: true` is a camera: the dashboard lists it as one and
/ws/camera/<id> sends the `rgb` of the JSON the server answers. Without `is_camera` nothing changes."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from robot_agent.api import camera as camera_api
from robot_agent.core.device_manager import DeviceManager

# The suite refuses all TCP (conftest `_no_network`); these are the real functions, saved at import time.
_REAL_CREATE_CONNECTION = socket.create_connection
_REAL_CONNECT = socket.socket.connect
FAKE_RGB = "ZmFrZS1qcGVn"  # base64 text the fake server returns as the picture


class _CameraHandler(BaseHTTPRequestHandler):
    def do_POST(self):  # answers like a scene server: JSON with a base64 picture
        body = json.dumps({"rgb": FAKE_RGB, "width": 4, "height": 2}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST  # the client probes with GET when it connects

    def log_message(self, *args):  # keep test output quiet
        pass


@pytest.fixture
def fake_server(monkeypatch):
    # Allow loopback for this test only: the fake camera server below is on 127.0.0.1.
    monkeypatch.setattr(socket, "create_connection", _REAL_CREATE_CONNECTION)
    monkeypatch.setattr(socket.socket, "connect", _REAL_CONNECT)
    server = HTTPServer(("127.0.0.1", 0), _CameraHandler)  # port 0 = a free temporary port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/camera/head_cam"
    server.shutdown()


@pytest.fixture
def dm(tmp_path):
    return DeviceManager(tmp_path)


def _add_http(dm, url, **extra):
    cid, error = dm.add_connect("http", "cam", {"url": url, "method": "POST", **extra})
    assert error == ""
    return cid


def test_http_with_is_camera_is_listed_as_camera(dm, fake_server):
    cid = _add_http(dm, fake_server, is_camera=True)
    assert dm.get_connect(cid).is_camera is True
    assert dm._to_dict(dm.get_connect(cid))["is_camera"] is True


def test_http_without_is_camera_is_not_a_camera(dm, fake_server):
    cid = _add_http(dm, fake_server)  # the old behaviour: no is_camera, no camera
    assert dm.get_connect(cid).is_camera is False


def test_http_server_side_connection_stays_not_a_camera(dm):
    cid, error = dm.add_connect("http", "srv", {"is_client": False, "port": 0, "is_camera": True})
    assert error == ""
    assert dm.get_connect(cid).is_camera is False  # a server has no picture to fetch


def _camera_client(monkeypatch, dm):
    monkeypatch.setattr(camera_api, "current", lambda: type("S", (), {"dm": dm})())
    app = FastAPI()
    app.include_router(camera_api.router)
    return TestClient(app)


def test_ws_camera_sends_rgb_from_the_server_json(monkeypatch, dm, fake_server):
    cid = _add_http(dm, fake_server, is_camera=True)
    with _camera_client(monkeypatch, dm) as client:
        with client.websocket_connect(f"/ws/camera/{cid}") as ws:
            ws.send_text(json.dumps({"capture": True}))  # on-demand camera: one picture per request
            assert ws.receive_json()["rgb"] == FAKE_RGB


def test_ws_camera_refuses_http_without_is_camera(monkeypatch, dm, fake_server):
    cid = _add_http(dm, fake_server)
    with _camera_client(monkeypatch, dm) as client:
        with client.websocket_connect(f"/ws/camera/{cid}") as ws:
            assert ws.receive_json() == {"error": "Not a camera client"}


def test_ws_camera_with_stream_hz_sends_pictures_nobody_asked_for(monkeypatch, dm, fake_server):
    cid = _add_http(dm, fake_server, is_camera=True, stream_hz=20)  # live view without ROS
    with _camera_client(monkeypatch, dm) as client:
        with client.websocket_connect(f"/ws/camera/{cid}") as ws:
            assert [ws.receive_json()["rgb"] for _ in range(3)] == [FAKE_RGB] * 3
