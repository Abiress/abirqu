"""
Satellite Quantum Key Distribution (Planning & Educational Simulator)
Copyright 2026 Abir Maheshwari

Planning/link-budget simulator for free-space LEO optical QKD links.
Uses spherical-Earth slant range geometry and optical telescope aperture
diffraction/divergence loss (not isotropic microwave Friis FSPL).

DISCLAIMER: This module is a planning and educational simulator using PRNGs.
It cannot generate operational cryptographic keys. For protecting real
communication links, use standardized post-quantum cryptography
(NIST FIPS 203/204/205), per NSA QKD guidance.
"""

from dataclasses import dataclass
from typing import Any, Dict, Optional

import numpy as np


@dataclass
class SatelliteLink:
    """Parameters for a satellite optical QKD planning link."""
    altitude_km: float = 500.0
    ground_station_altitude_km: float = 0.0
    beam_divergence_urad: float = 10.0
    telescope_diameter_m: float = 0.5
    atmospheric_transmission: float = 0.3
    pointing_error_urad: float = 1.0
    elevation_deg: float = 90.0


@dataclass
class SatelliteLinkBudgetResult:
    """Planning estimate result from satellite optical QKD link simulation."""
    distance_km: float
    channel_loss_db: float
    detection_rate: float
    qber: float
    key_rate: float
    key_length: int
    within_key_rate_bound: bool
    planning_estimate_viable: bool
    link_budget: Dict[str, float]
    simulation_only: bool = True
    unvalidated_against_mission: bool = True
    planning_estimate_only: bool = True


SatelliteQKDResult = SatelliteLinkBudgetResult


