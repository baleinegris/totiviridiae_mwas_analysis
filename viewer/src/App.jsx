import { useEffect, useMemo, useState } from "react";
import Papa from "papaparse";

import ClusterGraph from "./ClusterGraph.jsx";
import { CLASSIFICATIONS, normaliseClassification } from "./classifications.js";
import { DATASETS, findDataset } from "./datasets.js";
import { formatNumber, formatP } from "./format.js";

const SORTS = {
  evidence: { label: "strongest evidence", compare: (a, b) => Math.abs(b.stouffer_z) - Math.abs(a.stouffer_z) },
  effect: { label: "largest effect", compare: (a, b) => Math.abs(b.log2fc) - Math.abs(a.log2fc) },
  studies: { label: "most BioProjects", compare: (a, b) => b.n_bioprojects - a.n_bioprojects },
  name: { label: "name", compare: (a, b) => a.variable_name.localeCompare(b.variable_name) },
};

// the CSV is all strings, these columns are read as numbers everywhere else
const NUMERIC = [
  "cluster_id", "stouffer_z", "log2fc", "pvalue", "qvalue", "neg_log10_q", "heterogeneity_q",
  "heterogeneity_pvalue", "direction_consistency", "finding_consistency", "frac_bioprojects_positive",
  "n_bioprojects", "cluster_size", "n_findings_tested", "n_mirror_dropped", "label_share",
];

function parseClusters(text) {
  const { data } = Papa.parse(text.trim(), { header: true, skipEmptyLines: true });
  return data.map((row) => {
    const cluster = { ...row };
    for (const key of NUMERIC) cluster[key] = row[key] === "" || row[key] == null ? null : Number(row[key]);
    cluster.causal = row.causal === "true" ? true : row.causal === "false" ? false : null;
    cluster.classification = normaliseClassification(row.classification);
    cluster.variable_name = row.variable_name || row.attribute_label || `Cluster ${row.cluster_id}`;
    cluster.bioprojectList = row.bioprojects ? row.bioprojects.split(";") : [];
    cluster.attributeList = row.attributes ? row.attributes.split(";") : [];
    return cluster;
  });
}

function Stat({ label, value, title }) {
  return (
    <div className="stat" title={title}>
      <div className="stat-label">{label}</div>
      <div className="stat-value">{value}</div>
    </div>
  );
}

function ClusterDetails({ cluster }) {
  const causal = cluster.causal == null ? "unknown" : cluster.causal ? "causal" : "not causal";
  return (
    <div className="details">
      <p className="hypothesis">{cluster.cluster_hypothesis || "No hypothesis: the LLM response did not parse."}</p>

      <div className="stat-grid">
        <Stat label="Signed Stouffer Z" value={formatNumber(cluster.stouffer_z, 2)} title="combined across BioProjects" />
        <Stat label="log2 fold change" value={formatNumber(cluster.log2fc, 2)} title="weighted mean across findings" />
        <Stat label="p" value={formatP(cluster.pvalue)} />
        <Stat label="q (BH)" value={formatP(cluster.qvalue)} />
        <Stat label="BioProjects" value={cluster.n_bioprojects} />
        <Stat label="Findings" value={cluster.cluster_size} />
        <Stat label="Heterogeneity p" value={formatP(cluster.heterogeneity_pvalue)} title="Cochran's Q across BioProjects, above 0.05 passes" />
        <Stat label="Heterogeneity Q" value={formatNumber(cluster.heterogeneity_q, 1)} />
        <Stat label="Direction consistency" value={formatNumber(cluster.direction_consistency, 2)} title="agreement between BioProject means" />
        <Stat label="Finding consistency" value={formatNumber(cluster.finding_consistency, 2)} title="agreement between the individual findings" />
        <Stat label="BioProjects positive" value={formatNumber(cluster.frac_bioprojects_positive, 2)} />
        <Stat label="Findings tested" value={`${cluster.n_findings_tested}${cluster.n_mirror_dropped ? ` (${cluster.n_mirror_dropped} mirrored)` : ""}`} />
      </div>

      <dl className="meta">
        <dt>Classification</dt>
        <dd>
          {cluster.classification} · {causal}
        </dd>
        <dt>Attribute label</dt>
        <dd>
          {cluster.attribute_label || "none"}
          {cluster.label_share != null && ` (${Math.round(cluster.label_share * 100)}% of findings)`}
        </dd>
        <dt>Attributes</dt>
        <dd className="chips">
          {cluster.attributeList.length
            ? cluster.attributeList.map((a) => <span className="chip" key={a}>{a}</span>)
            : "none"}
        </dd>
        <dt>BioProjects</dt>
        <dd className="chips">
          {cluster.bioprojectList.map((accession) => (
            <a
              className="chip link"
              key={accession}
              href={`https://www.ncbi.nlm.nih.gov/bioproject/${accession}`}
              target="_blank"
              rel="noreferrer"
            >
              {accession}
            </a>
          ))}
        </dd>
      </dl>
    </div>
  );
}

