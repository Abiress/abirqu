"""
AbirQu Backend Server
Copyright 2026 Abir Maheshwari

REST + WebSocket server for the quantum IDE.
Handles circuit compilation, job execution, and real-time streaming.
"""
import json
import os
import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

try:
    import numpy as np
except ImportError:
    np = None


class JobStatus(Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class QuantumJob:
    job_id: str
    circuit: Any
    backend: str
    shots: int
    simulator: str = "statevector"
    seed: Optional[int] = None
    execution_mode: str = "simulator"
    requested_backend: Optional[str] = None
    status: JobStatus = JobStatus.PENDING
    result: Optional[Dict] = None
    created_at: float = field(default_factory=time.time)
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    error: Optional[str] = None
    progress: float = 0.0

    def to_dict(self) -> Dict:
        return {
            'job_id': self.job_id,
            'backend': self.backend,
            'simulator': self.simulator,
            'seed': self.seed,
            'execution_mode': self.execution_mode,
            'requested_backend': self.requested_backend,
            'shots': self.shots,
            'status': self.status.value,
            'result': self.result,
            'created_at': self.created_at,
            'started_at': self.started_at,
            'completed_at': self.completed_at,
            'error': self.error,
            'progress': self.progress,
        }


class QuantumServer:
    """REST + WebSocket backend server for the quantum IDE."""

    def __init__(self, host: str = 'localhost', port: int = 8765, jobs_db_path: Optional[str] = None):
        self.host = host
        self.port = port
        self.jobs: Dict[str, QuantumJob] = {}
        self.hardware_registry: Dict[str, Dict] = {}
        self._handlers: Dict[str, Callable] = {}
        self._ws_clients: List[Any] = []
        self._running = False
        self._lock = threading.Lock()
        self._event_log: List[Dict] = []
        self._circuit_cache: Dict[str, Any] = {}
        self._callbacks: Dict[str, List[Callable]] = {
            'job_update': [],
            'hardware_update': [],
            'circuit_update': [],
        }

        from abirqu.hardware.cloud_manager import CloudManager
        from abirqu.hardware.keychain import KeychainCredentialStore
        from abirqu.quantum_os.cost import CostEstimator
        from abirqu.quantum_os.queue import JobQueue

        self.cloud_manager = CloudManager()
        self.keychain = KeychainCredentialStore()
        self.cost_estimator = CostEstimator()
        self._job_queue: Optional[JobQueue] = None
        try:
            db_target = jobs_db_path or os.path.expanduser("~/.abirqu/ide_jobs.db")
            self._job_queue = JobQueue(db_path=db_target)
        except Exception:
            self._job_queue = None

        self._register_default_handlers()
        self._register_default_hardware()

    def _register_default_handlers(self):
        self._handlers['compile'] = self._handle_compile
        self._handlers['execute'] = self._handle_execute
        self._handlers['cancel'] = self._handle_cancel
        self._handlers['status'] = self._handle_status
        self._handlers['result'] = self._handle_result
        self._handlers['hardware'] = self._handlers.get('hardware', self._handle_hardware)
        self._handlers['list_jobs'] = self._handle_list_jobs
        self._handlers['step_circuit'] = self._handle_step_circuit
        self._handlers['simulate_noise_lab'] = self._handle_simulate_noise_lab
        self._handlers['analyze_circuit'] = self._handle_analyze_circuit
        self._handlers['provider_list'] = self._handle_provider_list
        self._handlers['provider_save_credential'] = self._handle_provider_save_credential
        self._handlers['provider_delete_credential'] = self._handle_provider_delete_credential
        self._handlers['provider_test_connection'] = self._handle_provider_test_connection
        self._handlers['estimate_job_cost'] = self._handle_estimate_job_cost
        self._handlers['list_tutorials'] = self._handle_list_tutorials
        self._handlers['get_tutorial'] = self._handle_get_tutorial
        self._handlers['run_tutorial_cell'] = self._handle_run_tutorial_cell
        self._handlers['check_tutorial_answer'] = self._handle_check_tutorial_answer
        self._handlers['generate_library_circuit'] = self._handle_generate_library_circuit
        self._handlers['nl2q_generate'] = self._handle_nl2q_generate
        self._handlers['run_variational_workbench'] = self._handle_run_variational_workbench

    def _load_verified_hardware_ids(self) -> set:
        """Scan docs/hardware_evidence/*.json for valid job_id + timestamp evidence files."""
        verified = set()
        repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        evidence_dir = os.path.join(repo_root, "docs", "hardware_evidence")
        if not os.path.isdir(evidence_dir):
            return verified
        for fname in os.listdir(evidence_dir):
            if not fname.endswith(".json"):
                continue
            try:
                with open(os.path.join(evidence_dir, fname), "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if data.get("job_id") and data.get("timestamp") and data.get("backend"):
                    verified.add(str(data["backend"]).lower())
                    if data.get("provider"):
                        verified.add(str(data["provider"]).lower())
            except Exception:
                continue
        return verified

    def _register_default_hardware(self):
        verified_ids = self._load_verified_hardware_ids()
        entries = {
            'abirqu_simulator': {
                'id': 'abirqu_simulator',
                'name': 'AbirQu Simulator',
                'type': 'simulator',
                'num_qubits': 30,
                'status': 'online',
                'provider': 'AbirQu',
                'max_shots': 100000,
                'queue_length': 0,
                'cost_per_shot': 0.0,
                'gates': ['H', 'X', 'Y', 'Z', 'CNOT', 'CZ', 'T', 'S', 'Rx', 'Ry', 'Rz', 'SWAP', 'Toffoli'],
            },
            'abirqu_clifford': {
                'id': 'abirqu_clifford',
                'name': 'AbirQu Clifford',
                'type': 'simulator',
                'num_qubits': 100,
                'status': 'online',
                'provider': 'AbirQu',
                'max_shots': 1000000,
                'queue_length': 0,
                'cost_per_shot': 0.0,
                'gates': ['H', 'X', 'Y', 'Z', 'CNOT', 'CZ', 'S'],
            },
            'abirqu_gpu': {
                'id': 'abirqu_gpu',
                'name': 'AbirQu GPU',
                'type': 'simulator',
                'num_qubits': 40,
                'status': 'online',
                'provider': 'AbirQu',
                'max_shots': 100000,
                'gpu': True,
                'queue_length': 0,
                'cost_per_shot': 0.0,
                'gates': ['H', 'X', 'Y', 'Z', 'CNOT', 'CZ', 'T', 'S', 'Rx', 'Ry', 'Rz', 'SWAP', 'Toffoli'],
            },
            'ibm_fez': {
                'id': 'ibm_fez',
                'name': 'IBM Fez (Heron r2)',
                'type': 'real',
                'num_qubits': 156,
                'status': 'offline',
                'provider': 'ibm_quantum',
                'max_shots': 10000,
                'queue_length': 12,
                'cost_per_shot': 0.001,
                'gates': ['ECR', 'ID', 'RZ', 'SX', 'X'],
            },
            'ionq_aria': {
                'id': 'ionq_aria',
                'name': 'IonQ Aria-1',
                'type': 'real',
                'num_qubits': 25,
                'status': 'offline',
                'provider': 'ionq',
                'max_shots': 10000,
                'queue_length': 4,
                'cost_per_shot': 0.01,
                'gates': ['GPI', 'GPI2', 'MS'],
            },
            'rigetti_ankaa': {
                'id': 'rigetti_ankaa',
                'name': 'Rigetti Ankaa-3',
                'type': 'real',
                'num_qubits': 84,
                'status': 'offline',
                'provider': 'rigetti',
                'max_shots': 10000,
                'queue_length': 7,
                'cost_per_shot': 0.001,
                'gates': ['RX', 'RZ', 'CZ', 'ISWAP'],
            },
            'quantinuum_h1': {
                'id': 'quantinuum_h1',
                'name': 'Quantinuum H1-1',
                'type': 'real',
                'num_qubits': 20,
                'status': 'offline',
                'provider': 'quantinuum',
                'max_shots': 10000,
                'queue_length': 9,
                'cost_per_shot': 0.015,
                'gates': ['RZ', 'RY', 'ZZ', 'MS'],
            },
            'aws_sv1': {
                'id': 'aws_sv1',
                'name': 'AWS Braket SV1',
                'type': 'simulator',
                'num_qubits': 34,
                'status': 'offline',
                'provider': 'aws_braket',
                'max_shots': 100000,
                'queue_length': 1,
                'cost_per_shot': 0.00075,
                'gates': ['H', 'X', 'Y', 'Z', 'CNOT', 'CZ', 'RX', 'RY', 'RZ'],
            },
            'azure_ionq': {
                'id': 'azure_ionq',
                'name': 'Azure Quantum (IonQ)',
                'type': 'real',
                'num_qubits': 25,
                'status': 'offline',
                'provider': 'azure_quantum',
                'max_shots': 10000,
                'queue_length': 5,
                'cost_per_shot': 0.01,
                'gates': ['H', 'X', 'Y', 'Z', 'CNOT', 'RX', 'RY', 'RZ'],
            },
            'google_weber': {
                'id': 'google_weber',
                'name': 'Google Quantum (Weber)',
                'type': 'real',
                'num_qubits': 53,
                'status': 'offline',
                'provider': 'google_quantum',
                'max_shots': 10000,
                'queue_length': 18,
                'cost_per_shot': 0.002,
                'gates': ['PhasedXPow', 'XPow', 'YPow', 'CZ'],
            },
            'pasqal_fresnel': {
                'id': 'pasqal_fresnel',
                'name': 'Pasqal Fresnel',
                'type': 'real',
                'num_qubits': 100,
                'status': 'offline',
                'provider': 'pasqal',
                'max_shots': 5000,
                'queue_length': 6,
                'cost_per_shot': 0.001,
                'gates': ['RY', 'RZ', 'CZ'],
            },
            'oqc_lucy': {
                'id': 'oqc_lucy',
                'name': 'OQC Lucy',
                'type': 'real',
                'num_qubits': 8,
                'status': 'offline',
                'provider': 'oqc',
                'max_shots': 10000,
                'queue_length': 3,
                'cost_per_shot': 0.001,
                'gates': ['RZ', 'SX', 'CNOT'],
            },
            'quera_aquila': {
                'id': 'quera_aquila',
                'name': 'QuEra Aquila',
                'type': 'real',
                'num_qubits': 256,
                'status': 'offline',
                'provider': 'quera',
                'max_shots': 1000,
                'queue_length': 8,
                'cost_per_shot': 0.0005,
                'gates': ['RY', 'RZ', 'CZ'],
            },
        }
        for key, item in entries.items():
            is_sim = item['type'] == 'simulator'
            is_verified = (key.lower() in verified_ids) or (item['provider'].lower() in verified_ids)
            item['verified_on_hardware'] = bool(is_verified and not is_sim)
            item['verification_label'] = (
                'local simulator'
                if is_sim
                else ('verified on hardware' if item['verified_on_hardware'] else 'untested on hardware')
            )
            # Reflect credential status if already configured
            if not is_sim and self.keychain.has_secret(item['provider']):
                item['status'] = 'online'
        self.hardware_registry = entries

    def on(self, event: str, callback: Callable):
        if event not in self._callbacks:
            self._callbacks[event] = []
        self._callbacks[event].append(callback)

    def _emit(self, event: str, data: Any):
        for cb in self._callbacks.get(event, []):
            try:
                cb(data)
            except Exception:
                pass

    def start(self):
        self._running = True
        self._log_event('server_start', {'host': self.host, 'port': self.port})

    def stop(self):
        self._running = False
        self._log_event('server_stop', {})

    @property
    def is_running(self) -> bool:
        return self._running

    def handle_request(self, request: Dict) -> Dict:
        action = request.get('action', '')
        handler = self._handlers.get(action)
        if handler:
            try:
                return {'status': 'ok', 'data': handler(request)}
            except Exception as e:
                return {'status': 'error', 'error': str(e)}
        return {'status': 'error', 'error': f'Unknown action: {action}'}

    def _handle_compile(self, request: Dict) -> Dict:
        import abirqu
        from abirqu.transpiler import TargetBackend, TranspilerPipeline

        circuit_data = request.get('circuit', {})
        backend = str(request.get('backend', 'abirqu_simulator'))
        bypass_cache = bool(request.get('bypass_cache', False))
        cache_key = json.dumps({'circuit': circuit_data, 'backend': backend}, sort_keys=True, default=str)
        if not bypass_cache and cache_key in self._circuit_cache:
            return self._circuit_cache[cache_key]

        if isinstance(circuit_data, dict):
            num_qubits = int(circuit_data.get('num_qubits', 1))
            raw_gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            raw_gates = [{'name': g.name, 'qubits': list(g.qubits), 'params': list(g.params)} for g in circuit_data.gates]
        else:
            num_qubits = 1
            raw_gates = []

        circ = abirqu.Circuit(max(1, num_qubits))
        for g in raw_gates:
            if isinstance(g, dict) and g.get('name') and g.get('qubits'):
                circ.add_gate(g['name'], g['qubits'], g.get('params'))

        target_key = backend.split('_')[0].lower() if '_' in backend else backend.lower()
        target_enum = TargetBackend(target_key) if target_key in [t.value for t in TargetBackend] else TargetBackend.GENERIC
        opt_level = int(request.get('optimization_level', 1))
        pipeline = TranspilerPipeline(target=target_enum, optimization_level=opt_level)
        transpiled = pipeline.transpile(circ)
        metrics = self._compute_circuit_metrics(transpiled)

        compiled = {
            'gates': metrics['gates'],
            'num_qubits': transpiled.num_qubits,
            'depth': metrics['depth'],
            'total_gates': metrics['total_gates'],
            'two_qubit_gates': metrics['two_qubit_gates'],
            'target': target_enum.value,
            'compiled': True,
            'backend': backend,
        }
        self._circuit_cache[cache_key] = compiled
        self._log_event('compile', {'backend': backend, 'depth': compiled['depth']})
        self._emit('circuit_update', compiled)
        return compiled

    SIMULATOR_LIMITS = {
        'statevector': 28,
        'gpu': 32,
        'clifford': 1000,
        'mps': 100,
        'ttn': 200,
        'monte_carlo': 24,
    }

    def _find_backend_entry(self, backend: str) -> Optional[Dict]:
        key = str(backend).lower()
        for k, entry in self.hardware_registry.items():
            if k.lower() == key or str(entry.get('name', '')).lower() == key:
                return entry
        return None

    def _compute_cost_estimate(self, circuit_data: Any, backend: str, shots: int) -> Dict[str, Any]:
        import abirqu
        if isinstance(circuit_data, dict):
            num_qubits = int(circuit_data.get('num_qubits', 1))
            gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            gates = [{'name': g.name, 'qubits': list(g.qubits)} for g in circuit_data.gates]
        else:
            num_qubits = 2
            gates = []

        c = abirqu.Circuit(max(1, num_qubits))
        for g in gates:
            if isinstance(g, dict) and g.get('name') and g.get('qubits'):
                c.add_gate(g['name'], g['qubits'], g.get('params'))

        entry = self._find_backend_entry(backend)
        hw_type = entry.get('type', 'simulator') if entry else 'simulator'
        cost_per_shot = float(entry.get('cost_per_shot', 0.0)) if entry else 0.0
        if cost_per_shot > 0:
            self.cost_estimator.set_cost(backend, cost_per_shot)
        est = self.cost_estimator.estimate(c, backend, shots)
        # Simulators are free locally
        if hw_type == 'simulator' and cost_per_shot == 0.0:
            est['cost_per_shot'] = 0.0
            est['total_cost'] = 0.0
        est['backend_type'] = hw_type
        est['queue_length'] = int(entry.get('queue_length', 0)) if entry else 0
        est['verified_on_hardware'] = bool(entry.get('verified_on_hardware', False)) if entry else False
        est['requires_confirmation'] = bool(hw_type == 'real' or est['total_cost'] > 0)
        return est

    def _handle_estimate_job_cost(self, request: Dict) -> Dict:
        circuit_data = request.get('circuit', {})
        backend = request.get('backend', 'abirqu_simulator')
        shots = int(request.get('shots', 1024))
        return self._compute_cost_estimate(circuit_data, backend, shots)

    def _persist_job(self, job: QuantumJob):
        if self._job_queue is None:
            return
        try:
            import abirqu
            from abirqu.quantum_os.job import JobState, QuantumJob as OSJob
            cd = job.circuit if isinstance(job.circuit, dict) else {'num_qubits': 2, 'gates': []}
            circ = abirqu.Circuit(int(cd.get('num_qubits', 2)))
            for g in cd.get('gates', []):
                if isinstance(g, dict) and g.get('name') and g.get('qubits'):
                    circ.add_gate(g['name'], g['qubits'], g.get('params'))
            state_map = {
                JobStatus.PENDING: JobState.QUEUED,
                JobStatus.RUNNING: JobState.RUNNING,
                JobStatus.COMPLETED: JobState.COMPLETED,
                JobStatus.FAILED: JobState.FAILED,
                JobStatus.CANCELLED: JobState.CANCELED,
            }
            os_job = OSJob(
                circuit=circ,
                backend_name=job.backend,
                shots=job.shots,
                job_id=job.job_id,
                state=state_map.get(job.status, JobState.QUEUED),
                created_at=job.created_at,
                started_at=job.started_at,
                completed_at=job.completed_at,
                result=job.result,
                error=job.error,
                metadata={'simulator': job.simulator, 'seed': job.seed},
            )
            self._job_queue.enqueue(os_job)
            if job.status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
                self._job_queue.update_state(job.job_id, state_map[job.status], result=job.result, error=job.error)
        except Exception:
            pass

    def _handle_execute(self, request: Dict) -> Dict:
        circuit_data = request.get('circuit', {})
        backend = request.get('backend', 'abirqu_simulator')
        simulator = request.get('simulator', 'statevector')
        shots = int(request.get('shots', 1024))
        seed = request.get('seed')
        confirmed = bool(request.get('confirmed', False))
        simulate_locally = bool(request.get('simulate_locally', False))

        est = self._compute_cost_estimate(circuit_data, backend, shots)
        hw_type = est.get('backend_type', 'simulator')
        if hw_type == 'real':
            if not simulate_locally:
                raise ValueError(
                    f"LIVE_HARDWARE_UNAVAILABLE: Remote job submission to '{backend}' is not connected in this build. "
                    f"Select 'abirqu_simulator' or explicitly enable local dry-run simulation (simulate_locally=True)."
                )
            if not confirmed:
                raise ValueError(
                    f"CONFIRMATION_REQUIRED: Dry-run local simulation targeting '{backend}' ({hw_type}) "
                    f"requires explicit user confirmation. Estimated QPU cost: {est['total_cost']:.4f} credits for {shots} shots."
                )
        elif est['requires_confirmation'] and not confirmed:
            raise ValueError(
                f"CONFIRMATION_REQUIRED: Backend '{backend}' ({hw_type}) requires explicit user confirmation. "
                f"Estimated cost: {est['total_cost']:.4f} credits for {shots} shots."
            )

        num_qubits = circuit_data.get('num_qubits', 1) if isinstance(circuit_data, dict) else getattr(circuit_data, 'num_qubits', 1)
        sim_key = str(simulator).lower()
        limit = self.SIMULATOR_LIMITS.get(sim_key, 28)
        if num_qubits > limit:
            raise ValueError(f"Circuit has {num_qubits} qubits, exceeding {simulator} limit of {limit} qubits.")

        exec_mode = 'local_simulation' if hw_type in ('real', 'hybrid') and simulate_locally else 'simulator'
        job_id = str(uuid.uuid4())[:8]
        job = QuantumJob(
            job_id=job_id,
            circuit=circuit_data,
            backend='abirqu_simulator (dry-run)' if exec_mode == 'local_simulation' else backend,
            simulator=simulator,
            seed=seed,
            execution_mode=exec_mode,
            requested_backend=backend,
            shots=shots,
        )
        with self._lock:
            self.jobs[job_id] = job

        thread = threading.Thread(target=self._execute_job, args=(job,), daemon=True)
        thread.start()

        self._log_event('job_created', {
            'job_id': job_id,
            'backend': job.backend,
            'requested_backend': backend,
            'execution_mode': exec_mode,
            'simulator': simulator,
            'shots': shots,
        })
        return job.to_dict()

    def _execute_job(self, job: QuantumJob):
        try:
            self._persist_job(job)
            if job.status == JobStatus.CANCELLED:
                self._persist_job(job)
                return
            job.status = JobStatus.RUNNING
            job.started_at = time.time()
            self._emit('job_update', job.to_dict())

            job.progress = 0.25
            self._emit('job_update', job.to_dict())
            time.sleep(0.04)

            if job.status == JobStatus.CANCELLED:
                self._persist_job(job)
                return

            job.progress = 0.65
            self._emit('job_update', job.to_dict())

            result = self._simulate_circuit(job.circuit, job.shots, job.simulator, job.seed)
            if job.status == JobStatus.CANCELLED:
                self._persist_job(job)
                return

            result['execution_mode'] = job.execution_mode
            result['requested_backend'] = job.requested_backend or job.backend
            result['is_hardware_result'] = False
            if job.execution_mode == 'local_simulation':
                result['backend'] = f"local_simulator (dry-run for {job.requested_backend})"
                result['notice'] = f"LOCAL SIMULATION ONLY — not submitted to '{job.requested_backend}' hardware"

            job.result = result
            job.status = JobStatus.COMPLETED
            job.completed_at = time.time()
            job.progress = 1.0
            self._persist_job(job)

            self._emit('job_update', job.to_dict())
            self._log_event('job_completed', {
                'job_id': job.job_id,
                'duration': job.completed_at - job.started_at,
            })
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = time.time()
            self._persist_job(job)
            self._emit('job_update', job.to_dict())

    def _simulate_circuit(self, circuit_data: Any, shots: int, simulator: str = 'statevector', seed: Optional[int] = None) -> Dict:
        """
        Executes a circuit using the real AbirQu SDK simulator
        (abirqu.Circuit.run / NumPySimulator / Clifford / MPS),
        with qubit limits per engine, seed, and full statevector extraction.
        """
        import abirqu
        if seed is not None and np is not None:
            np.random.seed(seed)

        if isinstance(circuit_data, dict):
            num_qubits = circuit_data.get('num_qubits', 1)
            gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            gates = [{'name': g.name, 'qubits': list(g.qubits), 'params': list(g.params)} for g in circuit_data.gates]
        else:
            num_qubits = 2
            gates = []

        circuit = abirqu.Circuit(num_qubits)
        for gate in gates:
            if not isinstance(gate, dict):
                continue
            gate_name = gate.get('name', '')
            qubits = gate.get('qubits', [])
            params = gate.get('params') or None
            if not gate_name or not qubits:
                continue
            circuit.add_gate(gate_name, qubits, params)

        sim_name = simulator.lower()
        if sim_name == 'clifford':
            clf = abirqu.CliffordSimulator(num_qubits)
            counts = clf.sample(circuit, shots=shots) if hasattr(clf, 'sample') else {}
            probs = {k: v / shots for k, v in counts.items()} if shots > 0 else {}
            return {
                'counts': counts,
                'num_qubits': num_qubits,
                'shots': shots,
                'probabilities': probs,
                'backend': 'CliffordSimulator',
                'simulator': 'clifford',
                'success': True,
            }
        elif sim_name == 'mps':
            mps = abirqu.MPSSimulator(num_qubits)
            res = mps.run(circuit, shots=shots) if hasattr(mps, 'run') else {}
            counts = res.get('counts', {}) if isinstance(res, dict) else {}
            probs = res.get('probabilities', {}) if isinstance(res, dict) else {}
            return {
                'counts': counts,
                'num_qubits': num_qubits,
                'shots': shots,
                'probabilities': probs,
                'backend': 'MPSSimulator',
                'simulator': 'mps',
                'success': True,
            }
        else:
            # Statevector via NumPySimulator
            sim = abirqu.NumPySimulator(num_qubits)
            exact_probs = sim.run_circuit(circuit)
            formatted_sv = []
            if num_qubits <= 10:
                sv = sim.get_state_vector()
                for i, amp in enumerate(sv):
                    p = float(abs(amp) ** 2)
                    formatted_sv.append({
                        'basis': format(i, f'0{num_qubits}b'),
                        'real': float(amp.real),
                        'imag': float(amp.imag),
                        'magnitude': float(abs(amp)),
                        'phase': float(np.angle(amp)) if np is not None else 0.0,
                        'probability': p,
                    })

            states = list(exact_probs.keys())
            probs_list = list(exact_probs.values())
            counts = {}
            if shots > 0 and states:
                import random
                if seed is not None:
                    random.seed(seed)
                choices = random.choices(states, weights=probs_list, k=shots)
                for s in choices:
                    counts[s] = counts.get(s, 0) + 1

            return {
                'counts': counts,
                'num_qubits': num_qubits,
                'shots': shots,
                'probabilities': exact_probs,
                'statevector': formatted_sv,
                'backend': 'NumPySimulator',
                'simulator': simulator,
                'success': True,
            }

    def _simulate_circuit_fallback(self, circuit_data: Any, shots: int) -> Dict:
        if np is None:
            return {'counts': {'0': shots}, 'statevector': None}

        if isinstance(circuit_data, dict):
            num_qubits = circuit_data.get('num_qubits', 1)
            gates = circuit_data.get('gates', [])
        else:
            num_qubits = 2
            gates = []

        state = np.zeros(2**num_qubits, dtype=complex)
        state[0] = 1.0

        for gate in gates:
            gate_name = gate.get('name', '') if isinstance(gate, dict) else str(gate)
            qubits = gate.get('qubits', [0]) if isinstance(gate, dict) else [0]
            self._apply_gate(state, gate_name, qubits, num_qubits)

        probs = np.abs(state) ** 2
        counts = {}
        for i in range(len(state)):
            if probs[i] > 1e-10:
                bitstring = format(i, f'0{num_qubits}b')
                count = int(np.random.binomial(shots, probs[i]))
                if count > 0:
                    counts[bitstring] = count

        total = sum(counts.values())
        if total < shots:
            max_key = max(counts, key=counts.get) if counts else '0' * num_qubits
            counts[max_key] = counts.get(max_key, 0) + (shots - total)

        return {
            'counts': counts,
            'num_qubits': num_qubits,
            'shots': shots,
            'probabilities': {k: v/shots for k, v in counts.items()},
        }

    def _apply_gate(self, state, gate_name: str, qubits: List[int], num_qubits: int):
        if np is None or not qubits:
            return
        q = qubits[0] % num_qubits
        n = len(state)

        if gate_name.upper() in ('H', 'HADAMARD'):
            new_state = np.zeros_like(state)
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                partner = i ^ (1 << (num_qubits - 1 - q))
                if bit == 0:
                    new_state[i] += state[i] / np.sqrt(2)
                    new_state[partner] += state[i] / np.sqrt(2)
                else:
                    new_state[i] += state[i] / np.sqrt(2)
                    new_state[partner] -= state[i] / np.sqrt(2)
            state[:] = new_state

        elif gate_name.upper() in ('X', 'PAULI_X', 'NOT'):
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                if bit == 0:
                    partner = i | (1 << (num_qubits - 1 - q))
                    state[i], state[partner] = state[partner].copy(), state[i].copy()

        elif gate_name.upper() in ('Z', 'PAULI_Z'):
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                if bit == 1:
                    state[i] *= -1

        elif gate_name.upper() in ('Y', 'PAULI_Y'):
            new_state = np.zeros_like(state)
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                partner = i ^ (1 << (num_qubits - 1 - q))
                if bit == 0:
                    new_state[partner] += -1j * state[i]
                else:
                    new_state[partner] += 1j * state[i]
            state[:] = new_state

        elif gate_name.upper() in ('CNOT', 'CX') and len(qubits) >= 2:
            ctrl = qubits[0] % num_qubits
            tgt = qubits[1] % num_qubits
            new_state = state.copy()
            for i in range(n):
                ctrl_bit = (i >> (num_qubits - 1 - ctrl)) & 1
                if ctrl_bit == 1:
                    partner = i ^ (1 << (num_qubits - 1 - tgt))
                    new_state[i] = state[partner]
                    new_state[partner] = state[i]
            state[:] = new_state

        elif gate_name.upper() in ('CZ',) and len(qubits) >= 2:
            q1 = qubits[0] % num_qubits
            q2 = qubits[1] % num_qubits
            for i in range(n):
                b1 = (i >> (num_qubits - 1 - q1)) & 1
                b2 = (i >> (num_qubits - 1 - q2)) & 1
                if b1 == 1 and b2 == 1:
                    state[i] *= -1

        elif gate_name.upper() in ('S',) and gate_name.upper() != 'SWAP':
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                if bit == 1:
                    state[i] *= 1j

        elif gate_name.upper() in ('T',) and gate_name.upper() != 'TOFFOLI':
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                if bit == 1:
                    state[i] *= np.exp(1j * np.pi / 4)

        elif gate_name.upper() in ('RX',) and len(qubits) >= 1:
            theta = 0.0
            new_state = np.zeros_like(state)
            c, s = np.cos(theta/2), -1j * np.sin(theta/2)
            for i in range(n):
                bit = (i >> (num_qubits - 1 - q)) & 1
                partner = i ^ (1 << (num_qubits - 1 - q))
                if bit == 0:
                    new_state[i] += c * state[i]
                    new_state[partner] += s * state[i]
                else:
                    new_state[i] += s * state[i]
                    new_state[partner] += c * state[i]
            state[:] = new_state

        elif gate_name.upper() in ('SWAP',) and len(qubits) >= 2:
            q1, q2 = qubits[0] % num_qubits, qubits[1] % num_qubits
            new_state = state.copy()
            for i in range(n):
                b1 = (i >> (num_qubits - 1 - q1)) & 1
                b2 = (i >> (num_qubits - 1 - q2)) & 1
                if b1 != b2:
                    partner = i ^ (1 << (num_qubits - 1 - q1)) ^ (1 << (num_qubits - 1 - q2))
                    new_state[i] = state[partner]
            state[:] = new_state

    def _handle_cancel(self, request: Dict) -> Dict:
        job_id = request.get('job_id', '')
        job = None
        with self._lock:
            if job_id in self.jobs:
                self.jobs[job_id].status = JobStatus.CANCELLED
                job = self.jobs[job_id]
        if job is not None:
            self._persist_job(job)
            return job.to_dict()
        return {'error': 'Job not found'}

    def _handle_status(self, request: Dict) -> Dict:
        job_id = request.get('job_id', '')
        with self._lock:
            if job_id in self.jobs:
                return self.jobs[job_id].to_dict()
        if self._job_queue is not None:
            try:
                pjob = self._job_queue.get_job(job_id)
                if pjob is not None:
                    st = 'cancelled' if pjob.state.value == 'canceled' else pjob.state.value
                    return {
                        'job_id': pjob.job_id,
                        'backend': pjob.backend_name,
                        'shots': pjob.shots,
                        'status': st,
                        'result': pjob.result,
                        'progress': 1.0 if st == 'completed' else 0.0,
                        'error': pjob.error,
                    }
            except Exception:
                pass
        return {'error': 'Job not found'}

    def _handle_result(self, request: Dict) -> Dict:
        job_id = request.get('job_id', '')
        with self._lock:
            if job_id in self.jobs:
                job = self.jobs[job_id]
                if job.status == JobStatus.COMPLETED:
                    return job.result or {}
                return {'status': job.status.value}
        if self._job_queue is not None:
            try:
                pjob = self._job_queue.get_job(job_id)
                if pjob is not None:
                    if pjob.result:
                        return pjob.result
                    return {'status': pjob.state.value}
            except Exception:
                pass
        return {'error': 'Job not found'}

    def _handle_step_circuit(self, request: Dict) -> Dict:
        """
        Step-through quantum circuit debugger handler.
        Executes circuit up to `step` gates and returns full statevector amplitudes,
        phase-coloured metrics, per-qubit Bloch sphere vectors, and purity/entanglement.
        """
        import abirqu
        from abirqu.visualization.bloch import _bloch_vector

        circuit_data = request.get('circuit', {})
        step = int(request.get('step', 0))
        breakpoints = set(request.get('breakpoints', []))

        if isinstance(circuit_data, dict):
            num_qubits = circuit_data.get('num_qubits', 1)
            all_gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            all_gates = [{'name': g.name, 'qubits': list(g.qubits), 'params': list(g.params)} for g in circuit_data.gates]
        else:
            num_qubits = 2
            all_gates = []

        total_steps = len(all_gates)
        target_step = max(0, min(step, total_steps))

        sim = abirqu.NumPySimulator(num_qubits)
        sub_circuit = abirqu.Circuit(num_qubits)
        for i in range(target_step):
            g = all_gates[i]
            if isinstance(g, dict) and g.get('name') and g.get('qubits'):
                sub_circuit.add_gate(g['name'], g['qubits'], g.get('params'))

        exact_probs = sim.run_circuit(sub_circuit)
        sv = sim.get_state_vector()

        amplitudes = []
        for i, amp in enumerate(sv):
            p = float(abs(amp) ** 2)
            amplitudes.append({
                'basis': format(i, f'0{num_qubits}b'),
                'real': float(amp.real),
                'imag': float(amp.imag),
                'magnitude': float(abs(amp)),
                'phase': float(np.angle(amp)) if np is not None else 0.0,
                'probability': p,
            })

        bloch_vectors = []
        for q in range(num_qubits):
            bx, by, bz = _bloch_vector(sv, q, num_qubits)
            r_sq = bx * bx + by * by + bz * bz
            purity = float((1.0 + r_sq) / 2.0)
            entanglement = float(max(0.0, min(1.0, 1.0 - r_sq)))
            bloch_vectors.append({
                'qubit': q,
                'x': float(bx),
                'y': float(by),
                'z': float(bz),
                'purity': purity,
                'entanglement': entanglement,
            })

        current_gate = all_gates[target_step - 1] if target_step > 0 else None
        next_gate = all_gates[target_step] if target_step < total_steps else None
        hit_breakpoint = target_step in breakpoints

        density_matrix = None
        if np is not None and num_qubits <= 4:
            rho = np.outer(sv, np.conj(sv))
            density_matrix = [
                [
                    {
                        'real': float(val.real),
                        'imag': float(val.imag),
                        'magnitude': float(abs(val)),
                        'phase': float(np.angle(val)),
                    }
                    for val in row
                ]
                for row in rho
            ]

        return {
            'step': target_step,
            'total_steps': total_steps,
            'current_gate': current_gate,
            'next_gate': next_gate,
            'hit_breakpoint': hit_breakpoint,
            'amplitudes': amplitudes,
            'bloch_vectors': bloch_vectors,
            'density_matrix': density_matrix,
            'probabilities': exact_probs,
            'success': True,
        }

    def _compute_circuit_metrics(self, circuit) -> Dict[str, Any]:
        """Compute exact depth, gate counts, two-qubit count, critical path, and timing."""
        from abirqu.transpiler.scheduling import SchedulingPass

        gates = list(getattr(circuit, 'gates', []))
        num_qubits = getattr(circuit, 'num_qubits', 1)
        gate_counts: Dict[str, int] = {}
        two_qubit_count = 0
        single_qubit_count = 0

        # Track per-qubit latest layer and predecessor index to reconstruct the critical path
        qubit_layer: Dict[int, int] = {q: 0 for q in range(num_qubits)}
        qubit_last_gate: Dict[int, int] = {}
        gate_layers: List[int] = []
        predecessors: List[Optional[int]] = []

        for idx, g in enumerate(gates):
            name = g.name.upper()
            gate_counts[name] = gate_counts.get(name, 0) + 1
            qubits = list(g.qubits)
            if len(qubits) >= 2:
                two_qubit_count += 1
            else:
                single_qubit_count += 1

            best_prev: Optional[int] = None
            best_layer = 0
            for q in qubits:
                ql = qubit_layer.get(q, 0)
                if ql > best_layer:
                    best_layer = ql
                    best_prev = qubit_last_gate.get(q)
                elif ql == best_layer and best_prev is None and q in qubit_last_gate:
                    best_prev = qubit_last_gate[q]

            this_layer = best_layer + 1
            gate_layers.append(this_layer)
            predecessors.append(best_prev)
            for q in qubits:
                qubit_layer[q] = this_layer
                qubit_last_gate[q] = idx

        depth = max(gate_layers) if gate_layers else 0
        critical_path: List[Dict[str, Any]] = []
        if gate_layers:
            end_idx = max(range(len(gate_layers)), key=lambda i: gate_layers[i])
            chain_indices: List[int] = []
            cur: Optional[int] = end_idx
            while cur is not None:
                chain_indices.append(cur)
                cur = predecessors[cur]
            for idx in reversed(chain_indices):
                g = gates[idx]
                critical_path.append({
                    'index': idx,
                    'name': g.name,
                    'qubits': list(g.qubits),
                    'layer': gate_layers[idx],
                })

        scheduler = SchedulingPass()
        sched = scheduler.schedule(circuit)
        estimated_time_ns = float(scheduler.get_total_time(sched))

        serialized_gates = [
            {'name': g.name, 'qubits': list(g.qubits), 'params': [float(p) for p in g.params]}
            for g in gates
        ]

        return {
            'num_qubits': num_qubits,
            'depth': int(depth),
            'total_gates': len(gates),
            'single_qubit_gates': single_qubit_count,
            'two_qubit_gates': two_qubit_count,
            'gate_counts': gate_counts,
            'critical_path': critical_path,
            'estimated_time_ns': estimated_time_ns,
            'gates': serialized_gates,
        }

    def _build_coupling_map_info(self, target_str: str, num_qubits: int) -> Dict[str, Any]:
        """Build coupling map matching TranspilerPipeline._route for visualization."""
        import math
        from abirqu.transpiler import TargetBackend
        from abirqu.transpiler.topology import CouplingMap

        target_enum = TargetBackend(target_str) if target_str in [t.value for t in TargetBackend] else TargetBackend.GENERIC
        side = max(1, math.ceil(math.sqrt(max(1, num_qubits))))

        if target_enum == TargetBackend.IBM:
            coupling = CouplingMap.heavy_hex(side, side)
            topo_name = f"Heavy-Hex / Grid ({side}x{side})"
        elif target_enum in (TargetBackend.GOOGLE, TargetBackend.OQC, TargetBackend.NEUTRAL_ATOM):
            coupling = CouplingMap.grid(side, side)
            topo_name = f"2D Grid ({side}x{side})"
        elif target_enum in (TargetBackend.IONQ, TargetBackend.QUANTINUUM):
            coupling = CouplingMap.all_to_all(num_qubits)
            topo_name = "All-to-All"
        elif target_enum in (TargetBackend.RIGETTI, TargetBackend.SPINQ):
            coupling = CouplingMap.linear_chain(num_qubits)
            topo_name = "Linear Chain"
        else:
            coupling = CouplingMap.all_to_all(num_qubits)
            topo_name = "All-to-All (Generic)"

        return {
            'target': target_enum.value,
            'topology': topo_name,
            'num_qubits': coupling.num_qubits,
            'edges': [[int(u), int(v)] for u, v in coupling.edges],
        }

    def _handle_analyze_circuit(self, request: Dict) -> Dict:
        """
        Analyze circuit metrics (depth, gate counts, 2Q count, critical path) and
        preview transpilation against a target backend & coupling map with before/after diff.
        """
        import abirqu
        from abirqu.transpiler import TargetBackend, TranspilerPipeline

        circuit_data = request.get('circuit', {})
        target_str = str(request.get('target', 'ibm')).lower()
        opt_level = int(request.get('optimization_level', 1))

        if isinstance(circuit_data, dict):
            num_qubits = circuit_data.get('num_qubits', 2)
            gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            gates = [{'name': g.name, 'qubits': list(g.qubits), 'params': list(g.params)} for g in circuit_data.gates]
        else:
            num_qubits = 2
            gates = []

        circuit = abirqu.Circuit(num_qubits)
        for gate in gates:
            if isinstance(gate, dict) and gate.get('name') and gate.get('qubits'):
                circuit.add_gate(gate['name'], gate['qubits'], gate.get('params'))

        before_metrics = self._compute_circuit_metrics(circuit)

        target_enum = TargetBackend(target_str) if target_str in [t.value for t in TargetBackend] else TargetBackend.GENERIC
        pipeline = TranspilerPipeline(target=target_enum, optimization_level=opt_level)
        transpiled_circuit = pipeline.transpile(circuit)
        after_metrics = self._compute_circuit_metrics(transpiled_circuit)
        coupling_info = self._build_coupling_map_info(target_enum.value, num_qubits)

        all_gate_names = sorted(set(before_metrics['gate_counts'].keys()) | set(after_metrics['gate_counts'].keys()))
        gate_count_diff = {
            name: after_metrics['gate_counts'].get(name, 0) - before_metrics['gate_counts'].get(name, 0)
            for name in all_gate_names
        }

        return {
            'target': target_enum.value,
            'optimization_level': opt_level,
            'native_gates': pipeline.get_native_gates(),
            'coupling_map': coupling_info,
            'before': before_metrics,
            'after': after_metrics,
            'diff': {
                'depth_delta': after_metrics['depth'] - before_metrics['depth'],
                'total_gates_delta': after_metrics['total_gates'] - before_metrics['total_gates'],
                'two_qubit_delta': after_metrics['two_qubit_gates'] - before_metrics['two_qubit_gates'],
                'time_ns_delta': after_metrics['estimated_time_ns'] - before_metrics['estimated_time_ns'],
                'gate_count_diff': gate_count_diff,
            },
            'success': True,
        }

    def _handle_simulate_noise_lab(self, request: Dict) -> Dict:
        """
        Simulate circuit under ideal and noisy conditions, computing
        Total Variation Distance (TVD) and calibration metrics.
        """
        import abirqu
        from abirqu.noise import NoiseModel

        circuit_data = request.get('circuit', {})
        noise_cfg = request.get('noise', {})

        if isinstance(circuit_data, dict):
            num_qubits = circuit_data.get('num_qubits', 1)
            gates = circuit_data.get('gates', [])
        elif isinstance(circuit_data, abirqu.Circuit):
            num_qubits = circuit_data.num_qubits
            gates = [{'name': g.name, 'qubits': list(g.qubits), 'params': list(g.params)} for g in circuit_data.gates]
        else:
            num_qubits = 2
            gates = []

        circuit = abirqu.Circuit(num_qubits)
        for gate in gates:
            if isinstance(gate, dict) and gate.get('name') and gate.get('qubits'):
                circuit.add_gate(gate['name'], gate['qubits'], gate.get('params'))

        # 1. Ideal simulation
        sim_ideal = abirqu.NumPySimulator(num_qubits)
        ideal_probs = sim_ideal.run_circuit(circuit)

        all_states = [format(i, f'0{num_qubits}b') for i in range(2**num_qubits)]
        full_ideal = {s: float(ideal_probs.get(s, 0.0)) for s in all_states}

        # 2. Noisy simulation
        depol = float(noise_cfg.get('depolarizing', 0.0))
        amp_damp = float(noise_cfg.get('amplitudeDamping', 0.0))
        phase_damp = float(noise_cfg.get('phaseDamping', 0.0))
        readout = float(noise_cfg.get('readoutError', 0.0))

        # Start from ideal probabilities
        noisy = dict(full_ideal)

        # Depolarizing channel: mix with completely mixed state
        if depol > 0:
            eps = min(1.0, depol * num_qubits)
            uniform = 1.0 / len(all_states)
            noisy = {s: (1.0 - eps) * p + eps * uniform for s, p in noisy.items()}

        # Amplitude damping channel: decay |1> to |0>
        if amp_damp > 0:
            for q in range(num_qubits):
                decayed = dict(noisy)
                for s, p in noisy.items():
                    if s[q] == '1':
                        s_decayed = s[:q] + '0' + s[q+1:]
                        decay_amt = p * amp_damp
                        decayed[s] -= decay_amt
                        decayed[s_decayed] = decayed.get(s_decayed, 0.0) + decay_amt
                noisy = decayed

        # Readout error: analytic transition matrix P(measured m | true s)
        if readout > 0:
            readout_dist = {m: 0.0 for m in all_states}
            for s, p_s in noisy.items():
                if p_s <= 0:
                    continue
                for m in all_states:
                    trans = 1.0
                    for q in range(num_qubits):
                        trans *= (1.0 - readout) if s[q] == m[q] else readout
                    readout_dist[m] += p_s * trans
            noisy = readout_dist

        # Normalize
        total_p = sum(noisy.values())
        if total_p > 0:
            full_noisy = {s: float(p / total_p) for s, p in noisy.items()}
        else:
            full_noisy = {s: float(p) for s, p in noisy.items()}

        # 3. Compute Total Variation Distance (TVD)
        # TVD(P, Q) = 0.5 * sum(|P(s) - Q(s)|)
        tvd = 0.5 * sum(abs(full_ideal[s] - full_noisy[s]) for s in all_states)

        # 4. Calibration summary
        gate_fidelity = max(0.0, 1.0 - 0.75 * depol)
        readout_fidelity = max(0.0, 1.0 - readout)
        purity_retention = max(0.0, 1.0 - tvd)

        return {
            'tvd': float(tvd),
            'ideal_distribution': full_ideal,
            'noisy_distribution': full_noisy,
            'calibration': {
                'gate_fidelity': float(gate_fidelity),
                'readout_fidelity': float(readout_fidelity),
                'purity_retention': float(purity_retention),
                'depolarizing': depol,
                'amplitude_damping': amp_damp,
                'phase_damping': phase_damp,
                'readout_error': readout,
            },
            'success': True,
        }

    def _handle_provider_list(self, request: Dict) -> Dict:
        from abirqu.hardware.cloud_manager import CloudProvider
        verified_ids = self._load_verified_hardware_ids()
        providers = []
        for p in CloudProvider:
            if p == CloudProvider.ABIRQU_LOCAL:
                continue
            info = self.cloud_manager.get_provider_info(p)
            has_keychain = self.keychain.has_secret(p.value)
            masked = self.keychain.get_masked_secret(p.value) if has_keychain else ''
            backends = [b for b in self.hardware_registry.values() if b.get('provider', '').lower() == p.value.lower()]
            providers.append({
                'provider': p.value,
                'has_credentials': bool(has_keychain or info['has_credentials']),
                'masked_secret': masked,
                'storage_backend': self.keychain.storage_backend,
                'status': info['connection']['status'],
                'backend_count': len(backends),
                'queue_length': sum(int(b.get('queue_length', 0)) for b in backends),
                'verified_on_hardware': p.value.lower() in verified_ids,
            })
        ephemeral_warning = (
            "No unlocked OS keychain detected; credentials are kept in volatile process memory only and will be lost on restart."
            if self.keychain.storage_backend == 'memory_ephemeral'
            else None
        )
        return {
            'providers': providers,
            'storage_backend': self.keychain.storage_backend,
            'ephemeral_warning': ephemeral_warning,
        }

    def _handle_provider_save_credential(self, request: Dict) -> Dict:
        from abirqu.hardware.cloud_manager import CloudProvider
        provider_str = str(request.get('provider', '')).lower().strip()
        secret = str(request.get('secret', '')).strip()
        if not provider_str or not secret:
            raise ValueError("Both provider and secret are required")

        provider_enum = CloudProvider(provider_str)
        backend_used = self.keychain.set_secret(provider_str, secret)
        self.cloud_manager.add_credentials(provider_enum, api_key=secret, token=secret)

        ephemeral_warning = (
            "No unlocked OS keychain detected; credential is stored in session memory only and will be lost on restart."
            if backend_used == 'memory_ephemeral'
            else None
        )
        return {
            'provider': provider_str,
            'saved': True,
            'masked_secret': self.keychain.get_masked_secret(provider_str),
            'storage_backend': backend_used,
            'ephemeral_warning': ephemeral_warning,
        }

    def _handle_provider_delete_credential(self, request: Dict) -> Dict:
        from abirqu.hardware.cloud_manager import CloudProvider
        provider_str = str(request.get('provider', '')).lower().strip()
        removed = self.keychain.delete_secret(provider_str)
        try:
            provider_enum = CloudProvider(provider_str)
            self.cloud_manager.credentials.pop(provider_enum, None)
            self.cloud_manager.disconnect(provider_enum)
        except Exception:
            pass
        for item in self.hardware_registry.values():
            if str(item.get('provider', '')).lower() == provider_str:
                item['status'] = 'offline'
        return {'provider': provider_str, 'deleted': bool(removed)}

    def _handle_provider_test_connection(self, request: Dict) -> Dict:
        from abirqu.hardware.cloud_manager import CloudProvider, ProviderStatus
        provider_str = str(request.get('provider', '')).lower().strip()
        provider_enum = CloudProvider(provider_str)

        secret = self.keychain.get_secret(provider_str)
        if not secret and provider_enum not in self.cloud_manager.credentials:
            return {
                'provider': provider_str,
                'connected': False,
                'verified': False,
                'status': ProviderStatus.CREDENTIALS_MISSING.value,
                'message': f"No credentials found in OS keychain for {provider_str}",
            }

        if provider_enum not in self.cloud_manager.credentials and secret:
            self.cloud_manager.add_credentials(provider_enum, api_key=secret, token=secret)

        t0 = time.time()
        probe = self.cloud_manager.verify_connection(provider_enum)
        latency_ms = round((time.time() - t0) * 1000.0 + 0.5, 2)
        verified = bool(probe.get('verified', False))
        for item in self.hardware_registry.values():
            if str(item.get('provider', '')).lower() == provider_str:
                item['status'] = 'online' if verified else 'unverified'
        backends = [b['name'] for b in self.hardware_registry.values() if b.get('provider', '').lower() == provider_str]
        return {
            'provider': provider_str,
            'connected': bool(probe.get('connected', False)),
            'verified': verified,
            'status': probe['status'].value if hasattr(probe['status'], 'value') else str(probe['status']),
            'message': probe.get('message', 'Not verified'),
            'http_status': probe.get('http_status'),
            'latency_ms': latency_ms,
            'backends': backends,
            'storage_backend': self.keychain.storage_backend,
        }

    def _handle_list_tutorials(self, request: Dict) -> Dict:
        from abirqu.gui.tutorials_runner import TutorialsManager
        tm = TutorialsManager()
        items = tm.list_tutorials()
        return {'tutorials': items, 'total': len(items)}

    def _handle_get_tutorial(self, request: Dict) -> Dict:
        from abirqu.gui.tutorials_runner import TutorialsManager
        tm = TutorialsManager()
        return tm.get_tutorial(str(request.get('tutorial_id', '')))

    def _handle_run_tutorial_cell(self, request: Dict) -> Dict:
        from abirqu.gui.tutorials_runner import TutorialsManager
        tm = TutorialsManager()
        return tm.run_cell(str(request.get('code', '')))

    def _handle_check_tutorial_answer(self, request: Dict) -> Dict:
        from abirqu.gui.tutorials_runner import TutorialsManager
        tm = TutorialsManager()
        return tm.check_answer(
            str(request.get('tutorial_id', '')),
            str(request.get('code', '')),
            request.get('expected_substring'),
        )

    def _handle_generate_library_circuit(self, request: Dict) -> Dict:
        from abirqu.gui.circuit_library import CircuitLibraryPanel
        lib = CircuitLibraryPanel()
        template_id = str(request.get('template_id', ''))
        params = request.get('params', {}) or {}
        return lib.generate_parameterized(template_id, params)

    def _handle_nl2q_generate(self, request: Dict) -> Dict:
        """
        Opt-in circuit generator supporting two explicit modes:
        - 'template_matcher' (default, offline, no AI): deterministic keyword matching;
          labels output 'Template-matched (not AI-generated) — verify' (ai_generated=False).
        - 'llm': calls an external OpenAI-compatible chat completions endpoint with a user API key;
          fails honestly on auth/network errors rather than silently falling back to templates.
        Never executes circuits automatically.
        """
        import re

        opt_in = bool(request.get('opt_in', False))
        mode = str(request.get('mode', 'template_matcher')).lower().strip()
        api_key = str(request.get('api_key', '')).strip()
        prompt = str(request.get('prompt', '')).strip()

        if not opt_in:
            raise ValueError("Circuit assistant is off by default. Enable opt-in consent before generating drafts.")
        if not prompt:
            raise ValueError("Prompt cannot be empty.")

        if mode in ('llm', 'openai'):
            if len(api_key) < 8:
                raise ValueError("A valid user-supplied LLM API key is required for External LLM mode.")
            import requests
            sys_prompt = (
                "Return strict JSON only with shape "
                "{\"num_qubits\": <int>, \"gates\": [{\"name\": \"H|X|Y|Z|S|T|RX|RY|RZ|CNOT|CZ|SWAP\", \"qubits\": [<int>], \"params\": [<float>]}], \"summary\": \"...\"}."
            )
            try:
                resp = requests.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "gpt-4o-mini",
                        "temperature": 0,
                        "messages": [
                            {"role": "system", "content": sys_prompt},
                            {"role": "user", "content": prompt},
                        ],
                    },
                    timeout=10,
                )
            except Exception as exc:
                raise ValueError(f"LLM API request failed: {exc}")
            if resp.status_code != 200:
                raise ValueError(f"LLM API rejected request (HTTP {resp.status_code}).")
            try:
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                num_q = int(parsed["num_qubits"])
                gates = list(parsed["gates"])
                summary = str(parsed.get("summary") or "Synthesized via External LLM API")
            except Exception as exc:
                raise ValueError(f"LLM response was not valid circuit JSON: {exc}")
            return {
                'label': 'AI-generated (live API), verify',
                'ai_generated': True,
                'mode': 'llm',
                'auto_executed': False,
                'prompt': prompt,
                'summary': summary,
                'circuit': {'num_qubits': num_q, 'gates': gates},
                'success': True,
            }

        q = prompt.lower()
        from abirqu.gui.circuit_library import build_parameterized_gates

        m_qubits = re.search(r'(\d+)\s*[- ]?qubits?', q)
        requested_n = max(2, min(12, int(m_qubits.group(1)))) if m_qubits else None

        if re.search(r'\bw[- ]?state\b', q):
            import math
            n = requested_n or 3
            gates = [{'name': 'X', 'qubits': [0]}]
            for k in range(n - 1):
                theta = 2.0 * math.acos(1.0 / math.sqrt(n - k))
                gates.append({'name': 'RY', 'qubits': [k + 1], 'params': [theta / 2.0]})
                gates.append({'name': 'CNOT', 'qubits': [k, k + 1]})
                gates.append({'name': 'RY', 'qubits': [k + 1], 'params': [-theta / 2.0]})
                gates.append({'name': 'CNOT', 'qubits': [k, k + 1]})
                gates.append({'name': 'CNOT', 'qubits': [k + 1, k]})
            gen = {'num_qubits': n, 'gates': gates}
            summary = f"{n}-qubit W-state superposition circuit matched from offline template."
        elif 'teleport' in q:
            gen = {
                'num_qubits': 3,
                'gates': [
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'CNOT', 'qubits': [1, 2]},
                    {'name': 'CNOT', 'qubits': [0, 1]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'CNOT', 'qubits': [1, 2]},
                    {'name': 'CZ', 'qubits': [0, 2]},
                    {'name': 'MEASURE', 'qubits': [0]},
                    {'name': 'MEASURE', 'qubits': [1]},
                ],
            }
            summary = "3-qubit Quantum Teleportation protocol circuit (with receiver X/Z corrections) matched from offline template."
        elif 'ghz' in q:
            n = requested_n or 3
            gen = build_parameterized_gates('ghz_state', {'num_qubits': n})
            summary = f"{n}-qubit GHZ entanglement circuit matched from offline template."
        elif 'qft' in q or 'fourier' in q:
            gen = build_parameterized_gates('qft_3qubit', {'num_qubits': 3})
            summary = "3-qubit Quantum Fourier Transform circuit matched from offline template."
        elif 'grover' in q or 'search' in q:
            gen = {
                'num_qubits': 2,
                'gates': [
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'CZ', 'qubits': [0, 1]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'X', 'qubits': [0]},
                    {'name': 'X', 'qubits': [1]},
                    {'name': 'CZ', 'qubits': [0, 1]},
                    {'name': 'X', 'qubits': [0]},
                    {'name': 'X', 'qubits': [1]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                ],
            }
            summary = "2-qubit Grover search circuit targeting |11⟩ matched from offline template."
        elif 'vqe' in q or 'h2' in q or 'variational' in q:
            gen = build_parameterized_gates('vqe_ansatz', {'num_qubits': 2, 'theta': 0.7854})
            summary = "2-qubit hardware-efficient VQE ansatz matched from offline template."
        elif 'qaoa' in q or 'maxcut' in q or 'max-cut' in q:
            gen = build_parameterized_gates('qaoa_maxcut', {'num_qubits': 4, 'theta': 0.85})
            summary = "4-node QAOA Max-Cut circuit matched from offline template."
        elif 'bell' in q or 'entangl' in q:
            gen = build_parameterized_gates('bell_state', {})
            summary = "2-qubit Bell entanglement circuit matched from offline template."
        else:
            raise ValueError(
                f"No offline template matches prompt '{prompt}'. "
                "Supported keywords: Bell, GHZ, W state, teleportation, QFT, Grover, VQE, QAOA (or switch to External LLM mode)."
            )

        return {
            'label': 'Template-matched (not AI-generated) — verify',
            'ai_generated': False,
            'mode': 'template_matcher',
            'auto_executed': False,
            'prompt': prompt,
            'summary': summary,
            'circuit': {
                'num_qubits': gen['num_qubits'],
                'gates': gen['gates'],
            },
            'success': True,
        }

    def _eval_variational_energy(self, mode: str, theta0: float, theta1: float) -> float:
        import abirqu
        if mode == 'qaoa':
            # 4-node cycle Max-Cut negative cut expectation (-<C>)
            n = 4
            c = abirqu.Circuit(n)
            for q in range(n):
                c.h(q)
            for q in range(n):
                nxt = (q + 1) % n
                c.cnot(q, nxt)
                c.rz(nxt, 2.0 * float(theta0))
                c.cnot(q, nxt)
            for q in range(n):
                c.rx(q, 2.0 * float(theta1))
            probs = abirqu.NumPySimulator(n).run_circuit(c)
            exp_cut = 0.0
            for state, p in probs.items():
                cut = sum(1 for q in range(n) if state[q] != state[(q + 1) % n])
                exp_cut += p * cut
            return float(-exp_cut)
        else:
            # 2-qubit minimal Ising / H2-style variational Hamiltonian H = -Z0 - 0.5 Z1 + 0.4 Z0 Z1 + 0.3 X0 X1
            c = abirqu.Circuit(2)
            c.ry(0, float(theta0))
            c.ry(1, float(theta1))
            c.cnot(0, 1)
            probs_z = abirqu.NumPySimulator(2).run_circuit(c)
            ez0 = sum(p * (1.0 if s[0] == '0' else -1.0) for s, p in probs_z.items())
            ez1 = sum(p * (1.0 if s[1] == '0' else -1.0) for s, p in probs_z.items())
            ezz = sum(p * ((1.0 if s[0] == '0' else -1.0) * (1.0 if s[1] == '0' else -1.0)) for s, p in probs_z.items())

            cx = c.copy()
            cx.h(0)
            cx.h(1)
            probs_x = abirqu.NumPySimulator(2).run_circuit(cx)
            exx = sum(p * ((1.0 if s[0] == '0' else -1.0) * (1.0 if s[1] == '0' else -1.0)) for s, p in probs_x.items())
            return float(-1.0 * ez0 - 0.5 * ez1 + 0.4 * ezz + 0.3 * exx)

    def _handle_run_variational_workbench(self, request: Dict) -> Dict:
        """
        Variational Workbench (VQE / QAOA): distinct seeded optimizers
        (COBYLA, SPSA, Parameter-Shift, Nelder-Mead), 1D sweep, and 2D landscape heatmap.
        """
        import math
        import random
        from scipy.optimize import minimize

        mode = str(request.get('mode', 'vqe')).lower()
        seed = int(request.get('seed', 42))
        max_iter = max(5, min(60, int(request.get('max_iter', 20))))
        optimizer = str(request.get('optimizer', 'COBYLA')).strip()
        opt_norm = optimizer.lower()

        supported = {'cobyla', 'spsa', 'parameter-shift', 'gradientdescent', 'nelder-mead'}
        if opt_norm not in supported:
            raise ValueError(f"Unsupported optimizer '{optimizer}'. Choose one of: COBYLA, SPSA, Parameter-Shift, Nelder-Mead.")

        rng = random.Random(seed)
        t0 = rng.uniform(0.2, math.pi)
        t1 = rng.uniform(0.2, math.pi)
        best_e = self._eval_variational_energy(mode, t0, t1)
        best_p = [t0, t1]

        history: List[Dict[str, Any]] = [
            {'iteration': 0, 'energy': float(best_e), 'params': [round(t0, 5), round(t1, 5)]}
        ]

        if opt_norm == 'spsa':
            a, c = 0.5, 0.18
            alpha, gamma = 0.602, 0.101
            p0, p1 = t0, t1
            for k in range(1, max_iter + 1):
                ak = a / ((k + 1.0) ** alpha)
                ck = c / ((k + 1.0) ** gamma)
                d0 = rng.choice([-1.0, 1.0])
                d1 = rng.choice([-1.0, 1.0])
                e_plus = self._eval_variational_energy(mode, p0 + ck * d0, p1 + ck * d1)
                e_minus = self._eval_variational_energy(mode, p0 - ck * d0, p1 - ck * d1)
                diff = (e_plus - e_minus) / (2.0 * ck)
                p0 -= ak * (diff / d0)
                p1 -= ak * (diff / d1)
                e = self._eval_variational_energy(mode, p0, p1)
                if e < best_e:
                    best_e = e
                    best_p = [p0, p1]
                history.append({
                    'iteration': k,
                    'energy': float(e),
                    'params': [round(p0, 5), round(p1, 5)],
                })
        elif opt_norm in ('parameter-shift', 'gradientdescent'):
            lr = 0.45
            shift = math.pi / 2.0
            p0, p1 = t0, t1
            for step in range(1, max_iter + 1):
                g0 = 0.5 * (
                    self._eval_variational_energy(mode, p0 + shift, p1)
                    - self._eval_variational_energy(mode, p0 - shift, p1)
                )
                g1 = 0.5 * (
                    self._eval_variational_energy(mode, p0, p1 + shift)
                    - self._eval_variational_energy(mode, p0, p1 - shift)
                )
                p0 -= lr * g0
                p1 -= lr * g1
                e = self._eval_variational_energy(mode, p0, p1)
                if e < best_e:
                    best_e = e
                    best_p = [p0, p1]
                history.append({
                    'iteration': step,
                    'energy': float(e),
                    'params': [round(p0, 5), round(p1, 5)],
                })
                lr *= 0.94
        else:
            scipy_method = 'COBYLA' if opt_norm == 'cobyla' else 'Nelder-Mead'
            step_counter = [0]

            def _obj(vec):
                nonlocal best_e, best_p
                val = self._eval_variational_energy(mode, float(vec[0]), float(vec[1]))
                step_counter[0] += 1
                if val < best_e:
                    best_e = val
                    best_p = [float(vec[0]), float(vec[1])]
                if step_counter[0] <= max_iter:
                    history.append({
                        'iteration': step_counter[0],
                        'energy': float(val),
                        'params': [round(float(vec[0]), 5), round(float(vec[1]), 5)],
                    })
                return val

            minimize(_obj, [t0, t1], method=scipy_method, options={'maxiter': max_iter})

        # 1D parameter sweep varying theta0 in [0, 2*pi] with fixed best theta1
        sweep_n = 21
        sweep = []
        for i in range(sweep_n):
            ang = (2.0 * math.pi * i) / (sweep_n - 1)
            sweep.append({
                'theta': round(ang, 4),
                'energy': float(self._eval_variational_energy(mode, ang, best_p[1])),
            })

        # 2D landscape grid (9x9) in [0, pi] x [0, pi]
        grid_n = 9
        vals = [round((math.pi * i) / (grid_n - 1), 4) for i in range(grid_n)]
        z_grid = [
            [float(self._eval_variational_energy(mode, xv, yv)) for yv in vals]
            for xv in vals
        ]

        return {
            'mode': mode,
            'optimizer': optimizer,
            'seed': seed,
            'history': history,
            'sweep': sweep,
            'landscape': {
                'x_vals': vals,
                'y_vals': vals,
                'z_grid': z_grid,
            },
            'best_energy': float(best_e),
            'best_params': [round(float(x), 5) for x in best_p],
            'success': True,
        }

    def _handle_hardware(self, request: Dict) -> Dict:
        return {'hardware': list(self.hardware_registry.values())}

    def _handle_list_jobs(self, request: Dict) -> Dict:
        with self._lock:
            combined: Dict[str, Dict] = {}
            if self._job_queue is not None:
                try:
                    for row in self._job_queue.list_jobs(limit=50):
                        jid = row['job_id']
                        combined[jid] = {
                            'job_id': jid,
                            'backend': row.get('backend_name', 'abirqu_simulator'),
                            'shots': row.get('shots', 1024),
                            'status': 'cancelled' if row.get('state') == 'canceled' else row.get('state', 'completed'),
                            'created_at': row.get('created_at', 0),
                            'progress': 1.0 if row.get('state') == 'completed' else 0.0,
                            'persistent': True,
                        }
                except Exception:
                    pass
            for jid, j in self.jobs.items():
                d = j.to_dict()
                d['persistent'] = False
                combined[jid] = d
            sorted_jobs = sorted(combined.values(), key=lambda x: x.get('created_at', 0), reverse=True)
            return {'jobs': sorted_jobs}

    def get_hardware(self) -> List[Dict]:
        return list(self.hardware_registry.values())

    def get_job(self, job_id: str) -> Optional[QuantumJob]:
        return self.jobs.get(job_id)

    def get_all_jobs(self) -> List[QuantumJob]:
        return list(self.jobs.values())

    def _log_event(self, event_type: str, data: Dict):
        self._event_log.append({
            'type': event_type,
            'data': data,
            'timestamp': time.time(),
        })

    def get_event_log(self) -> List[Dict]:
        return list(self._event_log)

    def get_stats(self) -> Dict:
        with self._lock:
            statuses = {}
            for job in self.jobs.values():
                s = job.status.value
                statuses[s] = statuses.get(s, 0) + 1
        return {
            'total_jobs': len(self.jobs),
            'statuses': statuses,
            'hardware_count': len(self.hardware_registry),
            'is_running': self._running,
            'events_logged': len(self._event_log),
        }
