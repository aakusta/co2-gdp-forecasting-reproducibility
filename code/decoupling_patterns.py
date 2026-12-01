"""Table 8: observed growth–emission patterns, energy-system changes and decoupling persistence.

Descriptive only. Uses observed (pre-imputation) values for the 58 national units in Appendix Table A1,
forecast-evaluation years 2005–2023. No model output is used.

Classification of a country-year (g = observed real GDP growth, %; dCO2 = % change in observed CO₂,
requiring observed values in t and t-1; g <= 0 counts as non-positive growth):
    Absolute decoupling        g > 0 and dCO2 < 0
    Relative decoupling        g > 0 and 0 <= dCO2 < g
    Growth without decoupling  g > 0 and dCO2 >= g
    Contraction, CO2 decline   g <= 0 and dCO2 < 0
    Contraction, CO2 increase  g <= 0 and dCO2 >= 0
Energy use per capita change (%) and renewable-share change (percentage points) use observed t and t-1
values only and report their own N. Country-years have equal weight. Persistence counts runs of
consecutive calendar years of absolute decoupling; a missing or unclassified year ends a run.

usage: python decoupling_patterns.py --panel <pre-imputation panel.csv> --countries <A1 csv> --out <dir>
"""
import argparse
from pathlib import Path

import pandas as pd

ORDER = ["Absolute decoupling", "Relative decoupling", "Growth without decoupling",
         "Contraction, CO2 decline", "Contraction, CO2 increase"]
YEARS = range(2005, 2024)


def classify(panel, countries):
    d = panel[panel["Country Code"].isin(countries)].copy()
    assert d["Country Code"].nunique() == 58 and not d.duplicated(["Country Code", "Year"]).any()
    d = d.sort_values(["Country Code", "Year"])
    grouped = d.groupby("Country Code")
    consecutive = grouped["Year"].diff() == 1

    def pct(column):
        return (100 * (d[column] / grouped[column].shift(1) - 1)).where(consecutive)

    d["co2_change_pct"] = pct("co2_emissions")
    d["energy_use_change_pct"] = pct("energy_use_pc")
    d["renewable_change_pp"] = (d["renewable_share"] - grouped["renewable_share"].shift(1)).where(consecutive)
    d = d[d["Year"].isin(YEARS)].assign(pattern=None)
    g, c = d["gdp_growth"].copy(), d["co2_change_pct"].copy()
    ok = g.notna() & c.notna()
    d.loc[ok & (g > 0) & (c < 0), "pattern"] = ORDER[0]
    d.loc[ok & (g > 0) & (c >= 0) & (c < g), "pattern"] = ORDER[1]
    d.loc[ok & (g > 0) & (c >= g), "pattern"] = ORDER[2]
    d.loc[ok & (g <= 0) & (c < 0), "pattern"] = ORDER[3]
    d.loc[ok & (g <= 0) & (c >= 0), "pattern"] = ORDER[4]
    return d[d["pattern"].notna()]


def summarise(c):
    rows = []
    for name in ORDER:
        s = c[c["pattern"] == name]
        energy, renew = s["energy_use_change_pct"].dropna(), s["renewable_change_pp"].dropna()
        rows.append({
            "pattern": name, "country_years": len(s), "share_pct": 100 * len(s) / len(c),
            "countries": s["Country Code"].nunique(),
            "gdp_growth_mean": s["gdp_growth"].mean(), "gdp_growth_median": s["gdp_growth"].median(),
            "co2_change_mean": s["co2_change_pct"].mean(), "co2_change_median": s["co2_change_pct"].median(),
            "energy_use_n": len(energy), "energy_use_change_mean": energy.mean(),
            "energy_use_change_median": energy.median(),
            "renewable_n": len(renew), "renewable_change_mean": renew.mean(),
            "renewable_change_median": renew.median(),
            "share_in_2009_2020_pct": 100 * s["Year"].isin([2009, 2020]).mean(),
        })
    return pd.DataFrame(rows)


def persistence(c):
    rows, runs_all = [], []
    for code, s in c.groupby("Country Code"):
        years = set(s.loc[s["pattern"] == ORDER[0], "Year"])
        runs, run = [], 0
        for year in YEARS:
            if year in years:
                run += 1
            elif run:
                runs.append(run); run = 0
        if run:
            runs.append(run)
        runs_all += runs
        rows.append({"country": code, "absolute_decoupling_years": len(years),
                     "longest_run": max(runs, default=0), "runs": " ".join(map(str, runs))})
    by_country = pd.DataFrame(rows)
    summary = pd.Series({
        "countries_classified": len(by_country),
        "countries_with_at_least_1_year": int((by_country.longest_run >= 1).sum()),
        "countries_with_run_at_least_2": int((by_country.longest_run >= 2).sum()),
        "countries_with_run_at_least_3": int((by_country.longest_run >= 3).sum()),
        "countries_with_run_at_least_5": int((by_country.longest_run >= 5).sum()),
        "number_of_runs": len(runs_all),
        "mean_run_length": sum(runs_all) / len(runs_all),
        "max_run_length": max(runs_all),
    })
    return by_country, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--panel", type=Path, required=True)
    parser.add_argument("--countries", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    countries = pd.read_csv(args.countries)["Country Code"]
    assert len(countries) == 58
    c = classify(pd.read_csv(args.panel), set(countries))
    assert len(c) == 1064 and c["Country Code"].nunique() == 56
    args.out.mkdir(parents=True, exist_ok=True)
    summarise(c).to_csv(args.out / "table8_growth_emission_patterns.csv", index=False)
    by_country, summary = persistence(c)
    by_country.to_csv(args.out / "table8_decoupling_persistence_by_country.csv", index=False)
    summary.to_csv(args.out / "table8_decoupling_persistence_summary.csv", header=["value"])
    c.pivot_table(index="Year", columns="pattern", values="Country Code", aggfunc="count") \
        .reindex(columns=ORDER).fillna(0).astype(int).to_csv(args.out / "table8_patterns_by_year.csv")
    print(f"Table 8: {len(c)} country-years, {c['Country Code'].nunique()} countries.")


if __name__ == "__main__":
    main()