function ClusterRow({ cluster, virus, expanded, onToggle, onOpenGraph }) {
  return (
    <li className={`cluster ${expanded ? "expanded" : ""}`}>
      <div className="cluster-head">
        <button className="cluster-button" onClick={onToggle} aria-expanded={expanded}>
          <span className={`arrow ${expanded ? "down" : ""}`} aria-hidden="true">
            ▸
          </span>
          <span className={`direction ${cluster.direction}`} title={`${cluster.direction} ${virus}`} />
          <span className="cluster-name">{cluster.variable_name}</span>
          <span className="badges">
            <span className="badge">Z {formatNumber(cluster.stouffer_z, 2)}</span>
            <span className="badge">q {formatP(cluster.qvalue)}</span>
            <span className="badge">{cluster.n_bioprojects} BioProjects</span>
            <span className="badge">{cluster.cluster_size} findings</span>
          </span>
        </button>
        <button className="graph-link" onClick={onOpenGraph} title="Open the finding graph for this cluster">
          Graph →
        </button>
      </div>
      {expanded && <ClusterDetails cluster={cluster} />}
    </li>
  );
}

function CategorySummary({ summary }) {
  if (!summary) return null;
  return (
    <section className="category-summary">
      {summary.headline && <h2>{summary.headline}</h2>}
      {summary.summary && <p>{summary.summary}</p>}
      {summary.caveat && (
        <p className="caveat">
          <span className="caveat-tag">Caveat</span>
          {summary.caveat}
        </p>
      )}
    </section>
  );
}

