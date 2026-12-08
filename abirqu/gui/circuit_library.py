"""
AbirQu Circuit Library
Copyright 2026 Abir Maheshwari

Built-in parameterized algorithm library with explanations and verified expected results:
Bell, GHZ, QFT, Grover, Deutsch-Jozsa, Bernstein-Vazirani, Phase Estimation,
VQE, QAOA, Teleportation, and Error-Correction Codes.
"""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class CircuitTemplate:
    """A circuit template in the library."""
    template_id: str
    name: str
    description: str
    category: str
    num_qubits: int
    depth: int
    gates: List[Dict]
    tags: List[str]
    difficulty: str = 'beginner'  # 'beginner', 'intermediate', 'advanced'
    author: str = 'AbirQu'
    explanation: str = ''
    expected_result: str = ''
    parameterizable: bool = False
    param_defaults: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict:
        return {
            'template_id': self.template_id,
            'name': self.name,
            'description': self.description,
            'category': self.category,
            'num_qubits': self.num_qubits,
            'depth': self.depth,
            'gates': self.gates,
            'tags': self.tags,
            'difficulty': self.difficulty,
            'author': self.author,
            'explanation': self.explanation or self.description,
            'expected_result': self.expected_result,
            'parameterizable': self.parameterizable,
            'param_defaults': self.param_defaults,
        }


