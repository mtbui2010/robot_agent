"""An AI server that is down or lacks its model is a WARNING on save, not a refusal: the connection is saved, the
response carries `warning`, and only a wrong configuration (the user typed something invalid) still comes back as `error`."""

import sys
import types

import pytest

from robot_agent.core.device_manager import DeviceManager
from robot_agent.connect import llm as llm_pkg


@pytest.fixture
def dm(tmp_path):
    return DeviceManager(tmp_path)


def _ollama_without_model(monkeypatch, exc):
    """init_llm_client fails the way Ollama does when the model is not pulled (or the server is down)."""
    def boom(cfg):
        raise exc
    monkeypatch.setattr(llm_pkg, "init_llm_client", boom)


def test_llm_model_not_found_is_saved_with_a_warning(dm, monkeypatch):
    _ollama_without_model(monkeypatch, RuntimeError("model 'qwen3-vl:8b-instruct' not found (status code: 404)"))
    cid, error = dm.add_connect("llm", "ollama", {"name": "llama", "model": "qwen3-vl:8b-instruct"})
    assert error == ""                                           # not a refusal
    assert dm.get_connect(cid) is not None                       # saved
    assert "not found" in dm.save_warning(cid, error)            # shown to the operator


def test_llm_unknown_backend_is_still_an_error(dm, monkeypatch):
    _ollama_without_model(monkeypatch, ValueError("Unknown LLM backend: 'x'"))
    _, error = dm.add_connect("llm", "x", {"name": "x"})
    assert "Unknown LLM backend" in error                        # a typo in the config is refused as before


def test_visionserve_down_is_saved_with_a_warning(dm, monkeypatch):
    fake = types.ModuleType("visionserve")

    class VisionServeError(Exception):
        pass

    class Client:
        def __init__(self, url):
            pass

        def health(self):
            raise VisionServeError("connection refused")

    fake.Client, fake.VisionServeError = Client, VisionServeError
    monkeypatch.setitem(sys.modules, "visionserve", fake)
    cid, error = dm.add_connect("visionserve", "vs", {"url": "http://localhost:11435"})
    assert error == ""
    assert "connection refused" in dm.save_warning(cid, error)


def test_stt_without_answer_is_saved_with_a_warning(dm, monkeypatch):
    from robot_agent.connect import stt

    class Silent:                                                # a Whisper server that does not answer /health
        def __init__(self, **kw):
            pass

        def ping(self):
            return False

    monkeypatch.setattr(stt, "WhisperClient", Silent)
    cid, error = dm.add_connect("stt", "whisper", {"url": "http://whisper.invalid:8000"})
    assert error == ""
    assert "no answer" in dm.save_warning(cid, error)


def test_no_warning_when_the_save_failed_or_the_server_is_fine(dm):
    assert dm.save_warning("missing", "") == ""                  # unknown id
    assert dm.save_warning("whatever", "bad config") == ""       # an error is reported as error, not twice
