"""Task D4: Classical RF & Optical Space Link-Budget Calculator (Simulation / Planning).

Implements standard textbook RF (Friis FSPL, EIRP, G/T, kTB, C/N0, Eb/N0,
link margin) and optical downlink/uplink budgets for mission planning.

References:
  - Wertz, Everett & Puschell, "Space Mission Engineering: The New SMAD", Ch. 16.
  - CCSDS 401.0-B / Optical Communications 141.0-B conventions.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict

_C_M_S = 299_792_458.0
_K_BOLTZMANN_J_K = 1.380649e-23
_H_PLANCK_J_S = 6.62607015e-34


@dataclass(frozen=True)
class RFLinkBudgetResult:
    frequency_ghz: float
    slant_range_km: float
    wavelength_m: float
    eirp_dbw: float
    fspl_db: float
    total_path_and_misc_losses_db: float
    received_power_dbw: float
    noise_spectral_density_dbw_hz: float
    c_over_n0_db_hz: float
    eb_over_n0_db: float
    required_eb_over_n0_db: float
    link_margin_db: float
    link_closed: bool
    simulation_only: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class OpticalLinkBudgetResult:
    wavelength_nm: float
    slant_range_km: float
    tx_power_dbm: float
    tx_gain_dbi: float
    rx_gain_dbi: float
    fspl_db: float
    total_losses_db: float
    received_power_dbm: float
    received_photons_per_bit: float
    required_photons_per_bit: float
    link_margin_db: float
    link_closed: bool
    simulation_only: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def compute_rf_link_budget(
    *,
    frequency_ghz: float,
    slant_range_km: float,
    tx_power_watts: float,
    tx_antenna_gain_dbi: float,
    rx_antenna_gain_dbi: float,
    system_noise_temp_k: float,
    data_rate_bps: float,
    required_eb_over_n0_db: float = 9.6,
    tx_line_loss_db: float = 1.0,
    atmospheric_loss_db: float = 0.5,
    rain_loss_db: float = 0.0,
    pointing_loss_db: float = 0.5,
    rx_implementation_loss_db: float = 1.0,
) -> RFLinkBudgetResult:
    """Compute a classical RF satellite link budget per Friis / SMAD equations."""
    if frequency_ghz <= 0 or slant_range_km <= 0 or tx_power_watts <= 0 or system_noise_temp_k <= 0 or data_rate_bps <= 0:
        raise ValueError("frequency, slant_range, tx_power, system_noise_temp, and data_rate must be positive")

    freq_hz = frequency_ghz * 1e9
    wavelength_m = _C_M_S / freq_hz
    range_m = slant_range_km * 1000.0

    tx_power_dbw = 10.0 * math.log10(tx_power_watts)
    eirp_dbw = tx_power_dbw + tx_antenna_gain_dbi - tx_line_loss_db
    fspl_db = 20.0 * math.log10((4.0 * math.pi * range_m) / wavelength_m)
    misc_losses_db = atmospheric_loss_db + rain_loss_db + pointing_loss_db + rx_implementation_loss_db
    total_losses_db = fspl_db + misc_losses_db

    rx_power_dbw = eirp_dbw + rx_antenna_gain_dbi - total_losses_db
    n0_dbw_hz = 10.0 * math.log10(_K_BOLTZMANN_J_K * system_noise_temp_k)
    c_over_n0_db_hz = rx_power_dbw - n0_dbw_hz
    eb_over_n0_db = c_over_n0_db_hz - 10.0 * math.log10(data_rate_bps)
    link_margin_db = eb_over_n0_db - required_eb_over_n0_db

    return RFLinkBudgetResult(
        frequency_ghz=frequency_ghz,
        slant_range_km=slant_range_km,
        wavelength_m=wavelength_m,
        eirp_dbw=eirp_dbw,
        fspl_db=fspl_db,
        total_path_and_misc_losses_db=total_losses_db,
        received_power_dbw=rx_power_dbw,
        noise_spectral_density_dbw_hz=n0_dbw_hz,
        c_over_n0_db_hz=c_over_n0_db_hz,
        eb_over_n0_db=eb_over_n0_db,
        required_eb_over_n0_db=required_eb_over_n0_db,
        link_margin_db=link_margin_db,
        link_closed=link_margin_db >= 0.0,
        simulation_only=True,
    )


def compute_optical_link_budget(
    *,
    wavelength_nm: float = 1550.0,
    slant_range_km: float = 1000.0,
    tx_power_watts: float = 1.0,
    tx_aperture_m: float = 0.10,
    rx_aperture_m: float = 0.60,
    data_rate_bps: float = 1e9,
    required_photons_per_bit: float = 40.0,
    tx_optics_loss_db: float = 2.0,
    rx_optics_loss_db: float = 3.0,
    atmospheric_loss_db: float = 3.0,
    pointing_loss_db: float = 1.5,
    rx_efficiency: float = 0.7,
    tx_efficiency: float = 0.7,
) -> OpticalLinkBudgetResult:
    """Compute a classical free-space optical communication link budget."""
    if (
        wavelength_nm <= 0
        or slant_range_km <= 0
        or tx_power_watts <= 0
        or tx_aperture_m <= 0
        or rx_aperture_m <= 0
        or data_rate_bps <= 0
    ):
        raise ValueError("Optical parameters must be strictly positive")

    lam_m = wavelength_nm * 1e-9
    range_m = slant_range_km * 1000.0

    tx_power_dbm = 10.0 * math.log10(tx_power_watts * 1000.0)
    tx_gain_dbi = 10.0 * math.log10(tx_efficiency * ((math.pi * tx_aperture_m / lam_m) ** 2))
    rx_gain_dbi = 10.0 * math.log10(rx_efficiency * ((math.pi * rx_aperture_m / lam_m) ** 2))
    fspl_db = 20.0 * math.log10((4.0 * math.pi * range_m) / lam_m)

    total_losses_db = fspl_db + tx_optics_loss_db + rx_optics_loss_db + atmospheric_loss_db + pointing_loss_db
    rx_power_dbm = tx_power_dbm + tx_gain_dbi + rx_gain_dbi - total_losses_db
    rx_power_w = (10.0 ** (rx_power_dbm / 10.0)) * 1e-3

    photon_energy_j = _H_PLANCK_J_S * _C_M_S / lam_m
    photons_per_bit = (rx_power_w / photon_energy_j) / data_rate_bps
    link_margin_db = 10.0 * math.log10(max(photons_per_bit, 1e-30) / required_photons_per_bit)

    return OpticalLinkBudgetResult(
        wavelength_nm=wavelength_nm,
        slant_range_km=slant_range_km,
        tx_power_dbm=tx_power_dbm,
        tx_gain_dbi=tx_gain_dbi,
        rx_gain_dbi=rx_gain_dbi,
        fspl_db=fspl_db,
        total_losses_db=total_losses_db,
        received_power_dbm=rx_power_dbm,
        received_photons_per_bit=photons_per_bit,
        required_photons_per_bit=required_photons_per_bit,
        link_margin_db=link_margin_db,
        link_closed=link_margin_db >= 0.0,
        simulation_only=True,
    )
