"""
abirqu.gui.domain_handlers
===========================
Real wiring between the GUI/CLI and AbirQu's domain modules.

Every function here is a thin, deterministic wrapper around an existing
`abirqu` class or function. NOTHING in this file re-implements quantum
math — it only calls into the real SDK and converts inputs/outputs to
JSON-serializable dicts for the Rust <-> Python stdio bridge.

This is the template referenced in AbirQu-Studio-Build-Spec.md §7:
"abirqu_core must never re-implement quantum math ... all of that stays
in the abirqu package itself."

Each `handle_*` function:
  - takes a plain dict of params (already parsed from the incoming JSON request)
  - returns a plain JSON-serializable dict
  - raises on bad input; callers (server_headless.py) catch and wrap as
    {"status": "error", "error": str(e)}
"""

from __future__ import annotations

from typing import Any, Dict, List

import numpy as np


def _to_jsonable(obj: Any) -> Any:
    """Recursively convert numpy types/arrays into plain JSON-safe values."""
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _to_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_to_jsonable(v) for v in obj]
    return obj


# ─────────────────────────────────────────────────────────────────────────
# Chemistry — wraps abirqu.chemistry (MolecularData, PySCFHook, run_molecular_vqe)
# ─────────────────────────────────────────────────────────────────────────

