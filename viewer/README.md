# Totiviridae cluster viewer

Explores the significant finding clusters from the MWAS: five tabs, one per LLM classification, each cluster
expanding to its full statistics and opening a graph of the findings it was built from.

## Running it

```bash
cd viewer
npm install
npm run dev      # http://localhost:5173
npm run build    # static site in dist/
```

## Data

`public/data/` is written by `scripts/network_summary_stats/export_viewer_data.py`, which reads
`outputs/significant_hypotheses.csv` (from `volcano_plot.ipynb`) and the finding parquets:

- `clusters.csv` — one row per significant cluster, copied unchanged from `outputs/`
- `graphs.json` — `{cluster_id: {nodes, edges}}`, the findings in each cluster and the related pairs joining them
- `category_summaries.json` — the blurb shown at the top of each tab, `{categories: {<classification>: {headline, summary, caveat}}}`,
  copied from `outputs/category_summaries.json`. Optional: without it the tabs simply have no blurb.

Regenerate both after re-running the pipeline:

```bash
python scripts/network_summary_stats/export_viewer_data.py
```

## Reading the graph

Borrowed from MwasGraphViz: node area grows with −log10(p), node colour is a diverging scale on Cohen's d, blue
where the group with the attributes has less totiviridae and red where it has more, clipped at |d| = 2. Edges join
findings the LLM judged related. Click a node for the comparison behind it, Esc to close the graph.
