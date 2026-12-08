"""
Universal Provider Contract Test Suite
Phase 3 Acceptance: Every provider adapter passes the same contract test suite against a mock server.
Verifies OS keychain credential storage, token masking, connection testing, queue & cost estimation,
explicit confirmation gate for real/paid hardware, persistent job history, and hardware evidence labeling.
"""
import json
import os
import time
import pytest
from abirqu import Circuit
from abirqu.gui.server import QuantumServer
from abirqu.hardware.cloud_manager import CloudManager, CloudProvider, ProviderStatus
from abirqu.hardware.keychain import KeychainCredentialStore, mask_secret


ALL_PROVIDERS = [
    CloudProvider.IBM_QUANTUM,
    CloudProvider.IONQ,
    CloudProvider.RIGETTI,
    CloudProvider.QUANTINUUM,
    CloudProvider.AWS_BRAKET,
    CloudProvider.AZURE_QUANTUM,
    CloudProvider.GOOGLE_QUANTUM,
    CloudProvider.PASQAL,
    CloudProvider.OQC,
    CloudProvider.QUERA,
]


@pytest.mark.parametrize("provider", ALL_PROVIDERS)
def test_provider_credential_and_connection_contract(provider, monkeypatch):
    """Documented probe providers verify auth against official URLs and reject invalid tokens;
    undocumented providers return not_verified WITHOUT sending credentials over the network.
    """
    import requests
    cm = CloudManager()
    cm.add_credentials(provider, api_key="garbage", token="garbage", project_id="crn:v1:bluemix:public:quantum-computing:us-east:a/test::")
    assert provider in cm.credentials

    documented_rest = {
        CloudProvider.IBM_QUANTUM,
        CloudProvider.IONQ,
        CloudProvider.RIGETTI,
        CloudProvider.PASQAL,
    }
    sent_calls = []

    def _fake_401(url, *a, **kw):
        sent_calls.append(("GET", url, kw.get("headers", {})))
        class _R:
            status_code = 401
        return _R()

    def _fake_post_400(url, *a, **kw):
        sent_calls.append(("POST", url, kw.get("data", {})))
        class _R:
            status_code = 400
        return _R()

    monkeypatch.setattr(requests, "get", _fake_401)
    monkeypatch.setattr(requests, "post", _fake_post_400)

    assert cm.connect(provider) is False
    if provider in documented_rest:
        assert cm.get_status(provider) == ProviderStatus.AUTH_FAILED
        assert len(sent_calls) == 1
        url_called = sent_calls[0][1]
        assert "quantum-computing.ibm.com" not in url_called  # Classic sunset host removed
    else:
        assert cm.get_status(provider) == ProviderStatus.NOT_VERIFIED
        assert len(sent_calls) == 0, f"Undocumented provider {provider.value} must NEVER send tokens!"

    # Simulate verified HTTP 200 for documented providers
    class _FakeIAM200:
        status_code = 200
        def json(self):
            return {"access_token": "iam_tok_ok"}

    class _FakeGet200:
        status_code = 200

    monkeypatch.setattr(requests, "post", lambda *a, **k: _FakeIAM200())
    monkeypatch.setattr(requests, "get", lambda *a, **k: _FakeGet200())
    if provider in documented_rest:
        assert cm.connect(provider) is True
        assert cm.get_status(provider) == ProviderStatus.CONNECTED
    else:
        assert cm.connect(provider) is False
        assert cm.get_status(provider) == ProviderStatus.NOT_VERIFIED


@pytest.mark.parametrize("provider", ALL_PROVIDERS)
def test_provider_server_keychain_and_connection_contract(provider, tmp_path):
    """Server provider handlers store masked credentials without leaking secrets and never fake verified connections."""
    db_file = str(tmp_path / "jobs.db")
    server = QuantumServer(jobs_db_path=db_file)
    secret_val = f"sk-secret-mock-{provider.value}-9876"

    save_resp = server.handle_request({
        "action": "provider_save_credential",
        "provider": provider.value,
        "secret": secret_val,
    })
    assert save_resp["status"] == "ok"
    assert save_resp["data"]["saved"] is True
    assert secret_val not in json.dumps(save_resp)
    assert save_resp["data"]["masked_secret"].endswith("9876")

    list_resp = server.handle_request({"action": "provider_list"})
    assert list_resp["status"] == "ok"
    assert secret_val not in json.dumps(list_resp)
    matched = [p for p in list_resp["data"]["providers"] if p["provider"] == provider.value]
    assert len(matched) == 1 and matched[0]["has_credentials"] is True

    test_resp = server.handle_request({
        "action": "provider_test_connection",
        "provider": provider.value,
    })
    assert test_resp["status"] == "ok"
    assert test_resp["data"]["connected"] is False
    assert test_resp["data"]["verified"] is False
    assert test_resp["data"]["status"] in ("auth_failed", "not_verified")
    assert secret_val not in json.dumps(test_resp)

    del_resp = server.handle_request({
        "action": "provider_delete_credential",
        "provider": provider.value,
    })
    assert del_resp["status"] == "ok"
    assert del_resp["data"]["deleted"] is True


