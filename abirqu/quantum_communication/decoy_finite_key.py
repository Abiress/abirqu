"""Task D5: Decoy-State (Lo-Ma-Chen 2005) & Finite-Key (Lim et al. 2014) QKD Estimator.

Implements 3-intensity decoy-state BB84 parameter estimation and multiplicative /
Hoeffding finite-key secret key length bounds.

References:
  1. H.-K. Lo, X. Ma & K. Chen, "Decoy State Quantum Key Distribution",
     Phys. Rev. Lett. 94, 230504 (2005).
  2. X. Ma, B. Qi, Y. Zhao & H.-K. Lo, "Practical decoy state for quantum key
     distribution", Phys. Rev. A 72, 012326 (2005).
  3. C. C. W. Lim, M. Curty, N. Walenta, F. Xu & H. Zbinden, "Concise security
     bounds for practical decoy-state quantum key distribution",
     Phys. Rev. A 89, 022307 (2014).

Disclaimer: Planning and educational model only (``simulation_only=True``,
``unvalidated_against_mission=True``). Not for operational cryptographic keying.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Any, Dict


def _h2(p: float) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return float(-p * math.log2(p) - (1.0 - p) * math.log2(1.0 - p))


def _gamma_sampling(eps_sec: float, b: float, n_z1: float, n_x1: float) -> float:
    """Lim et al. (PRA 89, 022307, 2014) Eq. (5) random-sampling bound."""
    if n_z1 <= 1.0 or n_x1 <= 1.0 or b <= 0.0 or b >= 1.0:
        return 0.5
    inner = ((n_z1 + n_x1) / (n_z1 * n_x1 * b * (1.0 - b))) * ((21.0 / eps_sec) ** 2)
    if inner <= 1.0:
        return 0.0
    return math.sqrt(((n_z1 + n_x1) * b * (1.0 - b)) / (n_z1 * n_x1 * math.log(2.0)) * math.log2(inner))


@dataclass(frozen=True)
class DecoyFiniteKeyResult:
    channel_loss_db: float
    num_pulses: int
    mu_signal: float
    nu_decoy: float
    vacuum_intensity: float
    s_z0_lower: float
    s_z1_lower: float
    phi_z1_upper: float
    observed_qber_z: float
    asymptotic_decoy_rate_per_pulse: float
    finite_key_rate_per_pulse: float
    secret_key_bits: int
    within_security_bound: bool
    epsilon_sec: float
    epsilon_cor: float
    references: str
    simulation_only: bool = True
    unvalidated_against_mission: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def estimate_decoy_finite_key(
    *,
    channel_loss_db: float = 20.0,
    num_pulses: int = 10_000_000_000,
    mu: float = 0.65,
    nu: float = 0.15,
    vacuum: float = 0.0,
    p_mu: float = 0.70,
    p_nu: float = 0.20,
    p_vac: float = 0.10,
    q_z: float = 0.85,
    detector_efficiency: float = 0.50,
    dark_count_rate: float = 1e-6,
    intrinsic_qber: float = 0.015,
    ec_efficiency: float = 1.16,
    epsilon_sec: float = 1e-10,
    epsilon_cor: float = 1e-12,
) -> DecoyFiniteKeyResult:
    """Compute asymptotic decoy-state and finite-key secret key length (Lim et al. 2014)."""
    if not (0.0 <= vacuum < nu < mu < 1.5):
        raise ValueError("Require 0 <= vacuum < nu < mu < 1.5")
    if abs((p_mu + p_nu + p_vac) - 1.0) > 1e-6:
        raise ValueError("p_mu + p_nu + p_vac must equal 1.0")
    if num_pulses <= 0 or channel_loss_db < 0:
        raise ValueError("num_pulses must be > 0 and channel_loss_db >= 0")

    q_x = 1.0 - q_z
    eta = (10.0 ** (-channel_loss_db / 10.0)) * detector_efficiency
    y0 = 2.0 * dark_count_rate  # Two SPAD detectors

    def gain(u: float) -> float:
        return 1.0 - (1.0 - y0) * math.exp(-eta * u)

    def error_gain(u: float) -> float:
        return 0.5 * y0 + intrinsic_qber * (1.0 - math.exp(-eta * u))

    tau0 = sum(p_u * math.exp(-u) for p_u, u in ((p_mu, mu), (p_nu, nu), (p_vac, vacuum)))
    tau1 = sum(p_u * u * math.exp(-u) for p_u, u in ((p_mu, mu), (p_nu, nu), (p_vac, vacuum)))

    # Expected asymptotic decoy-state single-photon yield Y1 and e1 (Ma et al. 2005; Lim et al. 2014 limit)
    q_mu, q_nu, q_w = gain(mu), gain(nu), gain(vacuum)
    eq_mu, eq_nu, eq_w = error_gain(mu), error_gain(nu), error_gain(vacuum)

    denom = mu * (nu - vacuum) - (nu ** 2 - vacuum ** 2)
    y1_asymp = max(
        0.0,
        (mu / denom) * (q_nu * math.exp(nu) - q_w * math.exp(vacuum) - ((nu ** 2 - vacuum ** 2) / (mu ** 2)) * (q_mu * math.exp(mu) - y0)),
    )
    e1_asymp = min(0.5, (eq_nu * math.exp(nu) - eq_w * math.exp(vacuum)) / max(y1_asymp * (nu - vacuum), 1e-30))
    q_z_avg = p_mu * q_mu + p_nu * q_nu + p_vac * q_w
    eq_z_avg = p_mu * eq_mu + p_nu * eq_nu + p_vac * eq_w
    e_z_asymp = eq_z_avg / max(q_z_avg, 1e-30)
    asymp_rate = max(
        0.0,
        q_z * (tau0 * y0 + tau1 * y1_asymp * (1.0 - _h2(e1_asymp)) - ec_efficiency * q_z_avg * _h2(e_z_asymp)),
    )

    # Expected finite-sample counts across signal, decoy, and vacuum states
    intensities = [(mu, p_mu, q_mu, eq_mu), (nu, p_nu, q_nu, eq_nu), (vacuum, p_vac, q_w, eq_w)]
    n_z_counts = {u: num_pulses * p_u * q_z * qu for u, p_u, qu, _ in intensities}
    m_x_counts = {u: num_pulses * p_u * q_x * qu for u, p_u, qu, _ in intensities}
    e_z_counts = {u: num_pulses * p_u * q_z * equ for u, p_u, _, equ in intensities}
    e_x_counts = {u: num_pulses * p_u * q_x * equ for u, p_u, _, equ in intensities}

    n_z_total = sum(n_z_counts.values())
    m_x_total = sum(m_x_counts.values())
    m_x_err_total = sum(e_x_counts.values())
    qber_z_obs = sum(e_z_counts.values()) / max(n_z_total, 1e-30)

    eps1 = epsilon_sec / 21.0
    delta_nz = math.sqrt(0.5 * max(n_z_total, 1.0) * math.log(1.0 / eps1))
    delta_mx = math.sqrt(0.5 * max(m_x_total, 1.0) * math.log(1.0 / eps1))
    delta_mxe = math.sqrt(0.5 * max(m_x_err_total, 1.0) * math.log(1.0 / eps1))

    def _bound_n(counts: Dict[float, float], delta: float, p_map: Dict[float, float], sign: float) -> Dict[float, float]:
        return {u: max(0.0, (math.exp(u) / p_map[u]) * (c + sign * delta)) for u, c in counts.items()}

    p_map = {mu: p_mu, nu: p_nu, vacuum: p_vac}
    nz_minus = _bound_n(n_z_counts, delta_nz, p_map, -1.0)
    nz_plus = _bound_n(n_z_counts, delta_nz, p_map, +1.0)
    mx_minus = _bound_n(m_x_counts, delta_mx, p_map, -1.0)
    mx_plus = _bound_n(m_x_counts, delta_mx, p_map, +1.0)
    ex_plus = _bound_n(e_x_counts, delta_mxe, p_map, +1.0)
    ex_minus = _bound_n(e_x_counts, delta_mxe, p_map, -1.0)

    # Lim et al. (2014) Eq. (2) - (4)
    s_z0_l = max(0.0, tau0 * ((nu * nz_minus[vacuum] - vacuum * nz_plus[nu]) / (nu - vacuum)))
    s_x0_l = max(0.0, tau0 * ((nu * mx_minus[vacuum] - vacuum * mx_plus[nu]) / (nu - vacuum)))

    s_z1_l = max(
        0.0,
        (tau1 * mu / denom)
        * (nz_minus[nu] - nz_plus[vacuum] - ((nu ** 2 - vacuum ** 2) / (mu ** 2)) * (nz_plus[mu] - s_z0_l / tau0)),
    )
    s_x1_l = max(
        0.0,
        (tau1 * mu / denom)
        * (mx_minus[nu] - mx_plus[vacuum] - ((nu ** 2 - vacuum ** 2) / (mu ** 2)) * (mx_plus[mu] - s_x0_l / tau0)),
    )

    v_x1_u = max(0.0, tau1 * (ex_plus[nu] - ex_minus[vacuum]) / (nu - vacuum))
    raw_phase_err = min(0.5, v_x1_u / max(s_x1_l, 1e-30))
    phi_z1_u = min(0.5, raw_phase_err + _gamma_sampling(epsilon_sec, raw_phase_err, s_z1_l, s_x1_l))

    leak_ec = ec_efficiency * n_z_total * _h2(qber_z_obs)
    sec_penalty = 6.0 * math.log2(21.0 / epsilon_sec) + math.log2(2.0 / epsilon_cor)
    raw_key_bits = s_z0_l + s_z1_l * (1.0 - _h2(phi_z1_u)) - leak_ec - sec_penalty
    secret_key_bits = max(0, int(math.floor(raw_key_bits)))

    return DecoyFiniteKeyResult(
        channel_loss_db=channel_loss_db,
        num_pulses=num_pulses,
        mu_signal=mu,
        nu_decoy=nu,
        vacuum_intensity=vacuum,
        s_z0_lower=s_z0_l,
        s_z1_lower=s_z1_l,
        phi_z1_upper=phi_z1_u,
        observed_qber_z=qber_z_obs,
        asymptotic_decoy_rate_per_pulse=asymp_rate,
        finite_key_rate_per_pulse=secret_key_bits / float(num_pulses),
        secret_key_bits=secret_key_bits,
        within_security_bound=secret_key_bits > 0,
        epsilon_sec=epsilon_sec,
        epsilon_cor=epsilon_cor,
        references="Lo-Ma-Chen (PRL 2005); Ma et al. (PRA 2005); Lim et al. (PRA 2014)",
        simulation_only=True,
        unvalidated_against_mission=True,
    )
