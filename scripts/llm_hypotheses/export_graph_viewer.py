"""Export Leiden clusters of related findings to the MwasGraphViz viewer format.

Reads the clusters from leiden_clustering.ipynb, the related pairs from link_findings.ipynb, the cluster hypotheses
from cluster_hypotheses.ipynb and the cluster significance from cluster_significance.ipynb, and writes
clusters.csv {name, cluster_id, pvalue, cohens_d}, edges.csv {name1, name2, score} and cluster_info.json
{cluster_id: {hypothesis, variable_name, classification, causal, stats, significant}} into a subfolder of the viewer's public/data/, then registers the
dataset in its index.json so it shows up in the dropdown.

The viewer lays out the graph in the browser, so only up to --max-nodes findings are exported: first the clusters
that pass the significance filter, most significant first, then the largest remaining clusters.

Each virus family exports to its own viewer dataset, <dataset>-hypotheses, so the families sit side by side in
the dropdown rather than overwriting each other.

usage: python export_graph_viewer.py [--dataset NAME] [--name NAME] [--min-cluster-size N] [--max-nodes N]
                                     [--viewer-data DIR] [--fdr Q] [--min-heterogeneity-pvalue P]
                                     [--min-consistency C] [--min-finding-consistency C]
"""

import argparse
import json
import re
import sys
from pathlib import Path

import polars as pl

# dataset.py lives one folder up, in scripts/
sys.path.append(str(Path(__file__).resolve().parents[1]))
from dataset import add_dataset_argument, from_args  # noqa: E402

DEFAULT_VIEWER_DATA = Path.home() / "Documents" / "MwasGraphViz" / "viewer" / "public" / "data"

# longest attribute value kept in a node label, the longest values run to over 1000 characters
MAX_VALUE_CHARS = 60


def clean(text):
    # the viewer splits CSV lines on commas without handling quotes, and puts names into innerHTML and a
    # double-quoted data attribute, so commas, quotes and angle brackets would break parsing or rendering
    text = re.sub(r"\s+", " ", "null" if text is None else text).strip()
    text = text.replace(",", ";").replace('"', "'").replace("<", "‹").replace(">", "›")
    if len(text) > MAX_VALUE_CHARS:
        text = text[: MAX_VALUE_CHARS - 1] + "…"
    return text


def node_label(row):
    attributes = "; ".join(
        f"{clean(name.removesuffix('_attrib'))}={clean(value)}" for name, value in zip(row["col_name"], row["col_value"])
    )
    # the row index keeps names unique and maps a node back to its finding
    return f"[{row['row_idx']}] {row['bioproject']}: {attributes}"


