"""Which metadata term explains the most abundance variance in each BioProject, and what
conditioning on it would destroy.

This is the measurement pass that has to come before any iterative deconfounding. It conditions
on nothing. For every eligible project it:

  1. ranks the project's categorical terms by *adjusted* R^2 of log RPM - adjusted, because raw
     R^2 rewards cardinality and a term with one level per sample scores 1.0 for free;
  2. builds the aliasing graph: for each ordered pair of terms (X, Y), whether Y would still be
     identifiable after stratifying on X.

The second half is the part that decides whether depth >= 2 is ever worth building. Conditioning
on a covariate that aliases everything else does not deconfound a project, it empties it.

usage:
    python v2/scripts/mwas/variance_scan.py [--dataset totiviridae] [--min-project 6]
"""

import argparse
import pickle
import sys
from itertools import permutations
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.append(str(ROOT / "scripts"))
from dataset import add_dataset_argument, from_args  # noqa: E402

CACHE = ROOT / ".cache" / "mwas_setup"
PRIOR_RPM = 1.0      # 90.9% of the panel is 0 RPM and log(0) is -inf
FAMILY = "Totiviridae"


def to_pl(frame, columns):
    """pandas -> polars without pyarrow, normalising NaN in object columns to None."""
    data = {}
    for column in columns:
        series = frame[column]
        if series.dtype == object or str(series.dtype) == "str":
            data[column] = series.astype(object).where(series.notna(), None).to_numpy()
        else:
            data[column] = series.to_numpy()
    return pl.DataFrame(data)


def load(name):
    with open(CACHE / name, "rb") as handle:
        return pickle.load(handle)


def build_panel(dataset, min_project):
    """One RPM per biosample, plus the per-project coverage table, for eligible projects."""
    srarun = load("srarun_df.pickle")
    rfam = load("rfam_df.pickle")

    run_to_sample = pl.read_parquet(dataset.path("run_to_sample.parquet"))
    projects = set(run_to_sample["bioproject"].drop_nulls().unique().to_list())

    screened = to_pl(
        srarun[srarun["bio_project"].isin(projects)],
        ["run", "bio_sample", "bio_project", "spots"],
    )
    coverage = (
        screened.group_by("bio_project")
        .agg(pl.col("bio_sample").n_unique().cast(pl.Int64).alias("screened"))
        .join(
            run_to_sample.group_by("bioproject")
            .agg(pl.col("biosample").n_unique().cast(pl.Int64).alias("harvested")),
            left_on="bio_project", right_on="bioproject", how="left",
        )
        .with_columns(pl.col("harvested").fill_null(0))
        .with_columns((pl.col("screened") - pl.col("harvested")).alias("gap"))
    )
    eligible = coverage.filter(
        (pl.col("gap") <= 0) & (pl.col("screened") >= min_project)
    )["bio_project"].unique()

    hits = rfam[rfam["family_group"].str.startswith(FAMILY, na=False)]
    reads_per_run = (
        to_pl(hits, ["run_id", "n_reads"]).group_by("run_id").agg(pl.col("n_reads").sum())
    )
    panel = (
        screened.filter(pl.col("bio_project").is_in(eligible))
        .join(reads_per_run, left_on="run", right_on="run_id", how="left")
        .with_columns(pl.col("n_reads").fill_null(0))
        .filter((pl.col("spots") > 0) & pl.col("bio_sample").is_not_null())
        .with_columns((pl.col("n_reads") / pl.col("spots") * 1_000_000).alias("rpm"))
        .group_by("bio_project", "bio_sample")
        .agg(pl.col("rpm").mean().alias("rpm"))
        .rename({"bio_project": "bioproject", "bio_sample": "biosample"})
    )
    del srarun, rfam
    return panel, eligible, coverage


def build_tall(dataset, panel, eligible):
    """bioproject x term x biosample x value x rpm, for labelled categorical terms."""
    attributes = pl.read_parquet(dataset.path("biosample_attributes.parquet"))
    labels = pl.read_parquet(dataset.path("control_labels.parquet"))

    metadata = (
        attributes
        # stage 3's definition; anything else breaks the join to control_labels
        .with_columns(pl.coalesce("harmonized", "attribute_name").alias("term"))
        .filter(pl.col("term").is_not_null() & pl.col("value").is_not_null())
        .select("biosample", "term", "value")
        .unique()
    )
    ambiguous = metadata.group_by("biosample", "term").len().filter(pl.col("len") > 1)
    metadata = metadata.join(
        ambiguous.select("biosample", "term"), on=["biosample", "term"], how="anti"
    )

    fields = (
        labels.filter((pl.col("mwas_type") == "cat") & pl.col("bioproject").is_in(eligible))
        .select("bioproject", "term")
        .unique()
    )
    tall = (
        panel.join(metadata, on="biosample", how="inner")
        .join(fields, on=["bioproject", "term"], how="semi")
        .with_columns((pl.col("rpm") + PRIOR_RPM).log().alias("y"))
    )
    return tall


