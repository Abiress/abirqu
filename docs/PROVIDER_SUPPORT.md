# AbirQu Provider Support Status

Only providers with a **documented, tested end-to-end `submit` + `result` path** (tested via a free local simulator or mocked official SDK/REST API contract test in [`tests/test_provider_contracts.py`](../tests/test_provider_contracts.py)) are marked **Supported**. All other provider modules remain **Planned**.

**Physical Hardware Evidence (`docs/hardware_evidence/`):** **0 providers** are currently verified on physical quantum hardware. Every cloud provider below is **untested on physical hardware**.

---

## Native Local Simulators

| Engine | Module | Status | Notes |
|---|---|---|---|
| **AbirQu FastBackend / NumPy / Clifford / MPS / TTN / Monte Carlo** | `abirqu.backend`, `abirqu.simulator` | **Supported** | Pure-Python/NumPy local simulators; zero external dependencies (`tests/test_analytic_benchmarks.py`, `tests/test_hybrid_simulator.py`) |

---

## Quantum Hardware Provider Adapters (12 Modules)

### Supported Adapters (5 — Simulator or Mock-Contract Verified; Untested on Physical Hardware)

| Provider | Module | Tier Tested | Endpoint / SDK Path | Physical Hardware Status | Test Reference |
|---|---|---|---|---|---|
| **Google Quantum** | `abirqu.backends.google.GoogleQuantumBackend` | Local free simulator (`cirq.Simulator`) | `cirq.Simulator` (Bell state parity verified live without credentials); `cirq_google` QPU untested | **Untested on hardware** | `tests/test_provider_contracts.py::test_supported_providers_end_to_end_bell` |
| **IonQ** | `abirqu.backends.ionq.IonQBackend` | Mocked REST API v0.3 (`simulator` target) | `https://api.ionq.co/v0.3/jobs`, `https://api.ionq.co/v0.3/backends` (`submit`, `query_job`, `fetch_result`, `cancel_job`) | **Untested on hardware** | `tests/test_provider_contracts.py::test_supported_providers_end_to_end_bell` |
| **IBM Quantum** | `abirqu.backends.ibm.IBMQuantumBackend` | Mocked Cloud IQP REST & `qiskit-ibm-runtime` (`SamplerV2`) | `https://iam.cloud.ibm.com/identity/token`, `https://quantum.cloud.ibm.com/api/v1/backends`, `SamplerV2` (`submit`, `query_job`, `IBMJobManager`) | **Untested on hardware** | `tests/test_provider_contracts.py::test_supported_providers_end_to_end_bell` |
| **AWS Braket** | `abirqu.backends.aws.AWSBraketBackend` | Mocked `amazon-braket-sdk` (`sv1` ARN default) | `AwsDevice.run()`, `AwsQuantumTask.state()`, `AwsQuantumTask.result()` | **Untested on hardware** | `tests/test_provider_contracts.py::test_supported_providers_end_to_end_bell` |
| **Azure Quantum** | `abirqu.backends.azure.AzureQuantumBackend` | Mocked `azure-quantum` (`ionq.simulator` default) | `Workspace.get_targets().submit()`, `job.get_results()`, `Workspace.get_job()` | **Untested on hardware** | `tests/test_provider_contracts.py::test_supported_providers_end_to_end_bell` |

### Planned Adapters (7 — Unverified Endpoints, Commercial-Only Access, or Incomplete Result Path)

| Provider | Module | Status | Reason Marked Planned |
|---|---|---|---|
| **Rigetti** | `abirqu.backends.rigetti.RigettiBackend` | **Planned** | Credential probe uses `https://api.qcs.rigetti.com/v1/reservations`, while job submit targets `https://qcs.rigetti.com/v1/jobs` (returns HTTP 501); `pyquil` QVM not installed in CI |
| **Pasqal** | `abirqu.backends.pasqal.PasqalBackend` | **Planned** | Probe endpoint documented at `https://apis.pasqal.cloud/core-fast/api/v1/devices`, while adapter credentials default to `https://api.cloud.pasqal.com` and require optional `pulser` SDK |
| **Quantinuum** | `abirqu.backends.quantinuum.QuantinuumBackend` | **Planned** | `query_job()` returns `JobStatus.UNKNOWN`, `fetch_result()` is not implemented, and execution requires commercial `pytket-quantinuum` access |
| **D-Wave** | `abirqu.backends.dwave.DWaveBackend` | **Planned** | Lacks async cloud `submit()` / `fetch_result()` path (`QuantumBackend` sync wrapper only), circuit mapping is heuristic QUBO approximation, and `dwave-ocean-sdk` is optional |
| **OQC** | `abirqu.backends.oqc.OQCBackend` | **Planned** | `https://job-server.cloud.oqc.co/jobs` returns HTTP 502 / undocumented API; `CloudManager` marks status `not_verified` without transmitting credentials |
| **QuEra** | `abirqu.backends.quera.QuEraBackend` | **Planned** | Requires `boto3` Braket analog task schema without verified local simulator; `CloudManager` marks status `not_verified` without transmitting credentials |
| **SpinQ** | `abirqu.backends.spinq.SpinQBackend` | **Planned** | `https://cloud.spinq.cn` REST API is undocumented without public OpenAPI docs and is not registered in `CloudProvider` |
