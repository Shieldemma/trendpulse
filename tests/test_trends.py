import math

import pandas as pd

from trendpulse import report, site, trends


def test_two_proportion_matches_textbook():
    z, p = trends.two_proportion(60, 200, 40, 200)
    assert math.isclose(z, 2.3094, abs_tol=1e-3)
    assert math.isclose(p, 0.0209, abs_tol=1e-3)


def test_ratio_ci_contains_point_estimate():
    lo, hi = trends.ratio_ci(30, 100, 20, 100)
    assert lo < 1.5 < hi


def test_momentum_recovers_planted_truth(synthetic_posts):
    df = trends.prepare(synthetic_posts)
    w = trends.windows(df, trends.as_of_date(df))
    mom = trends.theme_momentum(df, w).set_index("theme")
    assert not w.reduced and w.days == 90
    # Crypto share planted to double, Healthcare to halve, Security flat
    assert mom.loc["Crypto", "direction"] == "rising"
    assert 0.6 < mom.loc["Crypto", "change"] < 1.4
    assert mom.loc["Healthcare", "direction"] == "falling"
    assert mom.loc["Security", "direction"] == "flat"
    assert mom.loc["Crypto", "change_low"] < mom.loc["Crypto", "change"] < mom.loc["Crypto", "change_high"]


def test_short_history_uses_reduced_windows(synthetic_posts):
    df = trends.prepare(synthetic_posts[synthetic_posts["created_at"] > pd.Timestamp("2026-11-01", tz="UTC")])
    w = trends.windows(df, trends.as_of_date(df))
    assert w.reduced and w.days < 90


def test_emerging_terms_finds_planted_phrase(synthetic_posts):
    df = trends.prepare(synthetic_posts)
    terms = trends.emerging_terms(df, trends.as_of_date(df))
    assert any("remittance" in t for t in terms["term"]), "planted phrase not found"
    # one phrase is reported once, not as every overlapping piece of it
    assert sum("remittance" in t for t in terms["term"]) == 1


def test_build_bundle_and_site(synthetic_posts, tmp_path):
    bundle = report.build(synthetic_posts)
    assert bundle["summary"]["posts_total"] == len(synthetic_posts)
    assert bundle["signals"], "expected problem signals in the last week"
    assert "Crypto" in bundle["weekly"]["series"]
    md = report.markdown(bundle)
    assert "Rising themes" in md and "Crypto" in md
    path = site.write(bundle, tmp_path / "site")
    html = path.read_text()
    assert "/*__DATA__*/null" not in html and '"as_of"' in html