def variance_table(tall):
    """Adjusted R^2 of log RPM against each project/term, computed as a one-way ANOVA.

    Done with window functions rather than a regression per group: there are tens of thousands of
    groups and the closed form is identical for a single categorical predictor.
    """
    sizes = (
        tall.group_by("bioproject", "term", "value").len()
        .group_by("bioproject", "term")
        .agg(pl.col("len").min().alias("min_level_size"))
    )
    scored = tall.with_columns(
        pl.col("y").mean().over(["bioproject", "term"]).alias("grand_mean"),
        pl.col("y").mean().over(["bioproject", "term", "value"]).alias("level_mean"),
    )
    table = (
        scored.group_by("bioproject", "term")
        .agg(
            ((pl.col("y") - pl.col("grand_mean")) ** 2).sum().alias("ss_total"),
            ((pl.col("y") - pl.col("level_mean")) ** 2).sum().alias("ss_within"),
            pl.len().alias("n_samples"),
            pl.col("value").n_unique().alias("n_levels"),
        )
        .join(sizes, on=["bioproject", "term"], how="left")
    )
    return (
        table.with_columns(
            pl.when(pl.col("ss_total") > 0)
            .then(1 - pl.col("ss_within") / pl.col("ss_total"))
            .otherwise(None)
            .alias("r2"),
        )
        .with_columns(
            # 1 - (SS_within/(n-k)) / (SS_total/(n-1)); null where there are no residual df
            pl.when((pl.col("ss_total") > 0) & (pl.col("n_samples") > pl.col("n_levels")))
            .then(
                1
                - (pl.col("ss_within") / (pl.col("n_samples") - pl.col("n_levels")))
                / (pl.col("ss_total") / (pl.col("n_samples") - 1))
            )
            .otherwise(None)
            .alias("adj_r2")
        )
        .with_columns(
            # a term is only usable as a covariate if it leaves df behind and has replication
            (
                (pl.col("n_levels") >= 2)
                & (pl.col("n_levels") <= pl.col("n_samples") / 3)
                & (pl.col("min_level_size") >= 2)
            ).alias("usable_as_covariate")
        )
        .drop("ss_total", "ss_within")
    )


def aliasing_table(tall):
    """For each ordered pair (covariate, term): would `term` survive stratifying on `covariate`?

    `term` is identifiable only where at least two strata of `covariate` each still contain two
    or more of its levels - one stratum gives a within-stratum contrast but no replication of it,
    and zero strata means conditioning has deleted the term outright.
    """
    rows = []
    by_project = {}
    for record in tall.select("bioproject", "term", "biosample", "value").iter_rows():
        bioproject, term, biosample, value = record
        by_project.setdefault(bioproject, {}).setdefault(term, {})[biosample] = value

    for bioproject, terms in by_project.items():
        if len(terms) < 2:
            continue
        for covariate, term in permutations(terms, 2):
            shared = set(terms[covariate]) & set(terms[term])
            if len(shared) < 2:
                continue
            strata = {}
            for biosample in shared:
                strata.setdefault(terms[covariate][biosample], set()).add(terms[term][biosample])
            informative = sum(1 for levels in strata.values() if len(levels) >= 2)
            rows.append({
                "bioproject": bioproject,
                "covariate": covariate,
                "term": term,
                "n_strata": len(strata),
                "informative_strata": informative,
                "levels_before": len(set(terms[term][b] for b in shared)),
                "identifiable": informative >= 2,
                "partly_identifiable": informative == 1,
            })
    schema = {
        "bioproject": pl.Utf8, "covariate": pl.Utf8, "term": pl.Utf8,
        "n_strata": pl.Int64, "informative_strata": pl.Int64, "levels_before": pl.Int64,
        "identifiable": pl.Boolean, "partly_identifiable": pl.Boolean,
    }
    return pl.DataFrame(rows, schema=schema)


