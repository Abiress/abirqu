"""Task D4: Unit tests for classical RF and optical link-budget calculations vs textbook worked values."""

import math
import pytest

from abirqu.quantum_communication.rf_optical_link import (
    compute_optical_link_budget,
    compute_rf_link_budget,
)


def test_rf_xband_leo_downlink_matches_textbook_friis_within_0_1_db():
    # Textbook worked example:
    # f = 8.4 GHz -> lambda = 0.0356896 m
    # d = 1000 km -> FSPL = 20*log10(4*pi*1e6 / 0.0356896) = 170.937 dB
    # P_tx = 10 W (10.0 dBW), G_tx = 6 dBi, L_tx = 1.0 dB -> EIRP = 15.0 dBW
    # G_rx = 42.0 dBi, atm=0.5, rain=1.0, pointing=0.5, rx_impl=1.0 -> misc = 3.0 dB
    # P_rx = 15.0 + 42.0 - 170.937 - 3.0 = -116.937 dBW
    # T_sys = 135 K -> N0 = 10*log10(1.380649e-23 * 135) = -207.296 dBW/Hz
    # C/N0 = -116.937 - (-207.296) = 90.359 dB-Hz
    # R_b = 10 Mbps (70.0 dB-Hz) -> Eb/N0 = 20.359 dB
    # Required Eb/N0 = 9.6 dB -> margin = 10.759 dB
    res = compute_rf_link_budget(
        frequency_ghz=8.4,
        slant_range_km=1000.0,
        tx_power_watts=10.0,
        tx_antenna_gain_dbi=6.0,
        rx_antenna_gain_dbi=42.0,
        system_noise_temp_k=135.0,
        data_rate_bps=10e6,
        required_eb_over_n0_db=9.6,
        tx_line_loss_db=1.0,
        atmospheric_loss_db=0.5,
        rain_loss_db=1.0,
        pointing_loss_db=0.5,
        rx_implementation_loss_db=1.0,
    )
    assert res.simulation_only is True
    assert res.eirp_dbw == pytest.approx(15.0, abs=0.1)
    assert res.fspl_db == pytest.approx(170.94, abs=0.1)
    assert res.received_power_dbw == pytest.approx(-116.94, abs=0.1)
    assert res.c_over_n0_db_hz == pytest.approx(90.36, abs=0.1)
    assert res.eb_over_n0_db == pytest.approx(20.36, abs=0.1)
    assert res.link_margin_db == pytest.approx(10.76, abs=0.1)
    assert res.link_closed is True


def test_optical_1550nm_downlink_matches_friis_aperture_equation_within_0_1_db():
    # Worked example at 1550 nm, d = 1000 km:
    # fspl = 20*log10(4*pi*1e6 / 1550e-9) = 258.18 dB
    # G_tx (10 cm, eta=0.7) = 10*log10(0.7 * (pi*0.1/1.55e-6)^2) = 104.58 dBi
    # G_rx (60 cm, eta=0.7) = 10*log10(0.7 * (pi*0.6/1.55e-6)^2) = 120.14 dBi
    res = compute_optical_link_budget(
        wavelength_nm=1550.0,
        slant_range_km=1000.0,
        tx_power_watts=1.0,
        tx_aperture_m=0.10,
        rx_aperture_m=0.60,
        data_rate_bps=1e9,
        required_photons_per_bit=40.0,
        tx_optics_loss_db=2.0,
        rx_optics_loss_db=3.0,
        atmospheric_loss_db=3.0,
        pointing_loss_db=1.5,
    )
    assert res.simulation_only is True
    assert res.tx_power_dbm == pytest.approx(30.0, abs=0.1)
    assert res.fspl_db == pytest.approx(258.18, abs=0.1)
    assert res.tx_gain_dbi == pytest.approx(104.58, abs=0.1)
    assert res.rx_gain_dbi == pytest.approx(120.14, abs=0.1)
    expected_rx_dbm = 30.0 + res.tx_gain_dbi + res.rx_gain_dbi - res.fspl_db - 9.5
    assert res.received_power_dbm == pytest.approx(expected_rx_dbm, abs=0.1)
    assert res.received_photons_per_bit > 0
    assert math.isfinite(res.link_margin_db)
