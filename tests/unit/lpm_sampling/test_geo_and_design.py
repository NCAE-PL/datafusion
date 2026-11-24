r"""Design guarantees and the geographic traps.

The point of the Local Pivotal Method over picking units by hand is that the
result is a PROBABILITY SAMPLE: every unit's inclusion probability is exactly
what was assigned, so 1/pi is a valid design weight and estimates have
defensible standard errors. These tests pin the properties that claim rests on,
plus the two geographic traps that silently break a global design.

CPU only, no network. Run from the DataFusion repository root:

    uv run --no-sync pytest tests/unit/lpm_sampling/test_geo_and_design.py
"""

import numpy as np
from numpy.typing import NDArray

from datafusion.vendor import lpm_sampling


def clustered_frame(n_points: int = 600, seed: int = 3) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """A frame with real clustering, which is what spatial balance is about."""
    rng = np.random.default_rng(seed)
    centres = rng.uniform(-60.0, 60.0, size=(6, 2))
    lat = []
    lon = []

    for centre in centres:
        lat.extend(rng.normal(centre[0], 3.0, n_points // 8))
        lon.extend(rng.normal(centre[1], 3.0, n_points // 8))

    lat.extend(rng.uniform(-60.0, 60.0, n_points - len(lat)))
    lon.extend(rng.uniform(-180.0, 180.0, n_points - len(lon)))
    lat = np.clip(np.array(lat), -89.0, 89.0)
    lon = ((np.array(lon) + 180.0) % 360.0) - 180.0

    return lat, lon


def test_inclusion_probabilities_are_respected() -> None:
    """The defining property: E[selected] == pi, per city.

    If this drifts, every design weight in the manifest is wrong and the
    "probability sample" claim in the paper is false.
    """
    rng = np.random.default_rng(11)
    lat, lon = clustered_frame(200, seed=5)
    xyz = lpm_sampling.unit_sphere_xyz(lat, lon)
    sizes = rng.gamma(2.0, 50000.0, size=len(lat))
    pi, _certainty = lpm_sampling.pi_from_size(sizes, 30)

    replicates = 4000
    counts = np.zeros(len(pi))

    for _ in range(replicates):
        counts[lpm_sampling.lpm(pi, xyz, rng=rng)] += 1.0

    frequency = counts / replicates
    se = np.sqrt(np.maximum(pi * (1.0 - pi), 1e-12) / replicates)
    worst = float(np.max(np.abs(frequency - pi) / se))

    assert worst < 5.0, (
        f"inclusion probabilities are off by up to {worst:.2f} Monte Carlo SE -- the "
        "sampler is biased and the design weights would be fiction"
    )


def test_sample_size_and_capping_are_exact() -> None:
    """sum(pi) == n must hold exactly, including with certainty units."""
    sizes = np.array([5e7, 4e7, 1e5, 2e5, 3e5, 1e4, 5e4, 8e4], dtype=float)
    pi, certainty = lpm_sampling.pi_from_size(sizes, 4)

    assert abs(pi.sum() - 4.0) < 1e-9, f"pi must sum to n, got {pi.sum():.9f}"
    assert pi.max() <= 1.0 + 1e-12, "an inclusion probability exceeded 1"
    assert len(certainty) >= 1, "the two megacities should become certainty units"

    lat, lon = clustered_frame(80, seed=9)
    xyz = lpm_sampling.unit_sphere_xyz(lat[:8], lon[:8])

    for seed in range(20):
        selected = lpm_sampling.lpm(pi, xyz, rng=np.random.default_rng(seed))
        assert len(selected) == 4, f"sample size drifted to {len(selected)}"

        for unit in certainty:
            assert unit in selected, "a certainty unit was not selected"


def test_antimeridian_neighbours_stay_neighbours() -> None:
    """Cities either side of the date line are neighbours, not opposites.

    In raw degrees Suva (+178) and Apia (-172) are 350 apart, so a degree-space
    sampler treats the Pacific rim as empty on both sides and will select both.
    Unit-sphere chord distance has no seam.
    """
    suva = lpm_sampling.unit_sphere_xyz([-18.14], [178.44])
    apia = lpm_sampling.unit_sphere_xyz([-13.83], [-171.77])
    london = lpm_sampling.unit_sphere_xyz([51.51], [-0.13])

    across_dateline = float(lpm_sampling.great_circle_km(suva[0], apia[0]))
    to_london = float(lpm_sampling.great_circle_km(suva[0], london[0]))

    assert 1000.0 < across_dateline < 1600.0, f"Suva to Apia should be ~1200 km, got {across_dateline:.0f} km"
    assert across_dateline < to_london, "the date line was treated as a real gap"

    degree_gap = abs(178.44 - (-171.77))
    assert degree_gap > 350.0, "sanity: raw degrees really are misleading here"


def test_great_circle_matches_known_distance() -> None:
    """London-Paris comes out at about 344 km."""
    london = lpm_sampling.unit_sphere_xyz([51.5074], [-0.1278])
    paris = lpm_sampling.unit_sphere_xyz([48.8566], [2.3522])
    km = float(lpm_sampling.great_circle_km(london[0], paris[0]))

    assert abs(km - 344.0) < 6.0, f"London-Paris came out {km:.1f} km, expected ~344"


def test_high_latitude_is_not_stretched() -> None:
    """One degree of longitude is ~48 km at Reykjavik, not 111 km.

    Treating degrees as isotropic over-weights east-west separation with
    latitude, which biases spread in exactly the places city density changes.
    """
    a = lpm_sampling.unit_sphere_xyz([64.1466], [-21.9426])
    b = lpm_sampling.unit_sphere_xyz([64.1466], [-20.9426])
    km = float(lpm_sampling.great_circle_km(a[0], b[0]))

    assert 40.0 < km < 56.0, f"one degree of longitude at 64N came out {km:.1f} km"


def test_lpm_spreads_better_than_a_spatially_blind_design() -> None:
    """LPM must beat randomised systematic pps on Voronoi balance.

    Averaged over replicates: a single draw of either design proves nothing,
    because the balance index varies substantially between draws.
    """
    lat, lon = clustered_frame(800, seed=17)
    xyz = lpm_sampling.unit_sphere_xyz(lat, lon)
    rng = np.random.default_rng(23)
    sizes = rng.gamma(2.0, 30000.0, size=len(lat))
    pi, _ = lpm_sampling.pi_from_size(sizes, 60)

    balanced = []
    blind = []

    for replicate in range(12):
        balanced.append(
            lpm_sampling.spatial_balance(pi, xyz, lpm_sampling.lpm(pi, xyz, rng=np.random.default_rng(100 + replicate)))
        )
        blind.append(
            lpm_sampling.spatial_balance(
                pi, xyz, lpm_sampling.systematic_pps(pi, rng=np.random.default_rng(500 + replicate))
            )
        )

    assert np.mean(balanced) < 0.75 * np.mean(blind), (
        f"LPM balance {np.mean(balanced):.4f} vs blind {np.mean(blind):.4f} -- the spatial method is not spreading"
    )
