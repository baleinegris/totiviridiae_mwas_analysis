"""Record how many findings, pairs and clusters survive each filtering step, for the funnel Sankey.

Every step in the pipeline writes one row here, so the whole funnel from the raw MWAS findings down to the
significant clusters lives in one CSV. Each notebook calls `record(...)` as it applies a filter:

    import sys; sys.path.append("..")
    from pipeline_funnel import record

    record(step=1, stage="Effect size filter", unit="findings", n_in=n_before, n_kept=df.height,
           dropped_label="|Cohen's d| < 0.2 or undefined", script="generate_hypotheses.ipynb")

`record` upserts on `step`, so re-running one notebook refreshes only its own rows and leaves the rest alone.

Each virus family keeps its own funnel, in outputs/<dataset>/pipeline_funnel.csv. `record` writes to whichever
dataset is current, so a notebook that called `use(...)` from dataset.py at the top needs nothing more here.

Running this file instead rebuilds every row from the saved parquet files, without re-running any of the LLM
steps. Use it after a full pipeline run, or to fill in the funnel for a run whose notebooks predate this file:

    python scripts/pipeline_funnel.py --dataset narnaviridae

usage: python pipeline_funnel.py [--dataset NAME] [--funnel PATH] [--data DIR]

The units change along the way: findings become candidate pairs, pairs become clusters, and from the clustering
on the funnel counts clusters. `stage` names what survives each step, `unit` says what is being counted, and `main_path` marks the single
chain from raw findings to significant clusters, so a Sankey can take just those rows and treat the rest as detail.
"""

import argparse
import csv
from pathlib import Path

from dataset import add_dataset_argument, current, from_args

COLUMNS = [
    "step",
    "stage",
    "unit",
    "n_in",
    "n_kept",
    "n_dropped",
    "dropped_label",
    "main_path",
    "script",
    "note",
]


def read_funnel(path=None):
    """The funnel rows currently on disk, keyed by step."""
    path = current().funnel_path if path is None else path
    if not Path(path).exists():
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        return {int(row["step"]): row for row in csv.DictReader(f)}


def write_funnel(rows, path=None):
    path = current().funnel_path if path is None else Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        writer.writeheader()
        for step in sorted(rows):
            writer.writerow(rows[step])


def record(step, stage, unit, n_in, n_kept, dropped_label="", script="", note="", main_path=True,
           path=None):
    """Add or replace the funnel row for this step, and return it.

    With no path it writes the funnel of the dataset dataset.use() last selected.
    """
    path = current().funnel_path if path is None else path
    row = {
        "step": step,
        "stage": stage,
        "unit": unit,
        "n_in": int(n_in),
        "n_kept": int(n_kept),
        "n_dropped": int(n_in) - int(n_kept),
        "dropped_label": dropped_label,
        "main_path": str(bool(main_path)).lower(),
        "script": script,
        "note": note,
    }
    rows = read_funnel(path)
    rows[step] = row
    write_funnel(rows, path)
    print(f"step {step}: {stage} kept {row['n_kept']}/{row['n_in']} {unit}"
          + (f", dropped {row['n_dropped']} ({dropped_label})" if row["n_dropped"] else ""))
    return row


# ── rebuilding the whole funnel from the saved data ──────────────────────────────────────────────────────────


