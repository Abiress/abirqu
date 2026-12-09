"""Task F3: Verify telemetry is strictly off by default with zero network traffic and sanitizes sensitive fields."""

import socket
import urllib.request

from abirqu.telemetry import TelemetryClient, sanitize_telemetry_event


def test_telemetry_off_by_default_makes_zero_network_calls(monkeypatch):
    def _fail_network(*args, **kwargs):
        raise AssertionError("Unexpected network activity while telemetry is disabled by default")

    monkeypatch.setattr(socket, "socket", _fail_network)
    monkeypatch.setattr(urllib.request, "urlopen", _fail_network)
    monkeypatch.delenv("ABIRQU_TELEMETRY_OPT_IN", raising=False)

    sent = []
    client = TelemetryClient(transport=sent.append)
    assert client.enabled is False
    assert client.record_event("app_start", metadata={"circuit": "h 0;", "secret_key": "topsecret"}) is None
    assert client.record_crash(RuntimeError("boom"), feature_category="simulator") is None
    assert sent == []


def test_telemetry_opt_in_strips_circuits_keys_and_secrets():
    sent = []
    client = TelemetryClient(enabled=True, transport=sent.append)
    payload = client.record_event(
        "circuit_run",
        sdk_version="1.3.0",
        metadata={
            "feature_category": "simulator",
            "circuit": "OPENQASM 2.0; qreg q[2];",
            "qasm": "h q[0];",
            "secret_key": "0xdeadbeef",
            "token": "sk-1234",
            "path": "/home/user/secret.qasm",
        },
    )
    assert payload is not None and len(sent) == 1
    assert payload["feature_category"] == "simulator"
    for forbidden in ("circuit", "qasm", "secret_key", "token", "path"):
        assert forbidden not in payload

    san = sanitize_telemetry_event("crash", "1.3.0", {"error_type": "ValueError", "api_key": "abc"})
    assert "api_key" not in san and san["error_type"] == "ValueError"