def build_parameterized_gates(template_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """Generate parameterized num_qubits and gates for standard algorithms."""
    tid = template_id.lower()
    n = int(params.get('num_qubits', 3))
    theta = float(params.get('theta', 0.785398))

    if tid == 'bell_state':
        return {
            'num_qubits': 2,
            'gates': [{'name': 'H', 'qubits': [0]}, {'name': 'CNOT', 'qubits': [0, 1]}],
            'expected_result': '50% |00⟩, 50% |11⟩ (entanglement=1.0)',
        }
    elif tid == 'ghz_state':
        n = max(2, min(12, n))
        gates = [{'name': 'H', 'qubits': [0]}] + [
            {'name': 'CNOT', 'qubits': [i, i + 1]} for i in range(n - 1)
        ]
        return {
            'num_qubits': n,
            'gates': gates,
            'expected_result': f"50% |{'0'*n}⟩, 50% |{'1'*n}⟩",
        }
    elif tid == 'qft_3qubit':
        n = max(2, min(8, n))
        gates = []
        import math
        for j in range(n):
            gates.append({'name': 'H', 'qubits': [j]})
            for k in range(j + 1, n):
                ang = math.pi / (2 ** (k - j))
                gates.append({'name': 'Rz', 'qubits': [k], 'params': [ang]})
        for i in range(n // 2):
            gates.append({'name': 'SWAP', 'qubits': [i, n - 1 - i]})
        return {
            'num_qubits': n,
            'gates': gates,
            'expected_result': f'Uniform superposition amplitude 1/√{2**n} across {2**n} basis states',
        }
    elif tid == 'phase_estimation':
        # 2 counting qubits + 1 eigenstate |1> target (X on q2), controlled rotations + inverse QFT
        import math
        gates = [
            {'name': 'X', 'qubits': [2]},
            {'name': 'H', 'qubits': [0]},
            {'name': 'H', 'qubits': [1]},
            {'name': 'Rz', 'qubits': [1], 'params': [round(theta, 6)]},
            {'name': 'CZ', 'qubits': [0, 2]},
            {'name': 'H', 'qubits': [1]},
            {'name': 'SWAP', 'qubits': [0, 1]},
            {'name': 'Rz', 'qubits': [1], 'params': [round(-math.pi / 2, 6)]},
            {'name': 'H', 'qubits': [0]},
        ]
        return {
            'num_qubits': 3,
            'gates': gates,
            'expected_result': 'Phase bits concentrated on eigenphase estimate on counting register q[0..1]',
        }
    elif tid == 'vqe_ansatz':
        n = max(2, min(8, int(params.get('num_qubits', 2))))
        gates = []
        for q in range(n):
            gates.append({'name': 'Ry', 'qubits': [q], 'params': [round(theta, 6)]})
        for q in range(n - 1):
            gates.append({'name': 'CNOT', 'qubits': [q, q + 1]})
        for q in range(n):
            gates.append({'name': 'Rz', 'qubits': [q], 'params': [round(theta / 2.0, 6)]})
        return {
            'num_qubits': n,
            'gates': gates,
            'expected_result': 'Hardware-efficient Ry-CNOT-Rz variational ansatz ready for Hamiltonian expectation',
        }
    elif tid == 'qaoa_maxcut':
        n = max(2, min(8, int(params.get('num_qubits', 4))))
        gamma = float(params.get('theta', 0.85))
        beta = gamma * 0.5
        gates = [{'name': 'H', 'qubits': [q]} for q in range(n)]
        # Cost layer on cycle edges (i, (i+1)%n)
        for q in range(n):
            nxt = (q + 1) % n
            gates.append({'name': 'CNOT', 'qubits': [q, nxt]})
            gates.append({'name': 'Rz', 'qubits': [nxt], 'params': [round(2 * gamma, 6)]})
            gates.append({'name': 'CNOT', 'qubits': [q, nxt]})
        # Mixer layer
        for q in range(n):
            gates.append({'name': 'Rx', 'qubits': [q], 'params': [round(2 * beta, 6)]})
        return {
            'num_qubits': n,
            'gates': gates,
            'expected_result': 'High probability on alternating Max-Cut bitstrings (e.g. |0101...⟩ and |1010...⟩)',
        }
    elif tid == 'bernstein_vazirani':
        secret = str(params.get('secret', '101'))
        n_data = max(2, min(8, len(secret)))
        gates = [{'name': 'X', 'qubits': [n_data]}]
        for q in range(n_data + 1):
            gates.append({'name': 'H', 'qubits': [q]})
        for idx, ch in enumerate(secret[:n_data]):
            if ch == '1':
                gates.append({'name': 'CNOT', 'qubits': [idx, n_data]})
        for q in range(n_data):
            gates.append({'name': 'H', 'qubits': [q]})
        return {
            'num_qubits': n_data + 1,
            'gates': gates,
            'expected_result': f"Deterministic recovery of hidden secret '{secret}' on data qubits",
        }
    return {}


class CircuitLibraryPanel:
    """Circuit library with built-in templates and user circuits."""

    def __init__(self):
        self.templates: Dict[str, CircuitTemplate] = {}
        self.user_circuits: Dict[str, CircuitTemplate] = {}
        self.categories = set()
        self._callbacks = []
        self._register_builtin_circuits()

    def _register_builtin_circuits(self):
        builtins = [
            CircuitTemplate(
                template_id='bell_state',
                name='Bell State',
                description='Creates a Bell pair (|00⟩ + |11⟩) / √2',
                category='Fundamental',
                num_qubits=2,
                depth=2,
                gates=[
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'CNOT', 'qubits': [0, 1]},
                ],
                tags=['entanglement', 'bell', 'basic'],
                difficulty='beginner',
                explanation='Hadamard places q[0] into equal superposition, then CNOT entangles q[1] with q[0].',
                expected_result='50% |00⟩, 50% |11⟩ (zero |01⟩/|10⟩)',
            ),
            CircuitTemplate(
                template_id='ghz_state',
                name='GHZ State',
                description='N-qubit GHZ state: (|000...0⟩ + |111...1⟩) / √2',
                category='Fundamental',
                num_qubits=5,
                depth=5,
                gates=[
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'CNOT', 'qubits': [0, 1]},
                    {'name': 'CNOT', 'qubits': [1, 2]},
                    {'name': 'CNOT', 'qubits': [2, 3]},
                    {'name': 'CNOT', 'qubits': [3, 4]},
                ],
                tags=['entanglement', 'ghz', 'multi-qubit'],
                difficulty='beginner',
                explanation='Greenberger-Horne-Zeilinger multipartite maximally entangled state generalized to N qubits.',
                expected_result='50% |0...0⟩, 50% |1...1⟩',
                parameterizable=True,
                param_defaults={'num_qubits': 5},
            ),
            CircuitTemplate(
                template_id='quantum_teleportation',
                name='Quantum Teleportation',
                description='Teleports an arbitrary state from q0 to q2',
                category='Algorithms',
                num_qubits=3,
                depth=7,
                gates=[
                    {'name': 'Ry', 'qubits': [0], 'params': [0.785]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'CNOT', 'qubits': [1, 2]},
                    {'name': 'CNOT', 'qubits': [0, 1]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'CNOT', 'qubits': [1, 2]},
                    {'name': 'CZ', 'qubits': [0, 2]},
                ],
                tags=['teleportation', 'entanglement', 'communication'],
                difficulty='intermediate',
                explanation='Shares a Bell pair on q[1..2], entangles message q[0] with q[1], and applies receiver X/Z corrections onto q[2].',
                expected_result='Output marginal on q[2] reproduces initial state prepared on q[0]',
            ),
            CircuitTemplate(
                template_id='deutsch_jozsa',
                name='Deutsch-Jozsa',
                description='Determines if a function is constant or balanced in 1 oracle query',
                category='Algorithms',
                num_qubits=3,
                depth=4,
                gates=[
                    {'name': 'X', 'qubits': [2]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'H', 'qubits': [2]},
                    {'name': 'CNOT', 'qubits': [0, 2]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                ],
                tags=['oracle', 'decision', 'quantum-advantage'],
                difficulty='intermediate',
                explanation='Phase kickback from ancilla q[2] reveals balanced vs constant parity via destructive interference on |00⟩.',
                expected_result='Balanced oracle gives non-zero input register state (|10...⟩)',
            ),
            CircuitTemplate(
                template_id='grover_2qubit',
                name="Grover's Search (2-qubit)",
                description="Searches for |11⟩ in 4 items with 1 iteration",
                category='Algorithms',
                num_qubits=2,
                depth=6,
                gates=[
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
                tags=['search', 'amplitude-amplification', 'oracle'],
                difficulty='intermediate',
                explanation='Phase oracle marks |11⟩, followed by Grover diffusion operator inverting amplitudes about the mean.',
                expected_result='100% probability on target state |11⟩',
            ),
            CircuitTemplate(
                template_id='qft_3qubit',
                name='Quantum Fourier Transform (QFT)',
                description='QFT on 3 qubits (parameterizable)',
                category='Algorithms',
                num_qubits=3,
                depth=6,
                gates=[
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'Rz', 'qubits': [1], 'params': [1.5708]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'Rz', 'qubits': [2], 'params': [0.7854]},
                    {'name': 'Rz', 'qubits': [2], 'params': [1.5708]},
                    {'name': 'H', 'qubits': [2]},
                    {'name': 'SWAP', 'qubits': [0, 2]},
                ],
                tags=['qft', 'fourier', 'phase-estimation'],
                difficulty='advanced',
                explanation='Applies Hadamards and controlled phase rotations across qubits followed by bit-reversal SWAPs.',
                expected_result='Uniform amplitude magnitude 1/√(2^n) with structured phase progression',
                parameterizable=True,
                param_defaults={'num_qubits': 3},
            ),
            CircuitTemplate(
                template_id='phase_estimation',
                name='Quantum Phase Estimation (QPE)',
                description='Estimates eigenphase of unitary operator onto counting register',
                category='Algorithms',
                num_qubits=3,
                depth=7,
                gates=build_parameterized_gates('phase_estimation', {'theta': 0.785398})['gates'],
                tags=['qpe', 'eigenvalue', 'shor'],
                difficulty='advanced',
                explanation='Uses controlled unitary powers and inverse QFT on counting register to read out eigenphase.',
                expected_result='Counting qubits peak at binary approximation of eigenphase θ/(2π)',
                parameterizable=True,
                param_defaults={'theta': 0.7854},
            ),
            CircuitTemplate(
                template_id='bernstein_vazirani',
                name='Bernstein-Vazirani',
                description='Finds hidden bitstring s in one oracle query',
                category='Algorithms',
                num_qubits=4,
                depth=3,
                gates=[
                    {'name': 'X', 'qubits': [3]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'H', 'qubits': [2]},
                    {'name': 'H', 'qubits': [3]},
                    {'name': 'CNOT', 'qubits': [0, 3]},
                    {'name': 'CNOT', 'qubits': [2, 3]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'H', 'qubits': [2]},
                ],
                tags=['oracle', 'hidden-subgroup', 'bernstein-vazirani'],
                difficulty='intermediate',
                explanation='Parallel Hadamards + inner-product CNOT oracle recover hidden string s=101 in O(1) queries.',
                expected_result="Data qubits q[0..2] deterministically output hidden string |101⟩",
            ),
            CircuitTemplate(
                template_id='vqe_ansatz',
                name='VQE Hardware-Efficient Ansatz',
                description='Variational Ry-CNOT-Rz ansatz for molecular ground-state estimation',
                category='Variational',
                num_qubits=2,
                depth=3,
                gates=build_parameterized_gates('vqe_ansatz', {'num_qubits': 2, 'theta': 0.7854})['gates'],
                tags=['vqe', 'variational', 'chemistry'],
                difficulty='intermediate',
                explanation='Alternates parameterized single-qubit rotations with linear CNOT entanglers for ground-state search.',
                expected_result='Continuous variational wave-function controlled by angle θ',
                parameterizable=True,
                param_defaults={'num_qubits': 2, 'theta': 0.7854},
            ),
            CircuitTemplate(
                template_id='qaoa_maxcut',
                name='QAOA Max-Cut (p=1)',
                description='Quantum Approximate Optimization Algorithm for graph Max-Cut',
                category='Variational',
                num_qubits=4,
                depth=7,
                gates=build_parameterized_gates('qaoa_maxcut', {'num_qubits': 4, 'theta': 0.85})['gates'],
                tags=['qaoa', 'maxcut', 'optimization'],
                difficulty='intermediate',
                explanation='Alternates problem cost separator exp(-iγH_C) and transverse-field mixer exp(-iβH_M).',
                expected_result='Biases probability toward alternating partitions |0101⟩ and |1010⟩',
                parameterizable=True,
                param_defaults={'num_qubits': 4, 'theta': 0.85},
            ),
            CircuitTemplate(
                template_id='bit_flip_code',
                name='3-Qubit Bit-Flip Code (QEC)',
                description='Encodes logical qubit against single X bit-flip errors',
                category='QEC',
                num_qubits=3,
                depth=2,
                gates=[
                    {'name': 'CNOT', 'qubits': [0, 1]},
                    {'name': 'CNOT', 'qubits': [0, 2]},
                ],
                tags=['error-correction', 'bit-flip', 'qec'],
                difficulty='beginner',
                explanation='Maps α|0⟩+β|1⟩ → α|000⟩+β|111⟩ so any single-qubit X flip is detected by parity checks.',
                expected_result='Codeword subspace spanned by |000⟩ and |111⟩',
            ),
            CircuitTemplate(
                template_id='phase_flip_code',
                name='3-Qubit Phase-Flip Code (QEC)',
                description='Encodes logical qubit against single Z phase-flip errors',
                category='QEC',
                num_qubits=3,
                depth=4,
                gates=[
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'H', 'qubits': [2]},
                    {'name': 'CNOT', 'qubits': [0, 1]},
                    {'name': 'CNOT', 'qubits': [0, 2]},
                    {'name': 'H', 'qubits': [0]},
                    {'name': 'H', 'qubits': [1]},
                    {'name': 'H', 'qubits': [2]},
                ],
                tags=['error-correction', 'phase-flip', 'qec'],
                difficulty='beginner',
                explanation='Encodes into Hadamard-rotated |+++⟩ / |---⟩ basis to protect against single-qubit Z phase flips.',
                expected_result='Zero-error state returns |000⟩ on logical |0_L⟩',
            ),
        ]
        for c in builtins:
            self.templates[c.template_id] = c
            self.categories.add(c.category)

    def on(self, event: str, callback):
        self._callbacks.append((event, callback))

    def _emit(self, event: str, data: Any):
        for ev, cb in self._callbacks:
            if ev == event:
                try:
                    cb(data)
                except Exception:
                    pass

    def get_template(self, template_id: str) -> Optional[CircuitTemplate]:
        return self.templates.get(template_id) or self.user_circuits.get(template_id)

    def generate_parameterized(self, template_id: str, params: Dict[str, Any]) -> Dict[str, Any]:
        generated = build_parameterized_gates(template_id, params)
        if generated:
            return generated
        t = self.get_template(template_id)
        if not t:
            raise KeyError(f"Template not found: {template_id}")
        return {
            'num_qubits': t.num_qubits,
            'gates': t.gates,
            'expected_result': t.expected_result,
        }

    def get_by_category(self, category: str) -> List[CircuitTemplate]:
        return [t for t in self.templates.values() if t.category == category]

    def search(self, query: str) -> List[CircuitTemplate]:
        query_lower = query.lower()
        results = []
        for t in list(self.templates.values()) + list(self.user_circuits.values()):
            if (query_lower in t.name.lower() or
                query_lower in t.description.lower() or
                any(query_lower in tag for tag in t.tags)):
                results.append(t)
        return results

    def save_user_circuit(self, template: CircuitTemplate):
        self.user_circuits[template.template_id] = template
        self.categories.add(template.category)
        self._emit('circuit_saved', template.to_dict())

    def delete_user_circuit(self, template_id: str) -> bool:
        if template_id in self.user_circuits:
            del self.user_circuits[template_id]
            self._emit('circuit_deleted', template_id)
            return True
        return False

    def get_categories(self) -> List[str]:
        return sorted(self.categories)

    def get_render_data(self) -> Dict:
        builtin = [t.to_dict() for t in self.templates.values()]
        user = [t.to_dict() for t in self.user_circuits.values()]
        return {
            'builtin': builtin,
            'user': user,
            'categories': self.get_categories(),
            'total': len(self.templates) + len(self.user_circuits),
        }

    def __len__(self):
        return len(self.templates) + len(self.user_circuits)

    def __repr__(self):
        return f"CircuitLibraryPanel(templates={len(self.templates)}, user={len(self.user_circuits)})"
