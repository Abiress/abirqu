"""
NumPy-accelerated quantum simulator for AbirQu.
Simple but correct implementation.
"""
from typing import Dict

import numpy as np

# Gate matrices
_H = np.array([[1, 1], [1, -1]], dtype=np.complex128) / np.sqrt(2)
_X = np.array([[0, 1], [1, 0]], dtype=np.complex128)
_Y = np.array([[0, -1j], [1j, 0]], dtype=np.complex128)
_Z = np.array([[1, 0], [0, -1]], dtype=np.complex128)
_S = np.array([[1, 0], [0, 1j]], dtype=np.complex128)
_T = np.array([[1, 0], [0, np.exp(1j * np.pi / 4)]], dtype=np.complex128)


def counts_from_probabilities(probs: Dict[str, float], shots: int, seed=None) -> Dict[str, int]:
    """Sample measurement counts from state probabilities.

    Args:
        probs: Mapping of bitstring -> probability (as returned by
            ``NumPySimulator.run_circuit``).  Unnormalised or zero vectors
            are handled gracefully.
        shots: Number of measurement shots.
        seed: Optional seed for reproducible sampling.

    Returns:
        Mapping of bitstring -> number of times measured.
    """
    states = list(probs.keys())
    if not states:
        return {}

    rng = np.random.default_rng(seed)
    p = np.array([probs[k] for k in states], dtype=float)
    total = p.sum()
    if total <= 0.0:
        p = np.full(len(states), 1.0 / len(states))
    else:
        p = p / total

    draws = rng.choice(len(states), size=int(shots), p=p)
    counts: Dict[str, int] = {}
    for d in draws:
        bitstring = states[int(d)]
        counts[bitstring] = counts.get(bitstring, 0) + 1
    return counts


