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


def test_supported_providers_end_to_end_bell(monkeypatch):
    """Task B4: One end-to-end Bell circuit submit + query + fetch_result run per Supported provider."""
    import sys
    import types
    import numpy as np
    from abirqu.backend import JobStatus
    from abirqu.backends.aws import AWSBraketBackend, AWSBraketCredentials
    from abirqu.backends.azure import AzureQuantumBackend, AzureQuantumCredentials
    from abirqu.backends.google import GoogleQuantumBackend
    from abirqu.backends.ibm import IBMQuantumBackend, IBMQuantumCredentials
    from abirqu.backends.ionq import IonQBackend, IonQCredentials

    bell = Circuit(2, "b4_bell")
    bell.h(0)
    bell.cx(0, 1)

    # 1. Google Quantum (live Cirq simulator when installed, otherwise mocked cirq.Simulator)
    try:
        import cirq  # noqa: F401
        g_backend = GoogleQuantumBackend(processor_id=None)
        g_handle = g_backend.submit(bell, shots=200)
        g_res = g_handle.result()
    except (ImportError, RuntimeError):
        fake_cirq = types.ModuleType("cirq")
        fake_cirq.Simulator = lambda: types.SimpleNamespace(
            run=lambda cq, repetitions=200: types.SimpleNamespace(
                measurements={"result": np.array([[0, 0]] * (repetitions // 2) + [[1, 1]] * (repetitions // 2))}
            )
        )
        monkeypatch.setitem(sys.modules, "cirq", fake_cirq)
        monkeypatch.setattr("abirqu.converters.to_cirq", lambda c, add_measurement=True: (c, None))
        g_backend = GoogleQuantumBackend(processor_id=None)
        g_handle = g_backend.submit(bell, shots=200)
        g_res = g_handle.result()
    assert g_res["success"] is True
    assert set(g_res["counts"].keys()).issubset({"00", "11"})

    # 2. IonQ (documented REST API v0.3 mocked end-to-end)
    ionq_backend = IonQBackend(credentials=IonQCredentials(api_key="ionq-mock"), target="simulator")

    def _mock_ionq_request(method, url, **kwargs):
        if method == "POST" and url.endswith("/jobs"):
            return {"id": "ionq-job-1", "status": "ready"}
        if method == "GET" and url.endswith("/jobs/ionq-job-1"):
            return {"id": "ionq-job-1", "status": "completed", "qubits": 2, "data": {"histogram": {"0": 0.5, "3": 0.5}}}
        raise AssertionError(f"Unexpected IonQ request: {method} {url}")

    monkeypatch.setattr(ionq_backend, "_request", _mock_ionq_request)
    ionq_handle = ionq_backend.submit(bell, shots=200)
    assert ionq_backend.query_job(ionq_handle.job_id) == JobStatus.COMPLETED
    ionq_res = ionq_backend.fetch_result(ionq_handle.job_id)
    assert ionq_res["success"] is True
    assert set(ionq_res["counts"].keys()) == {"00", "11"}

    # 3. IBM Quantum (mocked qiskit + qiskit_ibm_runtime SamplerV2 end-to-end)
    class _FakePubResult:
        data = types.SimpleNamespace(meas=types.SimpleNamespace(get_counts=lambda: {"00": 102, "11": 98}))

    class _FakeIBMJob:
        def job_id(self):
            return "ibm-job-1"

        def status(self):
            return "DONE"

        def result(self):
            return [_FakePubResult()]

    class _FakeRuntimeService:
        def __init__(self, **kw):
            pass

        @staticmethod
        def save_account(**kw):
            pass

        def backend(self, name):
            return types.SimpleNamespace(name=name)

        def job(self, job_id):
            return _FakeIBMJob()

    fake_qiskit = types.ModuleType("qiskit")
    fake_qiskit.transpile = lambda qc, *a, **kw: qc
    fake_ibm_runtime = types.ModuleType("qiskit_ibm_runtime")
    fake_ibm_runtime.QiskitRuntimeService = _FakeRuntimeService
    fake_ibm_runtime.SamplerV2 = lambda mode=None: types.SimpleNamespace(run=lambda tqcs, shots=1024: _FakeIBMJob())
    monkeypatch.setitem(sys.modules, "qiskit", fake_qiskit)
    monkeypatch.setitem(sys.modules, "qiskit_ibm_runtime", fake_ibm_runtime)
    monkeypatch.setattr("abirqu.converters.to_qiskit", lambda c: c)
    ibm_backend = IBMQuantumBackend(credentials=IBMQuantumCredentials(api_token="ibm-mock"))
    ibm_handle = ibm_backend.submit(bell, shots=200)
    assert ibm_backend.query_job(ibm_handle.job_id) == JobStatus.COMPLETED
    ibm_res = ibm_backend.fetch_result(ibm_handle.job_id)
    assert ibm_res["success"] is True and set(ibm_res["counts"].keys()) == {"00", "11"}

    # 4. AWS Braket (mocked amazon-braket-sdk AwsDevice/AwsQuantumTask end-to-end)
    class _FakeBraketTask:
        def __init__(self, task_arn="arn:aws:braket:us-east-1:000:quantum-task/1"):
            self.id = task_arn

        def state(self):
            return "COMPLETED"

        def result(self):
            return types.SimpleNamespace(measurement_counts={"00": 100, "11": 100})

    fake_braket = types.ModuleType("braket")
    fake_braket_aws = types.ModuleType("braket.aws")
    fake_braket_aws.AwsDevice = lambda arn: types.SimpleNamespace(run=lambda bc, **kw: _FakeBraketTask())
    fake_braket_aws.AwsQuantumTask = _FakeBraketTask
    monkeypatch.setitem(sys.modules, "braket", fake_braket)
    monkeypatch.setitem(sys.modules, "braket.aws", fake_braket_aws)
    monkeypatch.setattr("abirqu.converters.to_braket", lambda c: c)
    aws_backend = AWSBraketBackend(credentials=AWSBraketCredentials(aws_access_key_id="k", aws_secret_access_key="s"))
    aws_handle = aws_backend.submit(bell, shots=200)
    assert aws_backend.query_job(aws_handle.job_id) == JobStatus.COMPLETED
    aws_res = aws_backend.fetch_result(aws_handle.job_id)
    assert aws_res["success"] is True and set(aws_res["counts"].keys()) == {"00", "11"}

    # 5. Azure Quantum (mocked azure-quantum Workspace + Qiskit bridge end-to-end)
    class _FakeQkCircuit:
        def __init__(self, n):
            pass

        def h(self, q):
            pass

        def cx(self, c, t):
            pass

    fake_qiskit.QuantumCircuit = _FakeQkCircuit
    fake_azure_job = types.SimpleNamespace(
        id="az-job-1",
        details=types.SimpleNamespace(status="Succeeded"),
        get_results=lambda: {"histogram": {"00": 101, "11": 99}},
    )
    fake_az = types.ModuleType("azure")
    fake_az_q = types.ModuleType("azure.quantum")
    fake_az_q.Workspace = lambda **kw: types.SimpleNamespace(
        get_targets=lambda provider_id=None: types.SimpleNamespace(submit=lambda tqc, **k: fake_azure_job),
        get_job=lambda jid: fake_azure_job,
    )
    monkeypatch.setitem(sys.modules, "azure", fake_az)
    monkeypatch.setitem(sys.modules, "azure.quantum", fake_az_q)
    az_backend = AzureQuantumBackend(
        credentials=AzureQuantumCredentials(subscription_id="sub", resource_group="rg", workspace_name="ws")
    )
    az_handle = az_backend.submit(bell, shots=200)
    assert az_backend.query_job(az_handle.job_id) == JobStatus.COMPLETED
    az_res = az_backend.fetch_result(az_handle.job_id)
    assert az_res["success"] is True and set(az_res["counts"].keys()) == {"00", "11"}


def test_provider_support_doc_lists_all_12_truthfully():
    """Task B4: docs/PROVIDER_SUPPORT.md documents Supported vs Planned for all 12 provider adapters."""
    doc_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "PROVIDER_SUPPORT.md")
    with open(doc_path, encoding="utf-8") as fh:
        content = fh.read()
    for mod in ["google", "ionq", "ibm", "aws", "azure", "rigetti", "pasqal", "quantinuum", "dwave", "oqc", "quera", "spinq"]:
        assert f"abirqu.backends.{mod}" in content
    assert "**0 providers** are currently verified on physical quantum hardware" in content
    assert "### Supported Adapters (5" in content
    assert "### Planned Adapters (7" in content
