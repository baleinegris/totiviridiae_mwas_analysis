# MWAS cluster viewer

Explores the significant finding clusters from the MWAS. A switcher at the top picks the virus family, then five
tabs below it split that family's clusters by LLM classification, each cluster expanding to its full statistics
and opening a graph of the findings it was built from.

The families are listed in `src/datasets.js`, in tab order. A family whose data has not been exported yet still
gets a tab, which says how to build it rather than failing to load.

## Running it

```bash
cd viewer
npm install
npm run dev      # http://localhost:5173
npm run build    # static site in dist/
```

## Data

`public/data/<family>/` is written by `scripts/network_summary_stats/export_viewer_data.ipynb`, which reads
`outputs/<family>/significant_hypotheses.csv` (from `volcano_plot.ipynb`) and the finding parquets:

- `clusters.csv` — one row per significant cluster, copied unchanged from `outputs/<family>/`
- `graphs.json` — `{cluster_id: {nodes, edges}}`, the findings in each cluster and the related pairs joining them
- `category_summaries.json` — the blurb shown at the top of each tab, `{categories: {<classification>: {headline, summary, caveat}}}`,
  copied from `outputs/<family>/category_summaries.json`. Optional: without it the tabs simply have no blurb,
  which is the case for every family but totiviridae.

One folder per family, so they do not overwrite each other:

```
public/data/
  totiviridae/     clusters.csv  graphs.json  category_summaries.json
  narnaviridae/    (once the pipeline has run on it)
  coronaviridae/
```

To build a family, set its name in the notebook's second code cell and run every cell:

```python
DATASET = use()                # or use("narnaviridae"), use("coronaviridae")
```

## Reading the graph

Borrowed from MwasGraphViz: node area grows with −log10(p), node colour is a diverging scale on Cohen's d, blue
where the group with the attributes has less of the virus and red where it has more, clipped at |d| = 2. Edges
join findings the LLM judged related. Click a node for the comparison behind it, Esc to close the graph.
