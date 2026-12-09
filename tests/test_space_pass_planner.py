"""Task D3: Ground-station TLE pass planner tests."""

import datetime as dt

from abirqu.quantum_communication.pass_planner import (
    GroundStation,
    find_passes,
    parse_tle,
)

# Historical ISS (ZARYA) NORAD 2-line element set
ISS_TLE_1 = "1 25544U 98067A   24280.51423611  .00016717  00000+0  30112-3 0  9995"
ISS_TLE_2 = "2 25544  51.6398  42.1200 0006234 115.2400 244.9100 15.49561032475829"


def test_parse_iss_tle_and_find_bengaluru_passes():
    el = parse_tle(ISS_TLE_1, ISS_TLE_2, name="ISS")
    assert abs(el.inclination_deg - 51.6398) < 1e-4
    assert abs(el.mean_motion_rev_day - 15.49561032) < 1e-7

    gs = GroundStation(name="Bengaluru-ISTRAC", latitude_deg=13.03, longitude_deg=77.57, altitude_km=0.92)
    passes = find_passes(
        ISS_TLE_1,
        ISS_TLE_2,
        gs,
        dt.datetime(2024, 10, 6, 12, 0, 0, tzinfo=dt.timezone.utc),
        hours=24.0,
        min_elevation_deg=10.0,
        step_seconds=15,
        seed=42,
    )
    # In 24 hours at mid/low latitude with 10 deg mask, ISS (51.6 deg inc, ~15.5 rev/day) yields 2-6 passes.
    assert 1 <= len(passes) <= 8
    for p in passes:
        assert p.simulation_only is True
        assert p.unvalidated_against_mission is True
        assert 10.0 <= p.max_elevation_deg <= 90.0
        assert 400.0 <= p.min_slant_range_km <= 2200.0
        assert 30.0 <= p.duration_s <= 900.0
        assert p.estimated_key_bits >= 0
    assert any(p.estimated_key_bits > 0 for p in passes)