class NumPySimulator:
    """
    Pure-Python/NumPy state-vector simulator.
    Uses explicit loops for correctness. Performance is O(n * 2^n).
    """

    def __init__(self, num_qubits: int):
        self.n = num_qubits
        self.state = np.zeros(2**num_qubits, dtype=np.complex128)
        self.state[0] = 1.0

    def _apply_1q(self, gate: np.ndarray, qubit: int):
        """Apply 2x2 gate to single qubit using vectorized tensor view."""
        ax = self.n - 1 - qubit
        tensor = self.state.reshape((2,) * self.n)
        moved = np.moveaxis(tensor, ax, 0)
        v0 = moved[0].copy()
        v1 = moved[1].copy()
        moved[0] = gate[0, 0] * v0 + gate[0, 1] * v1
        moved[1] = gate[1, 0] * v0 + gate[1, 1] * v1

    def h(self, qubit: int):
        self._apply_1q(_H, qubit)

    def x(self, qubit: int):
        self._apply_1q(_X, qubit)

    def y(self, qubit: int):
        self._apply_1q(_Y, qubit)

    def z(self, qubit: int):
        self._apply_1q(_Z, qubit)

    def s(self, qubit: int):
        self._apply_1q(_S, qubit)

    def t(self, qubit: int):
        self._apply_1q(_T, qubit)

    def rx(self, qubit: int, theta: float):
        c, s = np.cos(theta/2), np.sin(theta/2)
        gate = np.array([[c, -1j*s], [-1j*s, c]], dtype=np.complex128)
        self._apply_1q(gate, qubit)

    def ry(self, qubit: int, theta: float):
        c, s = np.cos(theta/2), np.sin(theta/2)
        gate = np.array([[c, -s], [s, c]], dtype=np.complex128)
        self._apply_1q(gate, qubit)

    def rz(self, qubit: int, theta: float):
        gate = np.array([[np.exp(-1j*theta/2), 0],
                         [0, np.exp(1j*theta/2)]], dtype=np.complex128)
        self._apply_1q(gate, qubit)

    def cnot(self, control: int, target: int):
        """CNOT: if control=1, flip target."""
        if control == target:
            return
        ac = self.n - 1 - control
        at = self.n - 1 - target
        tensor = self.state.reshape((2,) * self.n)
        moved = np.moveaxis(tensor, (ac, at), (0, 1))
        tmp0 = moved[1, 0].copy()
        moved[1, 0] = moved[1, 1]
        moved[1, 1] = tmp0

    def cz(self, control: int, target: int):
        """CZ: if both control and target are 1, multiply by -1."""
        if control == target:
            ac = self.n - 1 - control
            tensor = self.state.reshape((2,) * self.n)
            np.moveaxis(tensor, ac, 0)[1] *= -1
            return
        ac = self.n - 1 - control
        at = self.n - 1 - target
        tensor = self.state.reshape((2,) * self.n)
        np.moveaxis(tensor, (ac, at), (0, 1))[1, 1] *= -1

    def toffoli(self, c1: int, c2: int, target: int):
        """Toffoli: if both controls are 1, flip target."""
        ac1 = self.n - 1 - c1
        ac2 = self.n - 1 - c2
        at = self.n - 1 - target
        tensor = self.state.reshape((2,) * self.n)
        moved = np.moveaxis(tensor, (ac1, ac2, at), (0, 1, 2))
        tmp = moved[1, 1, 0].copy()
        moved[1, 1, 0] = moved[1, 1, 1]
        moved[1, 1, 1] = tmp

    def swap(self, q0: int, q1: int):
        """SWAP: exchange q0 and q1."""
        if q0 == q1:
            return
        a0 = self.n - 1 - q0
        a1 = self.n - 1 - q1
        tensor = self.state.reshape((2,) * self.n)
        moved = np.moveaxis(tensor, (a0, a1), (0, 1))
        tmp = moved[0, 1].copy()
        moved[0, 1] = moved[1, 0]
        moved[1, 0] = tmp

    def run_circuit(self, circuit) -> Dict[str, float]:
        """Execute a full Circuit object."""
        for gate in getattr(circuit, 'gates', []):
            name = gate.name.upper()
            qubits = gate.qubits
            params = getattr(gate, 'params', []) or []

            if len(qubits) == 1:
                q = qubits[0]
                if name == 'H':
                    self.h(q)
                elif name == 'X':
                    self.x(q)
                elif name == 'Y':
                    self.y(q)
                elif name == 'Z':
                    self.z(q)
                elif name == 'S':
                    self.s(q)
                elif name == 'T':
                    self.t(q)
                elif name == 'RX':
                    self.rx(q, params[0])
                elif name == 'RY':
                    self.ry(q, params[0])
                elif name == 'RZ':
                    self.rz(q, params[0])
            elif len(qubits) == 2:
                c, t = qubits[0], qubits[1]
                if name in ['CNOT', 'CX']:
                    self.cnot(c, t)
                elif name == 'CZ':
                    self.cz(c, t)
                elif name == 'SWAP':
                    self.swap(c, t)
            elif len(qubits) == 3:
                if name == 'TOFFOLI':
                    self.toffoli(qubits[0], qubits[1], qubits[2])
            else:
                # Custom multi-qubit gate: apply matrix directly
                matrix = getattr(gate, 'matrix', None)
                if matrix is not None:
                    self._apply_custom_unitary(matrix, qubits)

        return self.get_probabilities()

    def get_probabilities(self) -> Dict[str, float]:
        probs = np.abs(self.state) ** 2
        idx = np.flatnonzero(probs > 1e-15)
        return {
            format(int(i), f'0{self.n}b'): float(probs[i])
            for i in idx
        }

    def get_state_vector(self) -> np.ndarray:
        return self.state.copy()

    def _apply_custom_unitary(self, matrix: np.ndarray, qubits: list):
        """Apply an arbitrary unitary matrix to specified qubits.

        Vectorised implementation: the gate acts on the subspace spanned
        by ``qubits`` (subspace bit ``j`` = state qubit ``qubits[j]``);
        the state tensor is permuted so those axes are leading, then the
        matrix is applied as one batched matmul.
        """
        n_qubits = len(qubits)
        dim = 2 ** n_qubits

        if matrix.shape != (dim, dim):
            raise ValueError(f"Unitary matrix shape {matrix.shape} doesn't match {n_qubits} qubits")

        n = self.n
        if n_qubits == n and list(qubits) == list(range(n)):
            # Gate covers the whole register: single dense matmul
            self.state = matrix @ self.state
            return

        tensor = self.state.reshape((2,) * n)
        # qubit q corresponds to tensor axis n - 1 - q (qubit q = index bit q);
        # after moveaxis, moved axis j = matrix bit j (subspace LSB-first).
        axes = [n - 1 - q for q in qubits]
        moved = np.moveaxis(tensor, axes, list(range(n_qubits)))

        k = n_qubits
        rest = moved.shape[k:]
        # Row-major flatten is MSB-first over the leading axes, so reverse
        # them once to make the row index match the matrix convention
        # (row bit p = matrix bit p).
        rev = list(range(k - 1, -1, -1))
        perm = rev + list(range(k, k + len(rest)))
        sub = moved.reshape((2,) * k + rest).transpose(perm)
        flat = sub.reshape(dim, -1)
        out = matrix @ flat

        # Write back with the same reversal so axis j again holds matrix bit j
        moved[:] = out.reshape((2,) * k + rest).transpose(perm)