def test_keychain_masking_and_ephemeral_fallback():
    assert mask_secret("abcdef1234").endswith("1234")
    assert "abcdef" not in mask_secret("abcdef1234")
    store = KeychainCredentialStore()
    store._backend_name = "memory_ephemeral"
    backend = store.set_secret("ibm_quantum", "my-super-secret-xyz9")
    assert backend == "memory_ephemeral"
    assert store.get_secret("ibm_quantum") == "my-super-secret-xyz9"
    assert store.get_masked_secret("ibm_quantum").endswith("xyz9")
    assert store.delete_secret("ibm_quantum") is True
    assert store.has_secret("ibm_quantum") is False


def test_provider_hardware_evidence_registry_compliance():
    """Verify that only providers with committed evidence files are labeled as verified on hardware."""
    evidence_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "hardware_evidence")
    assert os.path.isdir(evidence_dir), "docs/hardware_evidence must exist"

    evidence_files = [f for f in os.listdir(evidence_dir) if f.endswith(".json")]
    for ef in evidence_files:
        with open(os.path.join(evidence_dir, ef)) as fh:
            data = json.load(fh)
            assert "job_id" in data and data["job_id"], f"Evidence {ef} missing job_id"
            assert "timestamp" in data and data["timestamp"], f"Evidence {ef} missing timestamp"
            assert "backend" in data and data["backend"], f"Evidence {ef} missing backend"

    server = QuantumServer()
    hw = server.get_hardware()
    assert len(hw) >= 10
    for item in hw:
        if item["type"] == "real":
            assert "queue_length" in item
            if not evidence_files:
                assert item["verified_on_hardware"] is False
                assert item["verification_label"] == "untested on hardware"


def test_cost_estimation_and_confirmation_gate(tmp_path):
    """Real/paid hardware execution must estimate costs and refuse without explicit confirmation."""
    db_file = str(tmp_path / "jobs.db")
    server = QuantumServer(jobs_db_path=db_file)
    circuit = {"num_qubits": 2, "gates": [{"name": "H", "qubits": [0]}, {"name": "CNOT", "qubits": [0, 1]}]}

    est_resp = server.handle_request({
        "action": "estimate_job_cost",
        "circuit": circuit,
        "backend": "ionq_aria",
        "shots": 500,
    })
    assert est_resp["status"] == "ok"
    assert est_resp["data"]["requires_confirmation"] is True
    assert est_resp["data"]["total_cost"] == pytest.approx(5.0)  # 500 * 0.01

    # Refused for direct live hardware execution when simulate_locally=False
    blocked = server.handle_request({
        "action": "execute",
        "circuit": circuit,
        "backend": "ionq_aria",
        "shots": 500,
    })
    assert blocked["status"] == "error"
    assert "LIVE_HARDWARE_UNAVAILABLE" in blocked["error"]

    # Refused without explicit confirmation even with simulate_locally=True
    unconfirmed = server.handle_request({
        "action": "execute",
        "circuit": circuit,
        "backend": "ionq_aria",
        "shots": 500,
        "simulate_locally": True,
    })
    assert unconfirmed["status"] == "error"
    assert "CONFIRMATION_REQUIRED" in unconfirmed["error"]

    # Succeeds as clearly labeled local simulation once confirmed + simulate_locally=True
    confirmed = server.handle_request({
        "action": "execute",
        "circuit": circuit,
        "backend": "ionq_aria",
        "shots": 500,
        "confirmed": True,
        "simulate_locally": True,
    })
    assert confirmed["status"] == "ok"
    assert confirmed["data"]["execution_mode"] == "local_simulation"
    assert confirmed["data"]["requested_backend"] == "ionq_aria"
    job_id = confirmed["data"]["job_id"]
    time.sleep(0.25)
    res = server.handle_request({"action": "result", "job_id": job_id})
    assert res["status"] == "ok"
    assert res["data"]["execution_mode"] == "local_simulation"
    assert res["data"]["is_hardware_result"] is False
    assert "LOCAL SIMULATION" in res["data"]["notice"]

    # Persistent history available in a brand new server instance backed by the same DB
    server2 = QuantumServer(jobs_db_path=db_file)
    listed = server2.handle_request({"action": "list_jobs"})
    assert listed["status"] == "ok"
    assert any(j["job_id"] == job_id for j in listed["data"]["jobs"])


def test_mock_backend_circuit_execution_contract():
    """Verify that execution against mock/simulated providers completes and returns valid count distributions."""
    from abirqu.backend import FastBackend
    backend = FastBackend()
    c = Circuit(2, "contract_test")
    c.h(0)
    c.cx(0, 1)

    result = backend.run_circuit(c, shots=500)
    assert result is not None
    assert result.get("success") is True
    counts = result.get("counts", {})
    assert "00" in counts or "11" in counts
