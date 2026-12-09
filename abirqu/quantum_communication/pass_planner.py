"""Task D3: Ground-Station TLE Pass Planner for Satellite Optical QKD.

Parses NORAD Two-Line Elements (TLE), propagates Keplerian orbits with J2
secular perturbations (WGS-84 / TEME-to-ECEF GMST transformation), computes
topocentric elevation, azimuth, and slant range, finds AOS/TCA/LOS windows,
and integrates key-bit yields via ``SatelliteLinkBudgetPlanner``.

Disclaimer: Simulation and link-planning tool only (``simulation_only=True``,
``unvalidated_against_mission=True``). Uses secular J2 propagation rather than
full SGP4 deep-space/atmospheric drag; do not use for operational satellite
pointing without flight-dynamics verification.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple

from .satellite import SatelliteLink, SatelliteLinkBudgetPlanner

_MU_EARTH_KM3_S2 = 398600.4418
_R_EARTH_EQ_KM = 6378.137
_WGS84_F = 1.0 / 298.257223563
_WGS84_E2 = _WGS84_F * (2.0 - _WGS84_F)
_J2 = 1.08262668e-3
_OMEGA_EARTH_RAD_S = 7.2921150e-5


@dataclass(frozen=True)
class OrbitalElements:
    name: str
    epoch_utc: dt.datetime
    inclination_deg: float
    raan_deg: float
    eccentricity: float
    arg_perigee_deg: float
    mean_anomaly_deg: float
    mean_motion_rev_day: float


@dataclass(frozen=True)
class GroundStation:
    name: str
    latitude_deg: float
    longitude_deg: float
    altitude_km: float = 0.0


@dataclass(frozen=True)
class SatellitePass:
    aos_utc: str
    tca_utc: str
    los_utc: str
    duration_s: float
    max_elevation_deg: float
    min_slant_range_km: float
    aos_azimuth_deg: float
    tca_azimuth_deg: float
    los_azimuth_deg: float
    estimated_key_bits: int
    simulation_only: bool = True
    unvalidated_against_mission: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def parse_tle(line1: str, line2: str, name: str = "SAT") -> OrbitalElements:
    """Parse standard 69-char NORAD Two-Line Element lines."""
    l1 = line1.strip()
    l2 = line2.strip()
    if not (l1.startswith("1 ") and l2.startswith("2 ")):
        raise ValueError("Invalid TLE format: lines must start with '1 ' and '2 '")

    epoch_str = l1[18:32].strip()
    yy = int(epoch_str[:2])
    year = 2000 + yy if yy < 57 else 1900 + yy
    day_of_year = float(epoch_str[2:])
    epoch_utc = dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc) + dt.timedelta(days=day_of_year - 1.0)

    inc = float(l2[8:16])
    raan = float(l2[17:25])
    ecc = float("0." + l2[26:33].strip())
    argp = float(l2[34:42])
    ma = float(l2[43:51])
    mean_motion = float(l2[52:63])

    return OrbitalElements(
        name=name.strip() or "SAT",
        epoch_utc=epoch_utc,
        inclination_deg=inc,
        raan_deg=raan,
        eccentricity=ecc,
        arg_perigee_deg=argp,
        mean_anomaly_deg=ma,
        mean_motion_rev_day=mean_motion,
    )


def _datetime_to_jd(t: dt.datetime) -> float:
    utc = t.astimezone(dt.timezone.utc)
    y = utc.year
    m = utc.month
    d = utc.day + (utc.hour + (utc.minute + (utc.second + utc.microsecond / 1e6) / 60.0) / 60.0) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + (a // 4)
    return int(365.25 * (y + 4716)) + int(30.6001 * (m + 1)) + d + b - 1524.5


def _gmst_rad(t: dt.datetime) -> float:
    jd = _datetime_to_jd(t)
    d = jd - 2451545.0
    t_ut1 = d / 36525.0
    gmst_deg = (
        280.46061837
        + 360.98564736629 * d
        + 0.000387933 * (t_ut1 ** 2)
        - (t_ut1 ** 3) / 38710000.0
    ) % 360.0
    return math.radians(gmst_deg)


def _solve_kepler(m_rad: float, e: float) -> float:
    m_wrapped = m_rad % (2.0 * math.pi)
    E = m_wrapped + e * math.sin(m_wrapped)
    for _ in range(12):
        f = E - e * math.sin(E) - m_wrapped
        fp = 1.0 - e * math.cos(E)
        delta = f / fp
        E -= delta
        if abs(delta) < 1e-11:
            break
    return E


def propagate_eci_km(elements: OrbitalElements, when_utc: dt.datetime) -> Tuple[float, float, float]:
    """Propagate orbital elements to ECI coordinates (km) using Kepler + J2 secular drift."""
    dt_s = (when_utc.astimezone(dt.timezone.utc) - elements.epoch_utc).total_seconds()
    n0 = elements.mean_motion_rev_day * (2.0 * math.pi) / 86400.0
    a = (_MU_EARTH_KM3_S2 / (n0 ** 2)) ** (1.0 / 3.0)
    e = elements.eccentricity
    p = a * (1.0 - e ** 2)
    inc = math.radians(elements.inclination_deg)

    # J2 secular perturbation rates (Vallado Ch. 9).
    factor = -1.5 * n0 * _J2 * ((_R_EARTH_EQ_KM / p) ** 2)
    raan_dot = factor * math.cos(inc)
    argp_dot = -0.5 * factor * (5.0 * (math.cos(inc) ** 2) - 1.0)
    ma_dot = n0 + 0.5 * (-factor) * math.sqrt(max(1.0 - e ** 2, 1e-9)) * (3.0 * (math.cos(inc) ** 2) - 1.0)

    raan = math.radians(elements.raan_deg) + raan_dot * dt_s
    argp = math.radians(elements.arg_perigee_deg) + argp_dot * dt_s
    ma = math.radians(elements.mean_anomaly_deg) + ma_dot * dt_s

    E = _solve_kepler(ma, e)
    cos_E = math.cos(E)
    sin_E = math.sin(E)
    nu = math.atan2(math.sqrt(max(1.0 - e ** 2, 0.0)) * sin_E, cos_E - e)
    r = a * (1.0 - e * cos_E)

    u = argp + nu
    cos_u = math.cos(u)
    sin_u = math.sin(u)
    cos_raan = math.cos(raan)
    sin_raan = math.sin(raan)
    cos_inc = math.cos(inc)
    sin_inc = math.sin(inc)

    x = r * (cos_raan * cos_u - sin_raan * sin_u * cos_inc)
    y = r * (sin_raan * cos_u + cos_raan * sin_u * cos_inc)
    z = r * (sin_u * sin_inc)
    return (x, y, z)


def ground_station_ecef_km(gs: GroundStation) -> Tuple[float, float, float]:
    lat = math.radians(gs.latitude_deg)
    lon = math.radians(gs.longitude_deg)
    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    n_phi = _R_EARTH_EQ_KM / math.sqrt(1.0 - _WGS84_E2 * (sin_lat ** 2))
    x = (n_phi + gs.altitude_km) * cos_lat * math.cos(lon)
    y = (n_phi + gs.altitude_km) * cos_lat * math.sin(lon)
    z = (n_phi * (1.0 - _WGS84_E2) + gs.altitude_km) * sin_lat
    return (x, y, z)


def topocentric_look_angles(
    elements: OrbitalElements,
    gs: GroundStation,
    when_utc: dt.datetime,
) -> Tuple[float, float, float, float]:
    """Return (elevation_deg, azimuth_deg, slant_range_km, sat_altitude_km)."""
    x_eci, y_eci, z_eci = propagate_eci_km(elements, when_utc)
    theta = _gmst_rad(when_utc)
    cos_t = math.cos(theta)
    sin_t = math.sin(theta)
    # ECI -> ECEF rotation around Z by GMST
    x_sat = cos_t * x_eci + sin_t * y_eci
    y_sat = -sin_t * x_eci + cos_t * y_eci
    z_sat = z_eci

    sat_alt_km = math.sqrt(x_sat ** 2 + y_sat ** 2 + z_sat ** 2) - _R_EARTH_EQ_KM
    gx, gy, gz = ground_station_ecef_km(gs)
    rx, ry, rz = x_sat - gx, y_sat - gy, z_sat - gz
    slant_range_km = math.sqrt(rx ** 2 + ry ** 2 + rz ** 2)

    lat = math.radians(gs.latitude_deg)
    lon = math.radians(gs.longitude_deg)
    sin_lat, cos_lat = math.sin(lat), math.cos(lat)
    sin_lon, cos_lon = math.sin(lon), math.cos(lon)

    south = sin_lat * cos_lon * rx + sin_lat * sin_lon * ry - cos_lat * rz
    east = -sin_lon * rx + cos_lon * ry
    zenith = cos_lat * cos_lon * rx + cos_lat * sin_lon * ry + sin_lat * rz

    el_rad = math.asin(max(-1.0, min(1.0, zenith / max(slant_range_km, 1e-9))))
    az_rad = math.atan2(east, -south)
    return (
        math.degrees(el_rad),
        math.degrees(az_rad) % 360.0,
        slant_range_km,
        max(sat_alt_km, 100.0),
    )


def find_passes(
    tle1: str,
    tle2: str,
    ground_station: GroundStation,
    start_utc: dt.datetime,
    hours: float = 24.0,
    *,
    min_elevation_deg: float = 10.0,
    step_seconds: int = 10,
    pulse_rate_hz: float = 1e6,
    telescope_diameter_m: float = 1.0,
    seed: Optional[int] = 42,
) -> List[SatellitePass]:
    """Find optical downlink passes above ``min_elevation_deg`` over a time window."""
    if hours <= 0 or step_seconds <= 0:
        raise ValueError("hours and step_seconds must be positive")
    elements = parse_tle(tle1, tle2)
    base_utc = start_utc.astimezone(dt.timezone.utc)
    total_steps = int(round((hours * 3600.0) / step_seconds))

    passes: List[SatellitePass] = []
    current_samples: List[Tuple[dt.datetime, float, float, float, float]] = []

    def _flush_pass(samples: List[Tuple[dt.datetime, float, float, float, float]]) -> None:
        if not samples:
            return
        tca_sample = max(samples, key=lambda s: s[1])
        aos = samples[0]
        los = samples[-1]
        duration_s = float(len(samples) * step_seconds)

        # Integrate expected key bits across the pass using SatelliteLinkBudgetPlanner
        total_bits = 0
        for idx, (_t, el, _az, _sr, alt_km) in enumerate(samples):
            step_seed = None if seed is None else (seed + idx)
            planner = SatelliteLinkBudgetPlanner(
                link=SatelliteLink(
                    altitude_km=alt_km,
                    ground_station_altitude_km=ground_station.altitude_km,
                    telescope_diameter_m=telescope_diameter_m,
                    elevation_deg=max(el, 1.0),
                ),
                seed=step_seed,
            )
            res = planner.simulate(num_pulses=max(10_000, int(pulse_rate_hz * step_seconds)))
            total_bits += int(res.key_length)

        passes.append(
            SatellitePass(
                aos_utc=aos[0].isoformat(),
                tca_utc=tca_sample[0].isoformat(),
                los_utc=los[0].isoformat(),
                duration_s=duration_s,
                max_elevation_deg=round(tca_sample[1], 3),
                min_slant_range_km=round(tca_sample[3], 3),
                aos_azimuth_deg=round(aos[2], 2),
                tca_azimuth_deg=round(tca_sample[2], 2),
                los_azimuth_deg=round(los[2], 2),
                estimated_key_bits=total_bits,
                simulation_only=True,
                unvalidated_against_mission=True,
            )
        )

    for k in range(total_steps + 1):
        t = base_utc + dt.timedelta(seconds=k * step_seconds)
        el, az, sr, alt_km = topocentric_look_angles(elements, ground_station, t)
        if el >= min_elevation_deg:
            current_samples.append((t, el, az, sr, alt_km))
        elif current_samples:
            _flush_pass(current_samples)
            current_samples = []

    if current_samples:
        _flush_pass(current_samples)

    return passes
