"""Task D2: Validate SatelliteLinkBudgetPlanner model outputs against Liao et al. (Nature 2017) Micius benchmark."""

from pathlib import Path

from abirqu.quantum_communication.satellite import SatelliteLink, SatelliteLinkBudgetPlanner

ROOT = Path(__file__).resolve().parent.parent


def test_micius_2017_diffraction_and_slant_range_comparison():
    link_zenith = SatelliteLink(
        altitude_km=500.0,
        beam_divergence_urad=10.0,
        telescope_diameter_m=1.0,
        atmospheric_transmission=0.35,
        pointing_error_urad=1.2,
        elevation_deg=90.0,
    )
    res_zenith = SatelliteLinkBudgetPlanner(
        link=link_zenith, detector_efficiency=0.5, dark_count_rate=1e-6, intrinsic_qber=0.011
    ).simulate(num_pulses=100_000_000)

    assert abs(res_zenith.distance_km - 500.0) < 1e-6
    assert 13.0 < res_zenith.link_budget["free_space_loss_db"] < 15.0
    assert res_zenith.simulation_only is True
    assert res_zenith.unvalidated_against_mission is True

    link_low = SatelliteLink(
        altitude_km=500.0,
        beam_divergence_urad=10.0,
        telescope_diameter_m=1.0,
        atmospheric_transmission=0.35,
        pointing_error_urad=1.2,
        elevation_deg=22.0,
    )
    res_low = SatelliteLinkBudgetPlanner(
        link=link_low, detector_efficiency=0.5, dark_count_rate=1e-6, intrinsic_qber=0.011
    ).simulate(num_pulses=100_000_000)

    # Liao et al. Nature 2017: max slant range ~1,200 km, diffraction loss ~22 dB
    assert 1050.0 < res_low.distance_km < 1200.0
    assert abs(res_low.link_budget["free_space_loss_db"] - 22.0) < 1.5
    assert res_low.link_budget["pointing_loss_db"] < 3.0


def test_space_validation_doc_contains_published_model_difference_table():
    doc = (ROOT / "docs" / "SPACE_VALIDATION.md").read_text(encoding="utf-8")
    assert "Liao" in doc and "1707.00542" in doc
    assert "Published Value" in doc and "Model Value" in doc and "Difference" in doc
    assert "21.01 dB" in doc and "500.00 km" in doc