def rebuild(data_dir=None, path=None):
    """Recompute every step from the parquet files the pipeline already wrote."""
    import polars as pl

    dataset = current()
    data_dir = dataset.data_dir if data_dir is None else Path(data_dir)
    path = dataset.funnel_path if path is None else Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def read(name):
        return pl.read_parquet(data_dir / f"{name}.parquet")

    # ── generate_hypotheses.ipynb: Cohen's d from the raw MWAS results, then the effect size filter
    results = read("results")
    n1, n2 = pl.col("count_positive"), pl.col("count_negative")
    pooled_std = (
        ((n1 - 1) * pl.col("std_positive").fill_null(0) ** 2 + (n2 - 1) * pl.col("std_negative").fill_null(0) ** 2)
        / (n1 + n2 - 2)
    ).sqrt()
    cohens_d = (pl.col("mean_positive") - pl.col("mean_negative")) / pooled_std
    kept = results.filter(cohens_d.is_finite() & (cohens_d.abs() >= 0.2))
    record(1, "Findings with a usable effect size", "findings", results.height, kept.height,
           "|Cohen's d| < 0.2, or undefined because the pooled standard deviation is zero",
           "generate_hypotheses.ipynb", path=path)

    hypotheses = read("results_with_hypotheses")
    n_empty = hypotheses.filter(pl.col("response") == "").height
    record(2, "Findings with a hypothesis", "findings", hypotheses.height, hypotheses.height - n_empty,
           "LLM request failed and left an empty response", "generate_hypotheses.ipynb",
           note="empty responses stay in the table and are still embedded, so nothing is removed here",
           path=path)

    # ── embed_findings.ipynb: each finding is paired with its nearest neighbours in embedding space
    pairs = read("hypotheses_pairs")
    findings = read("hypotheses_processed_results")
    blocking = round(pairs.height / findings.height)
    record(3, "Candidate pairs from embedding", "pairs", pairs.height, pairs.height, "",
           "embed_findings.ipynb", main_path=False,
           note=f"{findings.height} findings x BLOCKING_PARAM {blocking} nearest neighbours", path=path)

    # ── link_findings.ipynb: an LLM judges each pair related or not
    linked = read("hypotheses_linked_findings")
    n_no = linked.filter(pl.col("findings_related") == False).height  # noqa: E712
    n_yes = linked.filter(pl.col("findings_related") == True).height  # noqa: E712
    n_unparsed = linked.height - n_yes - n_no
    record(4, "Pairs judged related", "pairs", linked.height, linked.height - n_no,
           "LLM judged the two findings unrelated", "link_findings.ipynb", main_path=False, path=path)
    record(5, "Related pairs parsed", "pairs", linked.height - n_no, n_yes,
           "response was not a clear Yes or No", "link_findings.ipynb", main_path=False, path=path)

    # ── leiden_clustering.ipynb: related pairs become edges, findings become clusters
    related = read("hypotheses_related_findings")
    edges = (
        related.filter(pl.col("row_1") != pl.col("row_2"))
        .select(
            pl.min_horizontal("row_1", "row_2").alias("source"),
            pl.max_horizontal("row_1", "row_2").alias("target"),
        )
        .unique()
    )
    record(6, "Unique undirected edges", "pairs", related.height, edges.height,
           "the same pair in both directions, or a finding paired with itself", "leiden_clustering.ipynb",
           main_path=False, path=path)

    clustered = read("hypotheses_clusters")
    sizes = clustered.group_by("cluster_id").len()
    n_singleton = sizes.filter(pl.col("len") == 1).height
    record(7, "Findings in a multi-finding cluster", "findings", clustered.height,
           clustered.height - n_singleton, "no related pairs, so the finding is its own cluster",
           "leiden_clustering.ipynb", path=path)
    record(8, "Multi-finding clusters", "clusters", sizes.height, sizes.height - n_singleton,
           "singleton cluster, nothing to combine", "leiden_clustering.ipynb",
           note="the unit changes here, from findings to the clusters they group into", path=path)

    # ── cluster_hypotheses.ipynb: one LLM hypothesis and classification per cluster
    cluster_hypotheses = read("cluster_hypotheses")
    n_unnamed = cluster_hypotheses.filter(pl.col("variable_name").is_null()).height
    n_blank = cluster_hypotheses.filter(pl.col("response") == "").height
    record(9, "Cluster hypotheses parsed", "clusters", cluster_hypotheses.height,
           cluster_hypotheses.height - n_unnamed, "response empty or not parseable as four tab separated fields",
           "cluster_hypotheses.ipynb", main_path=False,
           note=f"{n_blank} empty responses, {n_unnamed - n_blank} missing a tab; this annotates clusters and "
                "does not filter them", path=path)

    # ── cluster_significance.ipynb: signed Stouffer across BioProjects, then BH
    significance = read("cluster_significance")
    n_clusters = sizes.filter(pl.col("len") > 1).height
    record(10, "Clusters scored", "clusters", n_clusters, significance.height,
           "every finding dropped as a mirror pair, leaving nothing to combine", "cluster_significance.ipynb",
           note=f"{int(significance['n_mirror_dropped'].sum())} mirrored findings dropped in total", path=path)

    n_testable = significance.filter(pl.col("n_bioprojects") >= 2).height
    record(11, "Clusters testable across studies", "clusters", significance.height, n_testable,
           "spans a single BioProject, so it gets no q-value", "cluster_significance.ipynb", path=path)

    passing_q = significance.filter(pl.col("qvalue") < 0.05)
    record(12, "Clusters passing FDR", "clusters", n_testable, passing_q.height,
           "BH q-value >= 0.05", "cluster_significance.ipynb", path=path)

    # ── volcano_plot.ipynb: the consistency checks a cluster has to pass to count as significant
    homogeneous = passing_q.filter(pl.col("heterogeneity_pvalue") > 0.05)
    record(13, "Clusters consistent across studies", "clusters", passing_q.height, homogeneous.height,
           "heterogeneity p <= 0.05, the BioProjects disagree more than chance", "volcano_plot.ipynb", path=path)

    agreeing_studies = homogeneous.filter(pl.col("direction_consistency") > 0.8)
    record(14, "Clusters whose BioProjects agree", "clusters", homogeneous.height, agreeing_studies.height,
           "direction consistency <= 0.8 across the BioProject means", "volcano_plot.ipynb", path=path)

    agreeing_findings = agreeing_studies.filter(pl.col("finding_consistency") > 0.8)
    record(15, "Significant clusters", "clusters", agreeing_studies.height, agreeing_findings.height,
           "finding consistency <= 0.8, the findings inside the cluster disagree", "volcano_plot.ipynb", path=path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_argument(parser)
    parser.add_argument("--funnel", type=Path, default=None, help="the CSV to write, by default the dataset's")
    parser.add_argument("--data", type=Path, default=None,
                        help="the folder holding the pipeline parquets, by default the dataset's")
    args = parser.parse_args()
    dataset = from_args(args)
    funnel = args.funnel or dataset.funnel_path
    print(f"dataset {dataset}, reading from {args.data or dataset.data_dir}")
    rebuild(args.data, funnel)
    print(f"\nwrote {funnel}")


if __name__ == "__main__":
    main()
