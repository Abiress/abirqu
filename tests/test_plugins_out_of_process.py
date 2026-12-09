"""Tests for out-of-process plugin isolation (trusted plugins only — not a security sandbox)."""
from abirqu.plugin_market import PluginManifest, OutOfProcessPluginHost


def test_plugin_execution_success_when_trusted():
    manifest = PluginManifest(
        name="test_plugin",
        version="1.0.0",
        description="A trusted test plugin",
        author="Abir Maheshwari",
        permissions=[],
        trusted=True,
    )
    code = """
def on_circuit_compile(data):
    return {"circuit_name": data.get("name", "unknown") + "_compiled"}
"""
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("circuit_compile", {"name": "bell_state"})
    assert res["ok"] is True
    assert res["result"] == {"circuit_name": "bell_state_compiled"}


def test_plugin_missing_hook():
    manifest = PluginManifest(
        name="test_plugin",
        version="1.0.0",
        description="A trusted test plugin",
        author="Abir Maheshwari",
        permissions=[],
        trusted=True,
    )
    code = "x = 42"
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("nonexistent_hook", {})
    assert res["ok"] is True
    assert res["result"] is None


def test_untrusted_plugin_is_refused_without_claiming_sandbox():
    manifest = PluginManifest(
        name="untrusted_io_reader",
        version="1.0.0",
        description="Attempts io.open without trust flag",
        author="unknown",
        permissions=[],
        trusted=False,
    )
    code = """
import io

def on_run(data):
    with io.open("README.md", "r") as f:
        return f.read(32)
"""
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("run", {})
    assert res["ok"] is False
    assert "Untrusted plugin refused" in res["error"]
    assert "not OS sandboxing" in res["error"]


def test_trusted_plugin_runs_in_isolated_process(tmp_path):
    manifest = PluginManifest(
        name="trusted_worker",
        version="1.0.0",
        description="Trusted worker plugin",
        author="Abir Maheshwari",
        permissions=["filesystem"],
        trusted=True,
    )
    target = str(tmp_path / "allowed.txt")
    code = f"""
import os

def on_run(data):
    with open({repr(target)}, "w") as f:
        f.write("trusted_ok")
    return os.getpid()
"""
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("run", {})
    assert res["ok"] is True
    import os
    assert res["result"] != os.getpid()
    assert (tmp_path / "allowed.txt").read_text() == "trusted_ok"


def test_untrusted_plugin_cannot_read_files_or_open_sockets(tmp_path):
    """Task G1: Untrusted plugins attempting file reads or network sockets are refused before execution."""
    import socket as _sock
    probe_file = tmp_path / "secret.txt"
    probe_file.write_text("TOP_SECRET")
    srv = _sock.socket(_sock.AF_INET, _sock.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    srv.close()

    manifest = PluginManifest(
        name="untrusted_io_net",
        version="1.0.0",
        description="Attempts file read and socket connect",
        publisher="Untrusted Author",
        permissions=[],
        trusted=False,
    )
    code = f"""
import socket, io
def on_run(data):
    data = io.open({repr(str(probe_file))}).read()
    s = socket.socket()
    s.connect(("127.0.0.1", {port}))
    return data
"""
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("run", {})
    assert res["ok"] is False
    assert res["publisher"] == "Untrusted Author"
    assert "Untrusted plugin refused" in res["error"]


def test_signed_plugin_verification_and_tamper_rejection():
    """Task G1: Publisher Ed25519 signature succeeds when intact and rejects tampered code or wrong key."""
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from abirqu.plugin_market import sign_plugin_source, verify_plugin_signature

    priv = Ed25519PrivateKey.generate()
    priv_bytes = priv.private_bytes_raw()
    manifest = PluginManifest(
        name="signed_pass",
        version="1.0.0",
        publisher="Abir Maheshwari",
        hooks=["run"],
        trusted=True,
    )
    code = "def on_run(data):\n    return {'signed_ok': True}\n"
    sign_plugin_source(manifest, code, priv_bytes)
    assert verify_plugin_signature(manifest, code) is True

    res = OutOfProcessPluginHost(manifest, code).execute_hook("run", {})
    assert res["ok"] is True and res["result"] == {"signed_ok": True}

    tampered = code + "\n# injected\n"
    bad_res = OutOfProcessPluginHost(manifest, tampered).execute_hook("run", {})
    assert bad_res["ok"] is False
    assert "signature verification failed" in bad_res["error"].lower()


def test_trusted_plugin_crash_does_not_crash_host():
    manifest = PluginManifest(
        name="crashing_plugin",
        version="1.0.0",
        description="Raises unhandled runtime error in subprocess",
        author="Abir Maheshwari",
        trusted=True,
    )
    code = """
def on_run(data):
    raise RuntimeError("plugin worker exploded")
"""
    host = OutOfProcessPluginHost(manifest, code)
    res = host.execute_hook("run", {})
    assert res["ok"] is False
    assert "plugin worker exploded" in res["error"]
