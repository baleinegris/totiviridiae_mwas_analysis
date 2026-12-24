"""Depth-1 conditioned MWAS: stratify each project on its most explanatory metadata term,
then test every other term within those strata.

Rationale is in the measurement pass (variance_scan.py). Each project gets at most one covariate,
chosen as the term with the highest *adjusted* R^2 of log RPM. Conditioning is by stratification
rather than regression, so the test stays a rank test and no additivity is assumed, and the
covariate is recorded on every row - a conditioned result is only interpretable next to the thing
it was conditioned on.

The covariate is picked on explanatory power alone and is usually biological (genotype, strain,
source_name). That is a deliberate choice: conditioning on biology can remove a mediated effect,
so `conditioned_on` is part of the output contract, not a footnote.

The test is van Elteren's stratified Wilcoxon: a weighted sum of within-stratum rank sums, with
locally-most-powerful weights 1/(n_h + 1) and a tie-corrected variance. It is asymptotic, so
unlike a Monte Carlo permutation test it has no resolution floor - but the *combinatorial* floor
still applies, and `p_floor` reports it as 2 / prod_h C(n_h, n_1h).

usage:
    python v2/scripts/mwas/conditioned_mwas.py [--dataset totiviridae] [--covariate-r2 0.5]
"""

import argparse
import sys
from math import comb, sqrt
from pathlib import Path

import numpy as np
import polars as pl
from scipy import stats
from statsmodels.stats.multitest import multipletests

sys.path.append(str(Path(__file__).resolve().parent))
from variance_scan import build_panel, build_tall, variance_table  # noqa: E402

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "scripts"))
from dataset import add_dataset_argument, from_args  # noqa: E402

PRIOR_RPM = 1.0
ALPHA = 0.05


def van_elteren(strata):
    """Stratified Wilcoxon over [(x, y), ...], one pair of arrays per stratum.

    Returns (z, p_value, p_floor, n_informative, n_value, n_reference). Strata missing either arm
    carry no information about the contrast and are dropped. p_floor is the smallest two-sided
    p-value the within-stratum permutation null could produce, which is what `powered` is judged
    against - the normal approximation itself is unbounded, but the data are not.
    """
    statistic = maximal = variance = 0.0
    informative = n_value = n_reference = 0
    arrangements = 1

    for x, y in strata:
        n1, n2 = len(x), len(y)
        if n1 == 0 or n2 == 0:
            continue
        total = n1 + n2
        informative += 1
        n_value += n1
        n_reference += n2
        arrangements = min(arrangements * comb(total, n1), 10**18)

        pooled = np.concatenate([x, y])
        ranks = stats.rankdata(pooled)          # midranks, so ties are handled
        rank_sum = ranks[:n1].sum()
        expected = n1 * (total + 1) / 2
        weight = 1 / (total + 1)                # van Elteren's LMP weight

        if total > 1:
            _, counts = np.unique(pooled, return_counts=True)
            tie_term = float((counts ** 3 - counts).sum())
            stratum_var = (n1 * n2 / (12 * total * (total - 1))) * (
                (total ** 3 - total) - tie_term
            )
        else:
            stratum_var = 0.0

        statistic += weight * (rank_sum - expected)
        variance += weight ** 2 * stratum_var
        # the arm of interest occupying the top n1 ranks of this stratum
        maximal += weight * (sum(range(total - n1 + 1, total + 1)) - expected)

    if informative == 0 or variance <= 0:
        return None, None, None, informative, n_value, n_reference

    z = statistic / sqrt(variance)
    p_value = float(2 * stats.norm.sf(abs(z)))
    floor = min(1.0, 2 / arrangements) if maximal > 0 else 1.0
    return float(z), p_value, floor, informative, n_value, n_reference


def conditioned_log_fold(strata):
    """Stratum-size-weighted mean difference of log RPM - the conditioned effect size."""
    weighted = total = 0.0
    for x, y in strata:
        if len(x) == 0 or len(y) == 0:
            continue
        weight = len(x) + len(y)
        weighted += weight * (
            np.log(x + PRIOR_RPM).mean() - np.log(y + PRIOR_RPM).mean()
        )
        total += weight
    return float(weighted / total) if total else None


