"""Export only the clusters classified as genetic perturbations to the MwasGraphViz viewer.

Same output and options as export_graph_viewer.py, but keeps only the clusters whose LLM classification in
cluster_hypotheses.ipynb is "genetic perturbation", and writes them to their own dataset in the viewer.

usage: python export_genetic_perturbations.py [--classification TEXT] [export_graph_viewer.py options]
"""

import polars as pl

from export_graph_viewer import DATA_DIR, build_parser, export


def main():
    parser = build_parser(description=__doc__, default_name="totiviridiae-genetic-perturbations")
    parser.add_argument("--classification", default="genetic perturbation", help="cluster classification to keep")
    args = parser.parse_args()

    hypotheses = pl.read_parquet(DATA_DIR / "cluster_hypotheses.parquet")
    cluster_ids = hypotheses.filter(
        pl.col("classification").str.strip_chars().str.to_lowercase() == args.classification.lower()
    )["cluster_id"]
    print(f"{cluster_ids.len()} clusters classified as {args.classification!r}")
    export(args, cluster_ids)


if __name__ == "__main__":
    main()