def build_parser(description=__doc__, suffix="hypotheses"):
    parser = argparse.ArgumentParser(description=description, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_dataset_argument(parser)
    # by default the viewer dataset is named after the family and this export, e.g. narnaviridae-hypotheses
    parser.set_defaults(viewer_suffix=suffix)
    parser.add_argument("--name", default=None, help="dataset name shown in the viewer dropdown")
    parser.add_argument("--min-cluster-size", type=int, default=2, help="drop clusters smaller than this")
    parser.add_argument("--max-nodes", type=int, default=6000, help="export clusters up to this many nodes")
    parser.add_argument("--viewer-data", type=Path, default=DEFAULT_VIEWER_DATA, help="the viewer's public/data folder")
    # a cluster is significant when it passes all three, a consistent effect across BioProjects rather than one
    # strongly significant BioProject outweighing others that disagree
    parser.add_argument("--fdr", type=float, default=0.05, help="maximum BH q-value")
    parser.add_argument("--min-heterogeneity-pvalue", type=float, default=0.05, help="minimum heterogeneity p-value")
    parser.add_argument("--min-consistency", type=float, default=0.8, help="minimum direction consistency")
    # the BioProject level measure cannot see findings that disagree inside one BioProject
    parser.add_argument("--min-finding-consistency", type=float, default=0.8, help="minimum finding direction consistency")
    return parser


def export(args, cluster_ids=None):
    """Export to the viewer, restricted to the original cluster ids in cluster_ids if given."""
    dataset = from_args(args)
    data_dir = dataset.data_dir
    name = args.name or dataset.viewer_name(args.viewer_suffix)
    # row i of the clusters table is finding i, which is what row_1 and row_2 index into
    findings = pl.read_parquet(data_dir / "hypotheses_clusters.parquet").with_row_index("row_idx")
    if cluster_ids is not None:
        # filter after adding the row index so it still matches row_1 and row_2
        findings = findings.filter(pl.col("cluster_id").is_in(cluster_ids.implode()))
    related = pl.read_parquet(data_dir / "hypotheses_related_findings.parquet")
    significance = pl.read_parquet(data_dir / "cluster_significance.parquet").with_columns(
        (
            (pl.col("qvalue") < args.fdr)
            & (pl.col("heterogeneity_pvalue") > args.min_heterogeneity_pvalue)
            & (pl.col("direction_consistency") > args.min_consistency)
            & (pl.col("finding_consistency") > args.min_finding_consistency)
        ).fill_null(False).alias("significant")
    )
    # fall back to the raw response where it could not be parsed into the four columns
    hypotheses = pl.read_parquet(data_dir / "cluster_hypotheses.parquet").select(
        "cluster_id",
        pl.coalesce("cluster_hypothesis", "response").alias("hypothesis"),
        "variable_name",
        "classification",
        "causal",
    )

    # significant clusters first, most significant first, then the largest clusters, until the node budget is used
    # up, ties broken by cluster id so the export is stable
    sizes = (
        findings.group_by("cluster_id")
        .len()
        .filter(pl.col("len") >= args.min_cluster_size)
        .join(significance.select("cluster_id", "significant", "pvalue"), on="cluster_id", how="left")
        .with_columns(pl.col("significant").fill_null(False))
        .sort(
            ["significant", pl.when(pl.col("significant")).then(pl.col("pvalue")), "len", "cluster_id"],
            descending=[True, False, True, False],
            nulls_last=True,
        )
        .filter(pl.col("len").cum_sum() <= args.max_nodes)
        # renumber in that order, the viewer colours clusters by id
        .with_row_index("new_cluster_id")
    )

    nodes = (
        findings.join(sizes.select("cluster_id", "new_cluster_id"), on="cluster_id")
        .with_columns(
            pl.struct(["row_idx", "bioproject", "col_name", "col_value"])
            .map_elements(node_label, return_dtype=pl.String)
            .alias("name")
        )
        .select("row_idx", "name", pl.col("new_cluster_id").alias("cluster_id"), "pvalue", "cohens_d")
        .sort("cluster_id", "row_idx")
    )

    # keep edges between exported findings, deduplicated since the graph is undirected, related pairs are unweighted
    names = nodes.select("row_idx", "name")
    edges = (
        related.filter(pl.col("row_1") != pl.col("row_2"))
        .select(
            pl.min_horizontal("row_1", "row_2").cast(pl.UInt32).alias("source"),
            pl.max_horizontal("row_1", "row_2").cast(pl.UInt32).alias("target"),
        )
        .unique()
        .join(names.rename({"row_idx": "source", "name": "name1"}), on="source")
        .join(names.rename({"row_idx": "target", "name": "name2"}), on="target")
        .sort("source", "target")
        .select("name1", "name2", pl.lit(1.0).alias("score"))
    )

    out_dir = args.viewer_data / name
    out_dir.mkdir(parents=True, exist_ok=True)
    nodes.select("name", "cluster_id", "pvalue", "cohens_d").write_csv(out_dir / "clusters.csv", quote_style="never")
    edges.write_csv(out_dir / "edges.csv", quote_style="never")

    # free text with commas and newlines, so it goes in JSON rather than the viewer's comma split CSVs
    stat_cols = ["n_bioprojects", "stouffer_z", "pvalue", "qvalue", "heterogeneity_pvalue", "direction_consistency", "finding_consistency", "direction"]
    info = (
        sizes.select("cluster_id", "new_cluster_id", "significant")
        .join(significance.select("cluster_id", *stat_cols), on="cluster_id", how="left")
        .join(hypotheses, on="cluster_id", how="left")
    )
    cluster_info = {
        str(row.pop("new_cluster_id")): {k: v for k, v in row.items() if v is not None and v != ""}
        for row in info.rename({"cluster_id": "source_cluster_id"}).to_dicts()
    }
    (out_dir / "cluster_info.json").write_text(json.dumps(cluster_info, ensure_ascii=False), encoding="utf-8")

    index_path = args.viewer_data / "index.json"
    datasets = json.loads(index_path.read_text(encoding="utf-8"))
    if name not in datasets:
        datasets.append(name)
        index_path.write_text(json.dumps(datasets), encoding="utf-8")

    n_significant = sizes["significant"].sum()
    print(f"wrote {nodes.height} findings in {sizes.height} clusters ({n_significant} significant) and {edges.height} edges to {out_dir}")
    exported = significance.filter(pl.col("cluster_id").is_in(findings["cluster_id"].unique().implode()))
    n_missing = exported["significant"].sum() - n_significant
    if n_missing:
        print(f"{n_missing} significant clusters did not fit in --max-nodes {args.max_nodes}")


def main():
    export(build_parser().parse_args())


if __name__ == "__main__":
    main()
