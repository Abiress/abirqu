"""Task E3: Fault-tolerant quantum resource estimator for cryptographic primitives.

All outputs are literature-based analytic planning estimates (``estimate_only=True``)
and always include the underlying hardware/surface-code ``assumptions`` table:
  - Physical gate error rate ``p``
  - Surface-code cycle time (microseconds)
  - Surface-code distance ``d``
  - Magic-state reaction time (microseconds)
  - Reference publication

Primary references:
  - RSA (Shor): Gidney & Ekera, "How to factor 2048 bit RSA integers in 8 hours
    using 20 million noisy qubits", Quantum 5, 433 (2021).
  - ECC (Shor / ECDLP): Roetteler, Naehrig, Svore & Lauter, "Quantum resource
    estimates for computing elliptic curve discrete logarithms", ASIACRYPT 2017.
  - AES (Grover): Jaques, Naehrig, Roetteler & Virdia, "Implementing Grover
    oracles for quantum key search on AES and LowMC", EUROCRYPT 2020; Grassl et
    al., PQCrypto 2016.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict


@dataclass(frozen=True)
class FaultTolerantAssumptions:
    physical_error_rate: float = 1e-3
    code_cycle_us: float = 1.0
    surface_code_distance: int = 27
    reaction_time_us: float = 10.0
    routing_overhead_factor: float = 1.5
    reference_paper: str = "Gidney & Ekera, Quantum 5, 433 (2021)"

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class QuantumResourceEstimate:
    algorithm: str
    key_bits: int
    logical_qubits: int
    physical_qubits: int
    toffoli_or_t_gates: float
    estimated_runtime_hours: float
    nist_ir_8547_status: str
    assumptions: Dict[str, Any]
    estimate_only: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    def to_markdown(self) -> str:
        """Render estimate and mandatory assumptions table."""
        a = self.assumptions
        return "\n".join(
            [
                f"### Quantum Resource Estimate: {self.algorithm}-{self.key_bits} (Estimate Only)",
                "",
                "| Metric | Value |",
                "|---|---|",
                f"| Estimate Only | `{self.estimate_only}` |",
                f"| NIST IR 8547 | {self.nist_ir_8547_status} |",
                f"| Logical qubits | {self.logical_qubits:,} |",
                f"| Physical qubits | {self.physical_qubits:,} |",
                f"| Toffoli / T-gate count | {self.toffoli_or_t_gates:.3e} |",
                f"| Expected runtime (hours) | {self.estimated_runtime_hours:.3e} |",
                "",
                "#### Explicit Hardware & Fault-Tolerance Assumptions",
                "",
                "| Assumption | Value |",
                "|---|---|",
                f"| Physical gate error rate ($p$) | `{a['physical_error_rate']:.1e}` |",
                f"| Surface-code cycle time | `{a['code_cycle_us']} us` |",
                f"| Surface-code distance ($d$) | `{a['surface_code_distance']}` |",
                f"| Reaction time | `{a['reaction_time_us']} us` |",
                f"| Routing / factory overhead | `{a['routing_overhead_factor']}x` |",
                f"| Reference | {a['reference_paper']} |",
            ]
        )


def _physical_per_logical(distance: int) -> int:
    # Rotated planar surface code uses 2 * d^2 physical qubits per logical patch.
    return 2 * (distance ** 2)


def _adjust_distance_for_error_rate(base_d: int, p: float) -> int:
    if p <= 0 or p >= 1e-2:
        raise ValueError("physical_error_rate must be in (0, 1e-2)")
    # Threshold ~1e-2: logical error scales ~ (100 * p)^((d+1)/2).
    if p == 1e-3:
        return base_d
    scale = math.log(0.1) / math.log(100.0 * p)
    return max(15, int(math.ceil(base_d * max(0.7, scale))) | 1)


def estimate_rsa_resources(
    key_bits: int = 2048,
    *,
    physical_error_rate: float = 1e-3,
    code_cycle_us: float = 1.0,
    reaction_time_us: float = 10.0,
) -> QuantumResourceEstimate:
    """Estimate physical qubits and runtime to factor an RSA-``key_bits`` modulus."""
    if key_bits < 512:
        raise ValueError("key_bits must be >= 512 for RSA resource estimation")

    d = _adjust_distance_for_error_rate(27, physical_error_rate)
    logical = int(round(6189 * (key_bits / 2048.0)))
    toffoli = 2.7e9 * ((key_bits / 2048.0) ** 3)

    # Baseline Gidney & Ekera 2021: at 2048-bit (d=27, cycle=1us, reaction=10us), ~20M physical qubits & ~8.0 hours.
    patch_qubits = logical * _physical_per_logical(d)
    # Include distillation factory (~11M baseline at d=27 scaled modestly with key size).
    factory_qubits = int(round(20_000_000 * (logical / 6189.0) * (_physical_per_logical(d) / _physical_per_logical(27)))) - patch_qubits
    physical = max(patch_qubits + max(factory_qubits, int(0.5 * patch_qubits)), 1)
    hours = 8.0 * ((key_bits / 2048.0) ** 3) * (code_cycle_us / 1.0) * (0.5 + 0.5 * (reaction_time_us / 10.0))

    assumptions = FaultTolerantAssumptions(
        physical_error_rate=physical_error_rate,
        code_cycle_us=code_cycle_us,
        surface_code_distance=d,
        reaction_time_us=reaction_time_us,
        routing_overhead_factor=1.5,
        reference_paper="Gidney & Ekera, Quantum 5, 433 (2021)",
    ).to_dict()

    return QuantumResourceEstimate(
        algorithm="RSA",
        key_bits=key_bits,
        logical_qubits=logical,
        physical_qubits=physical,
        toffoli_or_t_gates=toffoli,
        estimated_runtime_hours=hours,
        nist_ir_8547_status="Deprecated after 2030, disallowed after 2035",
        assumptions=assumptions,
        estimate_only=True,
    )


def estimate_ecc_resources(
    curve_bits: int = 256,
    *,
    physical_error_rate: float = 1e-3,
    code_cycle_us: float = 1.0,
    reaction_time_us: float = 10.0,
) -> QuantumResourceEstimate:
    """Estimate resources for elliptic curve discrete logarithm (Roetteler et al. 2017)."""
    if curve_bits < 160:
        raise ValueError("curve_bits must be >= 160 for ECC resource estimation")

    d = _adjust_distance_for_error_rate(29, physical_error_rate)
    # Roetteler et al. ASIACRYPT 2017: 9*n + 2*ceil(log2(n)) + 10 logical qubits; 256-bit ~2330 logical qubits, ~1.26e11 T/Toffoli ops.
    logical = 9 * curve_bits + 2 * int(math.ceil(math.log2(curve_bits))) + 10
    toffoli = 1.26e11 * ((curve_bits / 256.0) ** 3)
    physical = int(round(logical * _physical_per_logical(d) * 1.5))
    # Approximate sequential layer execution from reaction + code cycle rate.
    hours = (toffoli / (1.0e8 / (code_cycle_us * max(1.0, reaction_time_us / 10.0)))) / 3600.0

    assumptions = FaultTolerantAssumptions(
        physical_error_rate=physical_error_rate,
        code_cycle_us=code_cycle_us,
        surface_code_distance=d,
        reaction_time_us=reaction_time_us,
        routing_overhead_factor=1.5,
        reference_paper="Roetteler, Naehrig, Svore & Lauter, ASIACRYPT 2017",
    ).to_dict()

    return QuantumResourceEstimate(
        algorithm="ECC",
        key_bits=curve_bits,
        logical_qubits=logical,
        physical_qubits=physical,
        toffoli_or_t_gates=toffoli,
        estimated_runtime_hours=hours,
        nist_ir_8547_status="Deprecated after 2030, disallowed after 2035",
        assumptions=assumptions,
        estimate_only=True,
    )


def estimate_symmetric_resources(
    key_bits: int = 128,
    *,
    algorithm: str = "AES",
    physical_error_rate: float = 1e-3,
    code_cycle_us: float = 1.0,
    reaction_time_us: float = 10.0,
) -> QuantumResourceEstimate:
    """Estimate Grover key-search resources for AES-128/192/256 (Jaques et al. 2020)."""
    if key_bits not in (128, 192, 256):
        raise ValueError("AES key_bits must be 128, 192, or 256")

    base_logical = {128: 2953, 192: 4449, 256: 6681}[key_bits]
    d = _adjust_distance_for_error_rate(35, physical_error_rate)
    # T-gate total ~ 2^((key_bits / 2) + 22) per Jaques et al. (2020) Grover oracle cost.
    t_gates = float(2.0 ** ((key_bits / 2.0) + 22.0))
    physical = int(round(base_logical * _physical_per_logical(d) * 1.5))
    # Even at 1 MHz logical op clock, 2^((k/2)+10) sequential depth spans astronomical time.
    seq_depth = 2.0 ** ((key_bits / 2.0) + 17.0)
    hours = (seq_depth * (reaction_time_us * 1e-6)) / 3600.0

    assumptions = FaultTolerantAssumptions(
        physical_error_rate=physical_error_rate,
        code_cycle_us=code_cycle_us,
        surface_code_distance=d,
        reaction_time_us=reaction_time_us,
        routing_overhead_factor=1.5,
        reference_paper="Jaques, Naehrig, Roetteler & Virdia, EUROCRYPT 2020",
    ).to_dict()

    return QuantumResourceEstimate(
        algorithm=algorithm.upper(),
        key_bits=key_bits,
        logical_qubits=base_logical,
        physical_qubits=physical,
        toffoli_or_t_gates=t_gates,
        estimated_runtime_hours=hours,
        nist_ir_8547_status="Quantum-resistant when key >= 256 bits (NIST / NSA CNSA 2.0)",
        assumptions=assumptions,
        estimate_only=True,
    )
