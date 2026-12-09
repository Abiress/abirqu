"""Task E3: Quantum resource estimator tests (RSA, ECC, AES + mandatory assumptions)."""

import pytest

from abirqu.crypto.resources import (
    estimate_ecc_resources,
    estimate_rsa_resources,
    estimate_symmetric_resources,
)

REQUIRED_ASSUMPTION_KEYS = {
    "physical_error_rate",
    "code_cycle_us",
    "surface_code_distance",
    "reaction_time_us",
    "routing_overhead_factor",
    "reference_paper",
}


def test_rsa_2048_matches_gidney_ekera_2021_baseline_and_includes_assumptions():
    est = estimate_rsa_resources(2048)
    assert est.estimate_only is True
    assert REQUIRED_ASSUMPTION_KEYS.issubset(est.assumptions.keys())
    assert est.physical_qubits == 20_000_000
    assert est.estimated_runtime_hours == pytest.approx(8.0)

    md = est.to_markdown()
    assert "Estimate Only" in md
    assert "Gidney & Ekera" in md
    assert "Surface-code distance" in md
    assert "Physical gate error rate" in md


def test_ecc_p256_and_aes_resources_scale_monotonically_with_assumptions():
    p256 = estimate_ecc_resources(256)
    p384 = estimate_ecc_resources(384)
    assert p256.estimate_only is True
    assert REQUIRED_ASSUMPTION_KEYS.issubset(p256.assumptions.keys())
    assert p384.physical_qubits > p256.physical_qubits
    assert p384.toffoli_or_t_gates > p256.toffoli_or_t_gates

    aes128 = estimate_symmetric_resources(128)
    aes256 = estimate_symmetric_resources(256)
    assert aes128.estimate_only is True
    assert aes256.estimate_only is True
    assert REQUIRED_ASSUMPTION_KEYS.issubset(aes256.assumptions.keys())
    assert aes256.toffoli_or_t_gates > aes128.toffoli_or_t_gates * (2 ** 60)
