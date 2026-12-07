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