class SatelliteLinkBudgetPlanner:
    """
    Satellite Link-Budget & Key-Rate Planning Simulator (Simulation Only).

    Models optical QKD downlink attenuation via low-earth orbit (LEO) satellites.
    Unvalidated against empirical mission telemetry; not for operational key generation.

    Usage:
        sat = SatelliteLinkBudgetPlanner(link=SatelliteLink(altitude_km=500, elevation_deg=90.0))
        result = sat.simulate(num_pulses=1e6)
        print(f"Key length: {result.key_length} bits")
    """

    def __init__(self, link: Optional[SatelliteLink] = None,
                 detector_efficiency: float = 0.9,
                 dark_count_rate: float = 1e-6,
                 wavelength_nm: float = 810,
                 intrinsic_qber: float = 0.015,
                 qber_threshold: float = 0.11,
                 seed: Optional[int] = None):
        self.link = link or SatelliteLink()
        self.detector_efficiency = detector_efficiency
        self.dark_count_rate = dark_count_rate
        self.wavelength_nm = wavelength_nm
        self.intrinsic_qber = intrinsic_qber
        self.qber_threshold = qber_threshold
        self.rng = np.random.default_rng(seed)

    @staticmethod
    def _binary_entropy(p: float) -> float:
        """Binary Shannon entropy H2(p)."""
        if p <= 0.0 or p >= 1.0:
            return 0.0
        return float(-p * np.log2(p) - (1.0 - p) * np.log2(1.0 - p))

    def simulate(self, num_pulses: int = 1000000) -> SatelliteQKDResult:
        """Run a planning estimate of satellite QKD link loss, QBER, and key-rate bound.

        Note: Unvalidated against empirical mission telemetry; models link budget,
        dark counts, and asymptotic Shor-Preskill bound (not cryptographic security).
        """
        # Compute slant range
        slant_range = self._compute_slant_range()

        # Geometric beam-divergence / telescope aperture loss (1/R² scaling)
        free_space_loss_db = self._free_space_loss(slant_range)

        # Atmospheric loss
        atm_loss_db = -10 * np.log10(max(self.link.atmospheric_transmission, 1e-12))

        # Beam pointing loss
        pointing_loss_db = self._pointing_loss()

        # Total loss
        total_loss_db = free_space_loss_db + atm_loss_db + pointing_loss_db
        total_transmission = 10 ** (-total_loss_db / 10)

        # Signal & dark-count detection rates per pulse
        signal_rate = total_transmission * self.detector_efficiency
        dark_rate = max(self.dark_count_rate, 0.0)
        detection_rate = signal_rate + dark_rate

        # QBER model: intrinsic misalignment/background on signal + 0.5 error on dark counts
        if detection_rate > 0.0:
            opt_err = float(np.clip(self.intrinsic_qber, 0.0, 0.5))
            qber = (opt_err * signal_rate + 0.5 * dark_rate) / detection_rate
        else:
            qber = 0.5
        qber = float(np.clip(qber, 0.0, 0.5))

        # Shor-Preskill asymptotic secret fraction max(0, 1 - 2 * H2(QBER))
        secret_fraction = max(0.0, 1.0 - 2.0 * self._binary_entropy(qber)) if qber < self.qber_threshold else 0.0
        within_bound = bool(qber < self.qber_threshold and secret_fraction > 0.0)

        # Sifted asymptotic key rate and estimated planning bits
        key_rate = 0.5 * detection_rate * secret_fraction if within_bound else 0.0
        key_length = int(num_pulses * key_rate) if within_bound else 0
        planning_viable = bool(within_bound and key_length > 0)

        # Link budget
        link_budget = {
            'slant_range_km': slant_range,
            'free_space_loss_db': free_space_loss_db,
            'atmospheric_loss_db': atm_loss_db,
            'pointing_loss_db': pointing_loss_db,
            'total_loss_db': total_loss_db,
            'total_transmission': total_transmission,
            'signal_rate': signal_rate,
            'dark_count_rate': dark_rate,
            'qber': qber,
            'secret_fraction': secret_fraction,
        }

        return SatelliteLinkBudgetResult(
            distance_km=slant_range,
            channel_loss_db=total_loss_db,
            detection_rate=detection_rate,
            qber=qber,
            key_rate=key_rate,
            key_length=key_length,
            within_key_rate_bound=within_bound,
            planning_estimate_viable=planning_viable,
            link_budget=link_budget,
        )

    def _compute_slant_range(self) -> float:
        """Compute slant range (km) from ground station to satellite for link.elevation_deg."""
        R_earth = 6371.0  # km
        h_sat = self.link.altitude_km
        h_gs = self.link.ground_station_altitude_km
        if h_sat <= h_gs:
            return 0.0

        r_gs = R_earth + h_gs
        r_sat = R_earth + h_sat
        elev_deg = float(np.clip(self.link.elevation_deg, 0.0, 90.0))
        sin_e = np.sin(np.deg2rad(elev_deg))

        slant = np.sqrt((r_gs * sin_e) ** 2 + (r_sat ** 2 - r_gs ** 2)) - r_gs * sin_e
        return float(slant)

    def _free_space_loss(self, distance_km: float) -> float:
        """Optical geometric beam-divergence and aperture coupling loss in dB.

        Uses receiver telescope diameter D_rx collecting power from a far-field
        spot diameter D_spot = distance * theta_div (with diffraction/beam
        divergence theta_div in radians).
        """
        if distance_km <= 0:
            return 0.0
        distance_m = distance_km * 1000.0
        divergence_rad = max(self.link.beam_divergence_urad * 1e-6, 1e-12)
        d_rx = max(self.link.telescope_diameter_m, 1e-6)
        d_spot = max(distance_m * divergence_rad, d_rx)

        geometric_efficiency = min(1.0, (d_rx / d_spot) ** 2)
        return float(-10.0 * np.log10(max(geometric_efficiency, 1e-30)))

    def _pointing_loss(self) -> float:
        """Angular Gaussian beam pointing error loss in dB."""
        pointing_urad = max(self.link.pointing_error_urad, 0.0)
        half_divergence_urad = 0.5 * self.link.beam_divergence_urad

        if half_divergence_urad > 0:
            # Both pointing_urad and half_divergence_urad are in urad (dimensionless ratio)
            loss = np.exp(-2.0 * (pointing_urad / half_divergence_urad) ** 2)
            return float(-10.0 * np.log10(max(loss, 1e-10)))
        return 0.0

    def compare_with_fiber(self, fiber_distance_km: float,
                            fiber_loss_db_km: float = 0.2) -> Dict[str, Any]:
        """Compare satellite vs fiber QKD."""
        # Satellite result
        sat_result = self.simulate()

        # Fiber result
        fiber_loss_db = fiber_loss_db_km * fiber_distance_km
        fiber_transmission = 10 ** (-fiber_loss_db / 10)

        return {
            'satellite': {
                'distance_km': sat_result.distance_km,
                'loss_db': sat_result.channel_loss_db,
                'key_rate': sat_result.key_rate,
            },
            'fiber': {
                'distance_km': fiber_distance_km,
                'loss_db': fiber_loss_db,
                'key_rate': fiber_transmission * self.detector_efficiency * 0.5,
            },
        }


SatelliteQKD = SatelliteLinkBudgetPlanner