def choose_covariates(variance, threshold):
    """One covariate per project: the usable term with the highest adjusted R^2."""
    usable = variance.filter(pl.col("usable_as_covariate") & pl.col("adj_r2").is_not_null())
    return (
        usable.sort("adj_r2", descending=True)
        .group_by("bioproject", maintain_order=True)
        .first()
        .filter(pl.col("adj_r2") >= threshold)
        .select(
            "bioproject",
            pl.col("term").alias("conditioned_on"),
            pl.col("adj_r2").alias("covariate_adj_r2"),
            pl.col("n_levels").alias("covariate_levels"),
        )
    )


def run(tall, labels, covariates):
    """Every contrast of every term, conditioned on its project's covariate."""
    controls = {
        (row["bioproject"], row["term"]): [v for v in row["control_values"] if v is not None]
        for row in labels.iter_rows(named=True)
    }
    chosen = {row["bioproject"]: row for row in covariates.iter_rows(named=True)}

    # biosample -> covariate level, per project
    strata_lookup = {}
    for bioproject, term, biosample, value in tall.select(
        "bioproject", "term", "biosample", "value"
    ).iter_rows():
        if bioproject in chosen and term == chosen[bioproject]["conditioned_on"]:
            strata_lookup.setdefault(bioproject, {})[biosample] = value

    results = []
    for (bioproject, term), frame in tall.group_by(["bioproject", "term"]):
        if bioproject not in chosen or term == chosen[bioproject]["conditioned_on"]:
            continue
        assignment = strata_lookup.get(bioproject)
        if not assignment:
            continue

        distinct = frame["value"].n_unique()
        if distinct < 2 or distinct == frame.height:
            continue

        present = set(frame["value"].to_list())
        arm_controls = [v for v in controls.get((bioproject, term), []) if v in present]
        reference_kind = "control" if arm_controls else "rest"

        rows = list(
            zip(frame["biosample"].to_list(), frame["value"].to_list(), frame["rpm"].to_list())
        )
        for level in sorted(present):
            if level in arm_controls:
                continue
            strata, unconditioned_x, unconditioned_y = {}, [], []
            for biosample, value, rpm in rows:
                stratum = assignment.get(biosample)
                if stratum is None:
                    continue
                in_value = value == level
                if arm_controls:
                    in_reference = value in arm_controls
                else:
                    in_reference = not in_value
                if not (in_value or in_reference):
                    continue
                bucket = strata.setdefault(stratum, ([], []))
                bucket[0 if in_value else 1].append(rpm)
                (unconditioned_x if in_value else unconditioned_y).append(rpm)

            pairs = [(np.array(x), np.array(y)) for x, y in strata.values()]
            z, p_value, floor, informative, n_value, n_reference = van_elteren(pairs)
            if z is None:
                continue

            # the same contrast with no conditioning, so the gain can be attributed
            plain_x, plain_y = np.array(unconditioned_x), np.array(unconditioned_y)
            if len(plain_x) and len(plain_y):
                plain_p = float(
                    stats.mannwhitneyu(plain_x, plain_y, alternative="two-sided").pvalue
                )
                plain_floor = 2 / comb(len(plain_x) + len(plain_y), len(plain_x))
            else:
                plain_p = plain_floor = None

            covariate = chosen[bioproject]
            results.append({
                "bioproject": bioproject,
                "term": term,
                "value": level,
                "reference": reference_kind,
                "conditioned_on": covariate["conditioned_on"],
                "covariate_adj_r2": covariate["covariate_adj_r2"],
                "covariate_levels": covariate["covariate_levels"],
                "n_informative_strata": informative,
                "identifiable": informative >= 2,
                "n_value": n_value,
                "n_reference": n_reference,
                "log2_fold_change": (lambda f: f / np.log(2) if f is not None else None)(
                    conditioned_log_fold(pairs)
                ),
                "z_van_elteren": z,
                "p_value": p_value,
                "p_floor": floor,
                "powered": floor <= ALPHA,
                "p_unconditioned": plain_p,
                "p_floor_unconditioned": plain_floor,
            })
    return pl.DataFrame(results)