def handle_chemistry_vqe(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      molecule: "H2" | "LiH" | "H2O"           (default "H2")
      basis: str                                (default "sto-3g")
      ansatz: "uccsd" | "hardware_efficient"    (default "uccsd")
      mapper: "jordan_wigner" | "bravyi_kitaev" | "parity"
      optimizer: str                            (default "cobyla")
      max_iterations: int                       (default 100)
      shots: int                                (default 4096)
    """
    from abirqu.chemistry.chemistry_integration import PySCFHook, run_molecular_vqe

    molecule = params.get("molecule", "H2")
    basis = params.get("basis", "sto-3g")
    ansatz = params.get("ansatz", "uccsd")
    mapper = params.get("mapper", "jordan_wigner")
    optimizer = params.get("optimizer", "cobyla")
    max_iterations = int(params.get("max_iterations", 100))
    shots = int(params.get("shots", 4096))

    hook = PySCFHook()
    mol_data = hook.run_calculation(molecule, basis=basis)

    result = run_molecular_vqe(
        mol_data,
        ansatz=ansatz,
        mapper=mapper,
        optimizer=optimizer,
        max_iterations=max_iterations,
        shots=shots,
    )

    return _to_jsonable({
        "molecule": molecule,
        "basis": basis,
        "ansatz": ansatz,
        "mapper": mapper,
        "n_electrons": mol_data.n_electrons,
        "n_orbitals": mol_data.n_orbitals,
        **result,  # energy, classical_energy, error, n_qubits, n_parameters, convergence
    })


# ─────────────────────────────────────────────────────────────────────────
# QEC — wraps abirqu.qec (codes, SyndromeDecoder, decoder)
# ─────────────────────────────────────────────────────────────────────────
#
# VERIFIED SUPPORT MATRIX (tested live against abirqu.qec — 2026-07):
#
#   Code         | encode/syndrome | lookup decoder | mwpm decoder
#   -------------|-----------------|----------------|-------------
#   repetition   |       OK        |       OK       |      OK
#   bit_flip     |       OK        |       OK       |      OK
#   phase_flip   |       OK        |       OK       |      OK
#   shor         |       OK        |       OK       |      OK
#   steane       |       OK        |       OK       |      OK
#   surface      |       OK        |       OK       |      OK
#   color        |       OK        |     FAILS *    |    FAILS *
#   ldpc         |     FAILS **    |       n/a      |      n/a
#
#   * SyndromeDecoder._build_lookup() reads `code.num_stabilizers`, which
#     ColorCode does not expose (it has x_stabilizers/z_stabilizers instead).
#     This is an upstream API-consistency gap in abirqu/qec/decoder.py.
#   ** LDPCCode has no .encode() method at all — only bit_flip/phase_flip-
#      style codes and the ones above implement the common encode/syndrome
#      interface. LDPCCode looks like it's meant to be driven differently
#      (via its own parity_matrix workflow) — needs its own handler, not
#      this generic one.
#
#   BeliefPropagationDecoder, SurfaceCodeDecoder ("surface" decoder), and
#   GPUAcceleratedDecoder all have a DIFFERENT calling convention than
#   SyndromeDecoder/MWPMDecoder (they want a parity-check matrix and/or
#   return {'x_correction':..., 'z_correction':...} instead of a flat
#   correction vector) — wiring them requires a real per-decoder adapter,
#   not a generic "same shape" assumption. Deliberately left unimplemented
#   here rather than guessing the correction-vector layout and risking a
#   result that *looks* right but silently corrects the wrong qubits.

_QEC_CODES = {
    "repetition": "RepetitionCode",
    "bit_flip": "BitFlipCode",
    "phase_flip": "PhaseFlipCode",
    "shor": "ShorCode",
    "steane": "SteaneCode",
    "surface": "RotatedSurfaceCode",
    # "color" and "ldpc" intentionally omitted — see support matrix above.
}

# Codes whose constructor accepts a size/distance parameter.
_QEC_SIZE_PARAM = {
    "repetition": "n",
    "surface": "distance",
}

_QEC_DECODERS = {
    "lookup": "SyndromeDecoder",
    "mwpm": "MWPMDecoder",
    # "belief_propagation", "surface", "gpu_bp" intentionally omitted —
    # see support matrix above.
}


def handle_qec_cycle(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Runs a full encode -> inject error -> compute syndrome -> decode -> verify cycle.

    params:
      code: one of _QEC_CODES keys           (default "steane")
      decoder: one of _QEC_DECODERS keys      (default "lookup")
      logical_state: 0 | 1                    (default 0)
      error_qubits: List[int]                 physical qubits to flip (default [])
      size: int                                distance (surface) or n (repetition);
                                                ignored for fixed-size codes
    """
    import abirqu.qec as qec

    code_key = params.get("code", "steane")
    decoder_key = params.get("decoder", "lookup")
    logical_state = int(params.get("logical_state", 0))
    error_qubits: List[int] = params.get("error_qubits", [])
    size = params.get("size")

    if code_key not in _QEC_CODES:
        raise ValueError(f"Unknown or unsupported QEC code '{code_key}'. Options: {list(_QEC_CODES)}")
    if decoder_key not in _QEC_DECODERS:
        raise ValueError(f"Unknown or unsupported decoder '{decoder_key}'. Options: {list(_QEC_DECODERS)}")

    code_cls = getattr(qec, _QEC_CODES[code_key])
    decoder_cls = getattr(qec, _QEC_DECODERS[decoder_key])

    if code_key in _QEC_SIZE_PARAM and size:
        code = code_cls(**{_QEC_SIZE_PARAM[code_key]: int(size)})
    else:
        code = code_cls()

    encoded = code.encode(logical_state)
    n_physical = encoded.shape[0]

    error = np.zeros(n_physical, dtype=int)
    for q in error_qubits:
        if 0 <= q < n_physical:
            error[q] = 1

    syndrome = code.compute_syndrome(error)
    decoder = decoder_cls(code=code)
    correction = decoder.decode(syndrome)

    residual_error = (error + correction) % 2
    corrected_clean = bool(np.all(residual_error == 0))

    overhead = code.get_overhead()

    return _to_jsonable({
        "code": code_key,
        "decoder": decoder_key,
        "logical_state": logical_state,
        "n_physical_qubits": n_physical,
        "injected_error_qubits": error_qubits,
        "syndrome": syndrome,
        "correction": correction,
        "corrected_successfully": corrected_clean,
        "overhead": overhead,
    })


def handle_qec_distill(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Runs magic-state distillation.

    params:
      state_type: "t" | "h"      (default "t")
      rounds: int                 (default 1)
      initial_fidelity: float     (default 0.9; "t" only)

    NOTE (found while wiring, not fixed here): HStateDistiller consistently
    returned fidelity 0.5000 in live testing regardless of a reasonable
    initial_fidelity input — that looks like a real bug/edge case in
    abirqu.qec.magic_state.HStateDistiller, not a wiring issue. This
    handler reports whatever the SDK actually returns rather than masking
    it, the same policy as the BB84 handler above.
    """
    import abirqu.qec as qec

    state_type = params.get("state_type", "t").lower()
    rounds = int(params.get("rounds", 1))

    if state_type == "t":
        factory = qec.TStateFactory(
            distillation_rounds=rounds,
            initial_fidelity=float(params.get("initial_fidelity", 0.9)),
        )
        produced = factory.produce(count=1)
        state = produced[0]
        return _to_jsonable({
            "state_type": "T",
            "rounds": rounds,
            "output_count": len(produced),
            "fidelity": state.fidelity if hasattr(state, "fidelity") else None,
            "success": len(produced) > 0,
        })

    elif state_type == "h":
        noisy = [qec.MagicState("H", 0.85, is_noisy=True) for _ in range(20)]
        distiller = qec.HStateDistiller(rounds=rounds)
        produced = distiller.distill(noisy)
        avg_fidelity = float(np.mean([s.fidelity for s in produced])) if produced else 0.0
        return _to_jsonable({
            "state_type": "H",
            "rounds": rounds,
            "output_count": len(produced),
            "fidelity": avg_fidelity,
            "success": len(produced) > 0,
        })

    else:
        raise ValueError(f"Unknown magic state type '{state_type}'. Options: t, h")


# ─────────────────────────────────────────────────────────────────────────
# Quantum Communication — wraps abirqu.quantum_communication (BB84Simulator, ...)
# ─────────────────────────────────────────────────────────────────────────

def handle_qcomm_bb84(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      distance_km: float          (default 50.0)
      num_bits: int                (default 1024)
      fiber_loss_db_km: float      (default 0.2)
      detector_efficiency: float   (default 0.9)
      dark_count_rate: float       (default 1e-6)
      misalignment: float          (default 0.01)
      seed: Optional[int]
      eavesdropper: bool           informational only — Eve's effect must be
                                    modeled upstream via misalignment/error-rate
                                    inputs; the simulator itself does not take
                                    an "eavesdropper" flag directly.
    """
    from abirqu.quantum_communication import BB84Simulator

    sim = BB84Simulator(
        distance_km=float(params.get("distance_km", 50.0)),
        fiber_loss_db_km=float(params.get("fiber_loss_db_km", 0.2)),
        detector_efficiency=float(params.get("detector_efficiency", 0.9)),
        dark_count_rate=float(params.get("dark_count_rate", 1e-6)),
        misalignment=float(params.get("misalignment", 0.01)),
        seed=params.get("seed"),
    )
    result = sim.simulate(num_bits=int(params.get("num_bits", 1024)))
    return _to_jsonable(result)


# ─────────────────────────────────────────────────────────────────────────
# Cryptography / PQC — wraps abirqu.security post-quantum implementations
# ─────────────────────────────────────────────────────────────────────────

def _pqc_keychain():
    """Lazily return a shared KeychainCredentialStore instance for PQC secret keys."""
    from abirqu.hardware.keychain import KeychainCredentialStore

    if not hasattr(_pqc_keychain, "_store"):
        _pqc_keychain._store = KeychainCredentialStore(service_name="abirqu-pqc")
    return _pqc_keychain._store


def handle_pqc_keygen(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Generate a standards-compliant NIST PQC keypair via ``pqcrypto==1.0.0``
    (FIPS 203 ML-KEM, FIPS 204 ML-DSA, or FIPS 205 SLH-DSA).
    Secret keys are stored in the OS keychain and never returned over IPC.
    """
    import uuid
    from abirqu.security import MLDSA, MLKEM, SLHDSA

    scheme = str(params.get("scheme", "kyber")).lower()
    sec_level = params.get("security_level")

    if scheme in ("kyber", "kyber512", "kyber768", "kyber1024", "ml-kem", "ml-kem-512", "ml-kem-768", "ml-kem-1024"):
        lvl = int(sec_level) if sec_level in (512, 768, 1024) else (
            512 if "512" in scheme else 1024 if "1024" in scheme else 768
        )
        kem = MLKEM(lvl)
        kp = kem.generate_keypair()
        algo_name = kem.algorithm_name
        sk_bytes = kp.secret_key
        pk_bytes = kp.public_key
    elif scheme in ("dilithium", "dilithium2", "dilithium3", "dilithium5", "ml-dsa", "ml-dsa-44", "ml-dsa-65", "ml-dsa-87"):
        lvl = int(sec_level) if sec_level in (2, 3, 5, 44, 65, 87) else (
            65 if ("3" in scheme or "65" in scheme) else 87 if ("5" in scheme or "87" in scheme) else 44
        )
        dsa = MLDSA(lvl)
        kp = dsa.generate_keypair()
        algo_name = dsa.algorithm_name
        sk_bytes = kp.secret_key
        pk_bytes = kp.public_key
    elif scheme in ("sphincs", "sphincs+", "slh-dsa", "slh-dsa-sha2-128f", "slh-dsa-sha2-192f", "slh-dsa-sha2-256f"):
        lvl = int(sec_level) if sec_level in (128, 192, 256) else (
            192 if "192" in scheme else 256 if "256" in scheme else 128
        )
        slh = SLHDSA(lvl)
        kp = slh.generate_keypair()
        algo_name = slh.algorithm_name
        sk_bytes = kp.secret_key
        pk_bytes = kp.public_key
    else:
        raise ValueError(f"Unsupported PQC scheme: {scheme}")

    key_id = f"pqc_{algo_name.lower()}_{uuid.uuid4().hex[:12]}"
    store = _pqc_keychain()
    backend = store.set_secret(key_id, sk_bytes.hex())

    return {
        "scheme": algo_name,
        "algorithm": algo_name,
        "key_id": key_id,
        "keychain_backend": backend,
        "public_key_hex": pk_bytes.hex(),
        "public_key_bytes": len(pk_bytes),
        "secret_key_bytes": len(sk_bytes),
        "public_key_shape": [1, len(pk_bytes)],
        "secret_key_shape": [1, len(sk_bytes)],
        "public_key_preview": [list(pk_bytes[:32])],
    }


def handle_pqc_assess(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Runs the SDK's educational parameter-scale quantum-vulnerability estimator
    for the default lattice parameter set (Kyber768-class). NOT cryptographic software.
    """
    from abirqu.crypto import LatticeSimulation

    lat = LatticeSimulation()
    assessment = lat.quantum_vulnerability_assessment()
    return _to_jsonable(assessment)


# ─────────────────────────────────────────────────────────────────────────
# OSINT / Graph Optimization — wraps abirqu.osint
# ─────────────────────────────────────────────────────────────────────────

def handle_osint_graph(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      problem: "max_cut" | "mis" | "mvc" | "coloring" | "community" | "anomaly"
      nodes: int (default 8)
      edge_density: float (default 0.4)
      edges: Optional[List[Tuple[int,int]]] (custom edges, overrides density)
    """
    import abirqu.osint as osint

    problem = params.get("problem", "max_cut").lower()
    num_nodes = int(params.get("nodes", 8))
    edge_density = float(params.get("edge_density", 0.4))
    custom_edges = params.get("edges")

    rng = np.random.default_rng(42)

    if custom_edges:
        edges = [tuple(e) for e in custom_edges]
    else:
        edges = []
        for i in range(num_nodes):
            for j in range(i + 1, num_nodes):
                if rng.random() < edge_density:
                    edges.append((i, j))

    graph = osint.IntelligenceGraph()
    for i in range(num_nodes):
        graph.add_node(str(i), label=f"Node {i}")
    for i, j in edges:
        graph.add_edge(str(i), str(j))

    compiler = osint.GraphToIsingCompiler(graph)

    compile_methods = {
        "max_cut": compiler.compile_max_cut,
        "mis": compiler.compile_max_cut,  # MAX_INDEPENDENT_SET uses same formulation
        "mvc": compiler.compile_min_vertex_cover,
        "coloring": compiler.compile_max_cut,
        "community": compiler.compile_max_cut,
        "anomaly": compiler.compile_max_cut,
    }
    hamiltonian = compile_methods.get(problem, compiler.compile_max_cut)()

    qaoa_circuit = compiler.build_qaoa_circuit(hamiltonian, p=2)

    from abirqu.primitives.quantum_run import QuantumRun
    qaoa_circuit.measure_all()
    run = QuantumRun(qaoa_circuit, shots=512)
    counts = run.counts if run.counts else {}

    best_state = max(counts, key=counts.get) if counts else "0" * num_nodes
    cut_value = sum(1 for i in range(len(best_state)) if best_state[i] == '1')

    partition = "".join("A" if best_state[i] == '0' else "B" for i in range(min(len(best_state), num_nodes)))

    return _to_jsonable({
        "problem": problem,
        "num_nodes": num_nodes,
        "num_edges": len(edges),
        "edges": edges,
        "cut_value": cut_value,
        "partition": partition,
        "best_state": best_state,
        "hamiltonian_terms": len(hamiltonian) if isinstance(hamiltonian, list) else 0,
    })


# ─────────────────────────────────────────────────────────────────────────
# Quantum Communication — wraps abirqu.quantum_communication (CV-QKD, DI-QKD, etc.)
# ─────────────────────────────────────────────────────────────────────────

def handle_qcomm_cvqkd(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      num_symbols: int (default 1024)
      modulation_variance: float (default 4.0)
      excess_noise: float (default 0.1)
      transmittance: float (default 0.5)
    """
    from abirqu.quantum_communication.cv_qkd import CVQKDProtocol

    sim = CVQKDProtocol(
        num_symbols=int(params.get("num_symbols", 1024)),
        modulation_variance=float(params.get("modulation_variance", 4.0)),
        excess_noise=float(params.get("excess_noise", 0.1)),
        transmittance=float(params.get("transmittance", 0.5)),
    )
    result = sim.run()
    return _to_jsonable({
        "excess_noise": result.excess_noise,
        "channel_transmittance": result.channel_transmittance,
        "mutual_information": result.mutual_information,
        "secret_key_rate": result.secret_key_rate,
        "final_key_length": len(result.final_key) if result.final_key else 0,
        "secure": result.secret_key_rate > 0,
    })


def handle_qcomm_diqkd(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      num_rounds: int (default 1024)
      noise_level: float (default 0.05)
      detection_efficiency: float (default 0.95)
    """
    from abirqu.quantum_communication.di_qkd import DIQKDProtocol

    sim = DIQKDProtocol(
        num_rounds=int(params.get("num_rounds", 1024)),
        noise_level=float(params.get("noise_level", 0.05)),
        detection_efficiency=float(params.get("detection_efficiency", 0.95)),
    )
    result = sim.run()
    return _to_jsonable({
        "bell_violation": result.bell_violation,
        "chsh_parameter": result.chsh_parameter,
        "key_rate": result.key_rate,
        "error_rate": result.error_rate,
        "secure": result.secure,
        "final_key_length": len(result.final_key) if result.final_key else 0,
    })


def handle_qcomm_satellite(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Planning & educational satellite QKD link-budget simulator (PRNG only;
    not for operational cryptographic link protection).

    params:
      altitude_km: float (default 500)
      elevation_deg: float (default 90.0)
      num_pulses: float (default 1e6)
      detector_efficiency: float (default 0.9)
      atmospheric_transmission: float (default 0.3)
    """
    from abirqu.quantum_communication.satellite import SatelliteLink, SatelliteLinkBudgetPlanner

    link = SatelliteLink(
        altitude_km=float(params.get("altitude_km", 500)),
        elevation_deg=float(params.get("elevation_deg", 90.0)),
        atmospheric_transmission=float(params.get("atmospheric_transmission", 0.3)),
    )
    sim = SatelliteLinkBudgetPlanner(
        link=link,
        detector_efficiency=float(params.get("detector_efficiency", 0.9)),
        dark_count_rate=float(params.get("dark_count_rate", 1e-6)),
        intrinsic_qber=float(params.get("intrinsic_qber", 0.015)),
    )
    result = sim.simulate(num_pulses=float(params.get("num_pulses", 1e6)))
    return _to_jsonable({
        "distance_km": result.distance_km,
        "channel_loss_db": result.channel_loss_db,
        "detection_rate": result.detection_rate,
        "qber": result.qber,
        "key_rate": result.key_rate,
        "key_length": result.key_length,
        "within_key_rate_bound": result.within_key_rate_bound,
        "planning_estimate_viable": result.planning_estimate_viable,
        "planning_estimate_only": True,
        "link_budget": result.link_budget,
        "simulation_only": result.simulation_only,
        "unvalidated_against_mission": result.unvalidated_against_mission,
        "notice": "Planning and educational simulator only (unvalidated against mission data; use NIST PQC for link protection).",
    })


def handle_qcomm_repeater(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      total_distance_km: float (default 1000)
      num_segments: int (default 10)
    """
    from abirqu.quantum_communication.repeaters import QuantumRepeater

    sim = QuantumRepeater(
        total_distance_km=float(params.get("total_distance_km", 1000)),
        num_segments=int(params.get("num_segments", 10)),
    )
    result = sim.simulate()
    return _to_jsonable({
        "total_distance_km": result.total_distance_km,
        "num_segments": result.num_segments,
        "end_to_end_fidelity": result.end_to_end_fidelity,
        "key_rate": result.key_rate,
        "key_length": result.key_length,
        "latency_ms": result.latency_ms,
    })


def handle_qcomm_network(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    params:
      topology: "star" | "ring" | "mesh" (default "star")
      num_nodes: int (default 6)
      distance_km: float (default 100)
    """
    from abirqu.quantum_communication.network import QuantumNetwork, Topology

    topology_map = {
        "star": Topology.STAR,
        "ring": Topology.RING,
        "mesh": Topology.MESH,
    }
    topology = topology_map.get(params.get("topology", "star"), Topology.STAR)
    num_nodes = int(params.get("num_nodes", 6))

    sim = QuantumNetwork(
        num_nodes=num_nodes,
        topology=topology,
    )
    sim.add_random_links()
    result = sim.simulate()
    return _to_jsonable({
        "topology": params.get("topology", "star"),
        "num_nodes": num_nodes,
        "total_key_rate": getattr(result, "total_key_rate", 0),
        "average_fidelity": getattr(result, "average_fidelity", 0),
        "num_paths": len(getattr(result, "paths", [])),
    })


# ─────────────────────────────────────────────────────────────────────────
# Circuit Encryption — wraps abirqu.security.CircuitProtector
# ─────────────────────────────────────────────────────────────────────────

def handle_circuit_encrypt(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Encrypt a circuit using ML-KEM-768 (FIPS 203) + HKDF-SHA256 + AES-256-GCM.
    The recipient secret key is stored in the OS keychain (never returned over IPC).
    """
    import uuid
    from abirqu.circuit import Circuit
    from abirqu.security import CircuitProtector

    cdata = params.get("circuit_data", {})
    n_qubits = int(cdata.get("num_qubits", 2))
    circ = Circuit(n_qubits, cdata.get("name", "encrypted_circuit"))
    for g in cdata.get("gates", []):
        name = str(g.get("name", "H")).upper()
        qubits = [int(q) for q in g.get("qubits", [0])]
        gparams = [float(p) for p in g.get("params", [])]
        if name == "H" and qubits:
            circ.h(qubits[0])
        elif name == "X" and qubits:
            circ.x(qubits[0])
        elif name == "Y" and qubits:
            circ.y(qubits[0])
        elif name == "Z" and qubits:
            circ.z(qubits[0])
        elif name in ("CX", "CNOT") and len(qubits) >= 2:
            circ.cx(qubits[0], qubits[1])
        elif name == "RX" and qubits and gparams:
            circ.rx(gparams[0], qubits[0])
        elif name == "RY" and qubits and gparams:
            circ.ry(gparams[0], qubits[0])
        elif name == "RZ" and qubits and gparams:
            circ.rz(gparams[0], qubits[0])

    level = int(params.get("security_level", 768))
    protector = CircuitProtector(level)
    kp = protector.generate_keys()
    bundle = protector.encrypt_circuit(circ, kp.public_key)

    key_id = f"circuit_mlkem_{uuid.uuid4().hex[:12]}"
    store = _pqc_keychain()
    store.set_secret(key_id, kp.secret_key.hex())

    return {
        "ciphertext": bundle["ciphertext"].hex(),
        "encapsulation": bundle["encapsulation"].hex(),
        "nonce": bundle["nonce"].hex(),
        "digest": "",
        "algorithm": bundle["algorithm"],
        "key_id": key_id,
        "key": "",
    }


def handle_circuit_decrypt(params: Dict[str, Any]) -> Dict[str, Any]:
    """
    Decrypt a circuit protected with :func:`handle_circuit_encrypt`, retrieving
    the secret key from the OS keychain by ``key_id``.
    """
    from abirqu.security import CircuitProtector

    key_id = params.get("key_id", "")
    raw_key_hex = params.get("secret_key") or params.get("key") or ""
    if key_id:
        stored = _pqc_keychain().get_secret(key_id)
        if not stored:
            return {"success": False, "error": f"Secret key not found in keychain for key_id={key_id}"}
        secret_key = bytes.fromhex(stored)
    elif raw_key_hex:
        secret_key = bytes.fromhex(raw_key_hex)
    else:
        return {"success": False, "error": "Missing key_id or secret_key"}

    level = 512 if "512" in str(params.get("algorithm", "")) else 1024 if "1024" in str(params.get("algorithm", "")) else 768
    protector = CircuitProtector(level)
    try:
        circ = protector.decrypt_circuit(
            {
                "ciphertext": params["ciphertext"],
                "encapsulation": params["encapsulation"],
                "nonce": params["nonce"],
                "algorithm": params.get("algorithm", f"ML-KEM-{level}+AES-256-GCM"),
            },
            secret_key,
        )
        return {
            "success": True,
            "num_qubits": circ.num_qubits,
            "num_gates": len(circ.gates),
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}


# ─────────────────────────────────────────────────────────────────────────
# Plugin System — wraps abirqu.plugins
# ─────────────────────────────────────────────────────────────────────────

def handle_plugin_list(params: Dict[str, Any]) -> Dict[str, Any]:
    """List available and installed plugins."""
    from abirqu.plugin_market import AbirHubMarketplace
    from abirqu.plugins import PluginDiscovery

    discovery = PluginDiscovery()
    discovered = discovery.discover()

    plugins = []
    for p in discovered:
        if "error" not in p:
            plugins.append({
                "name": p.get("name", "unknown"),
                "version": p.get("version", "1.0.0"),
                "status": "installed",
            })

    try:
        from abirqu import __version__
        version = __version__
    except ImportError:
        version = "1.2.4"

    marketplace_api = AbirHubMarketplace(core_version=version)
    search_result = marketplace_api.search()
    marketplace = search_result.get("results", [])

    installed_names = {p["name"] for p in plugins}
    for mp in marketplace:
        mp["installed"] = mp["name"] in installed_names

    return _to_jsonable({
        "installed": plugins,
        "marketplace": marketplace,
    })