export default function App() {
  const [datasetName, setDatasetName] = useState(DATASETS[0].name);

  const [clusters, setClusters] = useState(null);
  const [graphs, setGraphs] = useState(null);
  const [summaries, setSummaries] = useState({});
  const [notExported, setNotExported] = useState(false);
  const [error, setError] = useState(null);

  const [tab, setTab] = useState(CLASSIFICATIONS[0]);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("evidence");
  const [expanded, setExpanded] = useState(null);
  const [graphCluster, setGraphCluster] = useState(null);

  useEffect(() => {
    const folder = `${import.meta.env.BASE_URL}data/${datasetName}/`;
    // switching family while a fetch is in flight would otherwise show the wrong one when it lands
    let stale = false;

    setClusters(null);
    setGraphs(null);
    setSummaries({});
    setNotExported(false);
    setError(null);
    setExpanded(null);
    setGraphCluster(null);

    Promise.all([fetch(`${folder}clusters.csv`), fetch(`${folder}graphs.json`)])
      .then(async ([csvResponse, graphsResponse]) => {
        if (stale) return;
        // a family the pipeline has not reached yet has no folder; the dev server answers a missing file with
        // the SPA fallback page rather than a 404, so the content type is checked too
        const html = (csvResponse.headers.get("content-type") ?? "").includes("text/html");
        if (!csvResponse.ok || html) {
          setNotExported(true);
          setClusters([]);
          setGraphs({});
          return;
        }
        if (!graphsResponse.ok) throw new Error(`graphs.json: ${graphsResponse.status}`);
        const [csv, json] = await Promise.all([csvResponse.text(), graphsResponse.json()]);
        if (stale) return;
        setClusters(parseClusters(csv));
        setGraphs(json);
      })
      .catch((e) => {
        if (!stale) setError(String(e));
      });

    // the blurbs are optional, a family without them shows its tabs with no summary
    fetch(`${folder}category_summaries.json`)
      .then((r) => (r.ok && !(r.headers.get("content-type") ?? "").includes("text/html") ? r.json() : null))
      .then((json) => {
        if (!stale) setSummaries(json?.categories ?? {});
      })
      .catch(() => {
        if (!stale) setSummaries({});
      });

    return () => {
      stale = true;
    };
  }, [datasetName]);

  const byClassification = useMemo(() => {
    const groups = Object.fromEntries(CLASSIFICATIONS.map((c) => [c, []]));
    for (const cluster of clusters ?? []) groups[cluster.classification].push(cluster);
    return groups;
  }, [clusters]);

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const rows = (byClassification[tab] ?? []).filter((cluster) => {
      if (!needle) return true;
      return (
        cluster.variable_name.toLowerCase().includes(needle) ||
        (cluster.cluster_hypothesis ?? "").toLowerCase().includes(needle) ||
        cluster.bioprojectList.some((b) => b.toLowerCase().includes(needle)) ||
        cluster.attributeList.some((a) => a.toLowerCase().includes(needle))
      );
    });
    return [...rows].sort(SORTS[sort].compare);
  }, [byClassification, tab, query, sort]);

  const dataset = findDataset(datasetName);
  const virus = dataset.label.toLowerCase();
  const higher = visible.filter((c) => c.direction === "higher").length;

  let body;
  if (error) {
    body = (
      <div className="message error">
        Could not load {virus}: {error}
      </div>
    );
  } else if (!clusters) {
    body = <div className="message">Loading {virus} clusters…</div>;
  } else if (notExported) {
    body = (
      <div className="message">
        <p>Nothing exported for {virus} yet.</p>
        <p className="hint">
          Run the pipeline on it, then set <code>use("{dataset.name}")</code> in{" "}
          <code>scripts/network_summary_stats/export_viewer_data.ipynb</code> and run every cell. It writes{" "}
          <code>public/data/{dataset.name}/</code>.
        </p>
      </div>
    );
  } else {
    body = (
      <>
        <nav className="tabs">
          {CLASSIFICATIONS.map((classification) => (
            <button
              key={classification}
              className={`tab ${tab === classification ? "active" : ""}`}
              onClick={() => {
                setTab(classification);
                setExpanded(null);
              }}
            >
              {classification}
              <span className="count">{byClassification[classification].length}</span>
            </button>
          ))}
        </nav>

        <CategorySummary summary={summaries[tab]} />

        <div className="controls">
          <input
            className="search"
            type="search"
            placeholder="Filter by name, hypothesis, BioProject or attribute"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <label className="sort">
            Sort by
            <select value={sort} onChange={(e) => setSort(e.target.value)}>
              {Object.entries(SORTS).map(([key, { label }]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
          <span className="summary">
            {visible.length} shown · {higher} higher · {visible.length - higher} lower
          </span>
        </div>

        <ul className="clusters">
          {visible.map((cluster) => (
            <ClusterRow
              key={cluster.cluster_id}
              cluster={cluster}
              virus={virus}
              expanded={expanded === cluster.cluster_id}
              onToggle={() => setExpanded(expanded === cluster.cluster_id ? null : cluster.cluster_id)}
              onOpenGraph={() => setGraphCluster(cluster)}
            />
          ))}
          {!visible.length && <li className="empty">No clusters match that filter.</li>}
        </ul>
      </>
    );
  }

  return (
    <div className="app">
      <header>
        <h1>{dataset.label} finding clusters</h1>
        <p className="subtitle">
          {clusters && !notExported
            ? `${clusters.length} clusters passing the significance filter, grouped by what the LLM decided the cluster varies.`
            : "One MWAS of SRA metadata against virus abundance per family."}
        </p>
      </header>

      <nav className="dataset-tabs" aria-label="Virus family">
        {DATASETS.map((d) => (
          <button
            key={d.name}
            className={`dataset-tab ${d.name === datasetName ? "active" : ""}`}
            onClick={() => setDatasetName(d.name)}
            aria-current={d.name === datasetName}
          >
            {d.label}
          </button>
        ))}
      </nav>

      {body}

      {graphCluster && (
        <ClusterGraph
          cluster={graphCluster}
          virus={virus}
          graph={graphs?.[String(graphCluster.cluster_id)]}
          onClose={() => setGraphCluster(null)}
        />
      )}
    </div>
  );
}