def report(variance, aliasing, dominant_r2):
    print("\n" + "=" * 78)
    print("TERM-LEVEL VARIANCE")
    print("=" * 78)
    print(f"project/term pairs scored : {variance.height:,}")
    print(f"projects                  : {variance['bioproject'].n_unique():,}")
    usable = variance.filter(pl.col("usable_as_covariate"))
    print(f"usable as a covariate     : {usable.height:,} "
          f"({usable.height / variance.height:.1%})")

    print("\nwhy adjusted R^2 matters - raw vs adjusted, over all scored pairs:")
    print(f"  mean raw R^2      : {variance['r2'].mean():.3f}")
    print(f"  mean adjusted R^2 : {variance['adj_r2'].mean():.3f}")
    print(f"  pairs with R^2 = 1 but no residual df: "
          f"{variance.filter(pl.col('adj_r2').is_null()).height:,}")

    best = (
        usable.filter(pl.col("adj_r2").is_not_null())
        .sort("adj_r2", descending=True)
        .group_by("bioproject", maintain_order=True)
        .first()
    )
    print(f"\nprojects with at least one usable covariate: {best.height:,}")
    for threshold in (0.3, 0.5, 0.7, 0.9):
        hits = best.filter(pl.col("adj_r2") >= threshold)
        print(f"  top adjusted R^2 >= {threshold:.1f} : {hits.height:,} projects "
              f"({hits.height / best.height:.1%})")

    print(f"\nterms most often the dominant covariate (adj R^2 >= {dominant_r2}):")
    dominant = best.filter(pl.col("adj_r2") >= dominant_r2)
    with pl.Config(tbl_rows=20, fmt_str_lengths=40):
        print(
            dominant.group_by("term")
            .agg(pl.len().alias("projects"), pl.col("adj_r2").median().alias("median_adj_r2"))
            .sort("projects", descending=True)
            .head(20)
        )

    print("\n" + "=" * 78)
    print("ALIASING")
    print("=" * 78)
    if aliasing.is_empty():
        print("no project has two comparable terms")
        return best, dominant
    print(f"ordered (covariate, term) pairs : {aliasing.height:,} "
          f"across {aliasing['bioproject'].n_unique():,} projects")
    print(f"  term stays identifiable       : {aliasing['identifiable'].sum():,} "
          f"({aliasing['identifiable'].mean():.1%})")
    print(f"  only one informative stratum  : {aliasing['partly_identifiable'].sum():,} "
          f"({aliasing['partly_identifiable'].mean():.1%})")
    destroyed = aliasing.filter(~pl.col("identifiable") & ~pl.col("partly_identifiable"))
    print(f"  term destroyed outright       : {destroyed.height:,} "
          f"({destroyed.height / aliasing.height:.1%})")

    # the number that decides whether iterative conditioning is worth building
    survivable = (
        aliasing.join(dominant.select("bioproject", pl.col("term").alias("covariate")),
                      on=["bioproject", "covariate"], how="semi")
    )
    if not survivable.is_empty():
        print(f"\nconditioning specifically on each project's dominant covariate:")
        print(f"  other terms examined        : {survivable.height:,}")
        print(f"  still identifiable after it : {survivable['identifiable'].sum():,} "
              f"({survivable['identifiable'].mean():.1%})")
        print(f"  projects retaining >=1 term : "
              f"{survivable.filter(pl.col('identifiable'))['bioproject'].n_unique():,} "
              f"of {survivable['bioproject'].n_unique():,}")
    return best, dominant


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    add_dataset_argument(parser)
    parser.add_argument("--min-project", type=int, default=6,
                        help="smallest screened-biosample count a project may have")
    parser.add_argument("--dominant-r2", type=float, default=0.5,
                        help="adjusted R^2 at which a covariate counts as dominant")
    args = parser.parse_args()
    dataset = from_args(args)

    print(f"dataset {dataset}; building the abundance panel ...")
    panel, eligible, _coverage = build_panel(dataset, args.min_project)
    print(f"  panel: {panel.height:,} biosamples, {len(eligible):,} eligible projects")

    tall = build_tall(dataset, panel, eligible)
    print(f"  tall : {tall.height:,} rows, "
          f"{tall.select(pl.struct('bioproject', 'term').n_unique()).item():,} project/term pairs")

    variance = variance_table(tall).sort("bioproject", "adj_r2", descending=[False, True])
    aliasing = aliasing_table(tall)
    best, dominant = report(variance, aliasing, args.dominant_r2)

    variance.write_parquet(dataset.path("variance_scan.parquet"))
    aliasing.write_parquet(dataset.path("variance_aliasing.parquet"))
    print(f"\nwritten {dataset.path('variance_scan.parquet')}")
    print(f"written {dataset.path('variance_aliasing.parquet')}")

    for project in ("PRJNA809314", "PRJNA648363"):
        rows = variance.filter(pl.col("bioproject") == project)
        if rows.is_empty():
            continue
        print(f"\n--- {project} ---")
        with pl.Config(tbl_cols=9, fmt_str_lengths=26):
            print(rows.select("term", "n_samples", "n_levels", "min_level_size",
                              "r2", "adj_r2", "usable_as_covariate"))
        pairs = aliasing.filter(pl.col("bioproject") == project)
        if not pairs.is_empty():
            with pl.Config(tbl_cols=9, fmt_str_lengths=26):
                print(pairs.select("covariate", "term", "n_strata", "informative_strata",
                                   "identifiable", "partly_identifiable"))


if __name__ == "__main__":
    main()
