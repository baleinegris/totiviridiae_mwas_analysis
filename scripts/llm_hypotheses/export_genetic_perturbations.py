"""Export only the clusters classified as genetic perturbations to the MwasGraphViz viewer.

Same output and options as export_graph_viewer.py, but keeps only the clusters whose LLM classification in
cluster_hypotheses.ipynb is "genetic perturbation", and writes them to their own dataset in the viewer.

usage: python export_genetic_perturbations.py [--dataset NAME] [--classification TEXT]
                                             [export_graph_viewer.py options]
"""

import sys
from pathlib import Path

import polars as pl

# dataset.py lives one folder up, in scripts/
sys.path.append(str(Path(__file__).resolve().parents[1]))
from dataset import from_args  # noqa: E402
from export_graph_viewer import build_parser, export  # noqa: E402


def main():
    parser = build_parser(description=__doc__, suffix="genetic-perturbations")
    parser.add_argument("--classification", default="genetic perturbation", help="cluster classification to keep")
    args = parser.parse_args()
    dataset = from_args(args)

    hypotheses = pl.read_parquet(dataset.path("cluster_hypotheses.parquet"))
    cluster_ids = hypotheses.filter(
        pl.col("classification").str.strip_chars().str.to_lowercase() == args.classification.lower()
    )["cluster_id"]
    print(f"{cluster_ids.len()} clusters classified as {args.classification!r}")
    export(args, cluster_ids)


if __name__ == "__main__":
    main()
