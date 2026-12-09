"""Task D5: Unit tests for Lo-Ma-Chen 2005 decoy & Lim et al. 2014 finite-key QKD bounds."""

from abirqu.quantum_communication.decoy_finite_key import estimate_decoy_finite_key


def test_finite_key_rate_converges_below_asymptotic_and_drops_to_zero_at_small_block_or_high_loss():
    small_block = estimate_decoy_finite_key(channel_loss_db=20.0, num_pulses=1_000_000)
    med_block = estimate_decoy_finite_key(channel_loss_db=20.0, num_pulses=1_000_000_000)
    large_block = estimate_decoy_finite_key(channel_loss_db=20.0, num_pulses=100_000_000_000)

    assert small_block.simulation_only is True
    assert small_block.unvalidated_against_mission is True
    # Very small block over 20 dB loss yields zero secret key bits due to finite-key statistical penalties
    assert small_block.secret_key_bits == 0
    assert small_block.within_security_bound is False

    # Larger block sizes yield positive key rates approaching the asymptotic decoy rate from below
    assert med_block.secret_key_bits > 0
    assert large_block.finite_key_rate_per_pulse > med_block.finite_key_rate_per_pulse
    assert large_block.finite_key_rate_per_pulse <= large_block.asymptotic_decoy_rate_per_pulse + 1e-6

    # Excessive loss or excessive intrinsic QBER produces zero key
    high_qber = estimate_decoy_finite_key(channel_loss_db=20.0, num_pulses=10_000_000_000, intrinsic_qber=0.12)
    assert high_qber.secret_key_bits == 0
    assert high_qber.within_security_bound is False
