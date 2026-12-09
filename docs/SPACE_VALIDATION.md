# Satellite Link-Budget Validation Against Published Experiments

> [!IMPORTANT]
> `SatelliteLinkBudgetPlanner` (`SatelliteQKD`) is a **planning and educational link-budget simulator**. While its geometric slant-range and far-field telescope diffraction terms reproduce published mission attenuation within ~1 dB when receiver optics losses are accounted for, its baseline `simulate()` key-rate calculation uses an asymptotic single-photon bound and **overpredicts** observed decoy-state finite-key mission key rates until decoy/finite-key and optical insertion losses are included.

## Benchmark Reference

- **Experiment:** S.-K. Liao *et al.*, *"Satellite-to-ground quantum key distribution"*, *Nature* **549**, 43–47 (2017); arXiv:[1707.00542](https://arxiv.org/abs/1707.00542) (Micius LEO satellite to Xinglong Ground Station).
- **Published experimental configuration:** ~500 km altitude, 1.0 m Xinglong receiver aperture diameter, ~10 urad downlink beam divergence, < 1.2 urad pointing error, 100 MHz pulse repetition rate, 530–1,200 km slant range, `detector_efficiency = 0.5`.

## Published vs. Model Comparison (`SatelliteLinkBudgetPlanner.simulate`)

Model inputs used (`SatelliteLink(altitude_km=500.0, beam_divergence_urad=10.0, telescope_diameter_m=1.0, atmospheric_transmission=0.35, pointing_error_urad=1.2)`, `detector_efficiency=0.5`, `dark_count_rate=1e-6`, `intrinsic_qber=0.011`, `num_pulses=100_000_000` representing 1 s at 100 MHz):

| Quantity | Published Value (Liao *et al.*, 2017) | Model Value (`SatelliteLinkBudgetPlanner`) | Difference & Explanation |
|---|---|---|---|
| **Slant range (near-zenith pass)** | ~530 km minimum (500 km orbit) | `500.00 km` (90 deg elevation), `683.07 km` (45 deg) | Matches spherical-Earth geometry (< 1 km exact at matching elevation angle) |
| **Slant range (low elevation, ~20–22 deg)** | Up to `1,200 km` | `1,122.93 km` (22 deg) / `~1,196 km` (~20 deg) | Matches within < 1% |
| **Beam diffraction loss at ~1,123–1,200 km** | `~22 dB` | `21.01 dB` (at 1,123 km, 22 deg) | **-0.99 dB** (`-0.42 dB` at 1,200 km); matches far-field aperture diffraction scaling |
| **Atmospheric + turbulence loss** | `3–8 dB` | `4.56 dB` (Zenith constant, from `T=0.35`) | Within range at high elevation; underpredicts airmass increase (`sec z`) at low elevation |
| **Pointing error loss** | `< 3 dB` (with 1.2 urad jitter) | `0.50 dB` (at `pointing_error_urad=1.2`) | Consistent (`< 3 dB`) |
| **Total optical link loss (Rx optics excluded)** | ~29–40 dB (includes Tx/Rx internal optics & telescope coupling efficiency) | `19.04 dB` (90 deg) to `26.07 dB` (22 deg) | **3–14 dB optimistic**: `SatelliteLinkBudgetPlanner.simulate()` omits ~7–10 dB Tx/Rx optical transmittance losses unless folded into `atmospheric_transmission` |
| **Sifted / secret key rate at long range (~1,200 km, 100 MHz)** | `~1.1 kbps`–kHz scale average across pass (`~40 kbps` peak short-range) | `50,761 bps` (22 deg, `1,123 km`) / `257,147 bps` (90 deg) | **~6x to 45x optimistic**: baseline `simulate()` omits Tx/Rx optical transmittance loss, weak coherent pulse `mu=0.8` decoy overhead, and finite-key GLLP penalties |

## Honest Model Limitations & Remediation Plan

1. **Discrepancy noted cleanly:** The baseline `SatelliteLinkBudgetPlanner.simulate()` agrees closely on geometric slant range and diffraction loss (~21–22 dB at ~1,123–1,200 km), so link-loss budgeting is realistic when internal optical insertion loss (~8 dB) and slant-path airmass are supplied explicitly.
2. **Why asymptotic `simulate()` key rates are higher than Micius flight data:** Real decoy-state QKD operates with weak coherent pulses (`mu < 1`), decoy intensity estimation (`v`, `w`), internal telescope/coupler losses, and finite-block statistical fluctuations over short pass durations (~273 s per pass). Decoy-state parameter estimation (`Lo-Ma-Chen`, *PRL* 94, 230504, 2005; `Ma et al.`, *PRA* 72, 012326, 2005) and finite-key security bounds (`Lim et al.`, *PRA* 89, 022307, 2014) are implemented in `abirqu/quantum_communication/decoy_finite_key.py` (`estimate_decoy_finite_key`).
3. **Rule of thumb for users:** Never treat `SatelliteLinkBudgetPlanner` output as mission-certified telemetry; `unvalidated_against_mission=True` and `simulation_only=True` remain enforced on all outputs.