def report(results, dataset):
    if results.is_empty():
        print("no conditioned contrasts produced")
        return
    print("\n" + "=" * 78)
    print("DEPTH-1 CONDITIONED MWAS")
    print("=" * 78)
    print(f"contrasts            : {results.height:,}")
    print(f"projects             : {results['bioproject'].n_unique():,}")
    print(f"identifiable (>=2 strata): {results['identifiable'].sum():,}")
    print(f"powered              : {results['powered'].sum():,}")

    # index first, filter second: indexing the filtered frame would renumber it from zero and
    # the join would then attach each q-value to the wrong row
    results = results.with_row_index("test_id")
    powered = results.filter(pl.col("powered"))
    reject, q_values, _, _ = multipletests(
        powered["p_value"].to_numpy(), alpha=ALPHA, method="fdr_bh"
    )
    results = (
        results.join(
            powered.select("test_id").with_columns(
                pl.Series("q_value", q_values), pl.Series("significant", reject)
            ),
            on="test_id", how="left",
        )
        .with_columns(pl.col("significant").fill_null(False))
        .sort("p_value")
    )
    assert results.filter(pl.col("significant") & ~pl.col("powered")).height == 0
    assert results.filter(pl.col("significant"))["p_value"].max() <= ALPHA
    print(f"significant at FDR {ALPHA:.0%}: {int(reject.sum()):,}")

    both = results.filter(
        pl.col("p_unconditioned").is_not_null() & pl.col("powered")
    )
    improved = both.filter(pl.col("p_value") < pl.col("p_unconditioned"))
    print(f"\nconditioning vs not, over {both.height:,} powered contrasts:")
    print(f"  p improved           : {improved.height:,} ({improved.height / both.height:.1%})")
    print(f"  median p ratio       : "
          f"{(both['p_value'] / both['p_unconditioned']).median():.3f}  (<1 means better)")
    gained = both.filter(
        pl.col("significant") & (pl.col("p_unconditioned") > ALPHA)
    )
    print(f"  newly below {ALPHA} after conditioning and FDR-significant: {gained.height:,}")

    print("\nmost-used covariates:")
    with pl.Config(tbl_rows=10, fmt_str_lengths=30):
        print(
            results.group_by("conditioned_on")
            .agg(pl.col("bioproject").n_unique().alias("projects"),
                 pl.len().alias("contrasts"),
                 pl.col("covariate_adj_r2").median().alias("median_adj_r2"))
            .sort("projects", descending=True).head(10)
        )

    out = dataset.path("mwas_v5_conditioned.parquet")
    results.write_parquet(out)
    print(f"\nwritten {out}")
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_dataset_argument(parser)
    parser.add_argument("--min-project", type=int, default=6)
    parser.add_argument("--covariate-r2", type=float, default=0.5,
                        help="adjusted R^2 a term needs before it is used as the covariate")
    args = parser.parse_args()
    dataset = from_args(args)

    print(f"dataset {dataset}; building the abundance panel ...")
    panel, eligible, _coverage = build_panel(dataset, args.min_project)
    tall = build_tall(dataset, panel, eligible)
    print(f"  tall: {tall.height:,} rows")

    variance = variance_table(tall)
    covariates = choose_covariates(variance, args.covariate_r2)
    print(f"  projects with a covariate at adj R^2 >= {args.covariate_r2}: {covariates.height:,}")

    labels = pl.read_parquet(dataset.path("control_labels.parquet")).filter(
        pl.col("mwas_type") == "cat"
    ).select("bioproject", "term", "control_values")

    results = run(tall, labels, covariates)
    results = report(results, dataset)

    for project in ("PRJNA809314", "PRJNA648363"):
        rows = results.filter(pl.col("bioproject") == project) if results is not None else None
        print(f"\n--- {project} ---")
        if rows is None or rows.is_empty():
            print("  no conditioned contrasts (no covariate cleared the threshold)")
            continue
        with pl.Config(tbl_cols=12, fmt_str_lengths=28, tbl_rows=20):
            print(rows.select("term", "value", "conditioned_on", "n_value", "n_reference",
                              "n_informative_strata", "log2_fold_change", "z_van_elteren",
                              "p_value", "p_floor", "p_unconditioned", "significant"))


if __name__ == "__main__":
    main()
