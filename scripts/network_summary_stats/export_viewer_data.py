"""Export the significant clusters and their finding graphs for the React viewer in viewer/.

Reads outputs/significant_hypotheses.csv from volcano_plot.ipynb, the findings from leiden_clustering.ipynb and the
related pairs from link_findings.ipynb, and writes viewer/public/data/clusters.csv (the CSV, copied unchanged) and
viewer/public/data/graphs.json {cluster_id: {nodes: [...], edges: [[i, j], ...]}} with one small graph per cluster.

usage: python export_viewer_data.py [--viewer-data DIR]
"""

import argparse
import json
import re
import shutil
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"
CSV_PATH = ROOT / "outputs" / "significant_hypotheses.csv"
SUMMARIES_PATH = ROOT / "outputs" / "category_summaries.json"
DEFAULT_VIEWER_DATA = ROOT / "viewer" / "public" / "data"

# longest attribute value kept in a node label, the longest run to over 1000 characters
MAX_VALUE_CHARS = 60


def clean(text):
    text = re.sub(r"\s+", " ", "null" if text is None else str(text)).strip()
    return text[: MAX_VALUE_CHARS - 1] + "…" if len(text) > MAX_VALUE_CHARS else text


def node_label(row):
    return "; ".join(
        f"{clean(name.removesuffix('_attrib'))}={clean(value)}"
        for name, value in zip(row["col_name"], row["col_value"])
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--viewer-data", type=Path, default=DEFAULT_VIEWER_DATA, help="the viewer's public/data folder")
    args = parser.parse_args()

    cluster_ids = pl.read_csv(CSV_PATH)["cluster_id"]
    findings = (
        pl.read_parquet(DATA_DIR / "hypotheses_clusters.parquet")
        .with_row_index("finding_idx")
        .filter(pl.col("cluster_id").is_in(cluster_ids.implode()))
    )

    # keep only the pairs joining two findings of the same cluster, deduplicated since the graph is undirected
    index = findings.select("finding_idx", "cluster_id")
    edges = (
        pl.read_parquet(DATA_DIR / "hypotheses_related_findings.parquet")
        .select(
            pl.min_horizontal("row_1", "row_2").cast(pl.UInt32).alias("source"),
            pl.max_horizontal("row_1", "row_2").cast(pl.UInt32).alias("target"),
        )
        .filter(pl.col("source") != pl.col("target"))
        .unique()
        .join(index.rename({"finding_idx": "source", "cluster_id": "cluster_source"}), on="source")
        .join(index.rename({"finding_idx": "target", "cluster_id": "cluster_target"}), on="target")
        .filter(pl.col("cluster_source") == pl.col("cluster_target"))
        .select("cluster_source", "source", "target")
    )

    graphs = {}
    for cluster_id, group in findings.sort("finding_idx").group_by("cluster_id"):
        cluster_id = cluster_id[0]
        graphs[str(cluster_id)] = {
            "nodes": [
                {
                    "id": row["finding_idx"],
                    "label": node_label(row),
                    "bioproject": row["bioproject"],
                    "pvalue": row["pvalue"],
                    "cohens_d": row["cohens_d"],
                    "n_positive": row["count_positive"],
                    "n_negative": row["count_negative"],
                    "mean_positive": row["mean_positive"],
                    "mean_negative": row["mean_negative"],
                    "hypothesis": row["response"],
                }
                for row in group.iter_rows(named=True)
            ],
            "edges": [],
        }
    for row in edges.iter_rows(named=True):
        graphs[str(row["cluster_source"])]["edges"].append([row["source"], row["target"]])

    args.viewer_data.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(CSV_PATH, args.viewer_data / "clusters.csv")

    # the per category blurbs the viewer shows at the top of each tab, optional so the export still works
    # before they have been written or regenerated
    if SUMMARIES_PATH.exists():
        shutil.copyfile(SUMMARIES_PATH, args.viewer_data / "category_summaries.json")
    else:
        print(f"no {SUMMARIES_PATH.name}, the viewer will show tabs without a summary")

    graphs_path = args.viewer_data / "graphs.json"
    graphs_path.write_text(json.dumps(graphs, ensure_ascii=False), encoding="utf-8")

    size_mb = graphs_path.stat().st_size / 1e6
    print(f"wrote {len(graphs)} cluster graphs, {findings.height} findings and {edges.height} edges "
          f"to {args.viewer_data} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
