import { useEffect, useRef, useState } from "react";
import Graph from "graphology";
import Sigma from "sigma";
import forceAtlas2 from "graphology-layout-forceatlas2";

import { formatNumber, formatP } from "./format.js";

// node radii in screen pixels at the default zoom, as in MwasGraphViz
const SIZE_MIN = 3;
const SIZE_MAX = 16;

// diverging scale for Cohen's d, blue when the group with the attributes has less of the virus and red when it has
// more, dim near zero. Fixed rather than taken from the data, near zero variance groups give |d| up to ~1e15
const EFFECT_STOPS = ["#3d7bff", "#6f8fd6", "#4a4e63", "#d9765f", "#ff3d30"];
const EFFECT_MAX = 2;

const LABEL_MAX = 48;

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function interpolateStops(stops, t) {
  const pos = Math.min(1, Math.max(0, t)) * (stops.length - 1);
  const i = Math.min(Math.floor(pos), stops.length - 2);
  const a = hexToRgb(stops[i]);
  const b = hexToRgb(stops[i + 1]);
  const f = pos - i;
  return `rgb(${a.map((v, k) => Math.round(v + (b[k] - v) * f)).join(",")})`;
}

function effectColor(d) {
  return interpolateStops(EFFECT_STOPS, (d / EFFECT_MAX + 1) / 2);
}

// area grows with -log10(p), so a node twice the area is twice as many orders of magnitude more significant
function pvalueSize(pvalue, maxLogP) {
  if (pvalue == null) return SIZE_MIN;
  const t = Math.min(1, -Math.log10(Math.max(pvalue, 1e-300)) / maxLogP);
  return Math.sqrt(SIZE_MIN ** 2 + (SIZE_MAX ** 2 - SIZE_MIN ** 2) * t);
}

function shortLabel(name) {
  return name.length > LABEL_MAX ? `${name.slice(0, LABEL_MAX - 1)}…` : name;
}

function buildGraph(data) {
  const graph = new Graph();
  const logPs = data.nodes
    .map((n) => (n.pvalue == null ? null : -Math.log10(Math.max(n.pvalue, 1e-300))))
    .filter((v) => v != null)
    .sort((a, b) => a - b);
  const maxLogP = logPs.length ? Math.max(1, Math.ceil(logPs[Math.floor(0.95 * (logPs.length - 1))])) : 1;

  data.nodes.forEach((node, i) => {
    // a ring start, forceAtlas2 cannot move nodes that all begin at the same point
    const angle = (2 * Math.PI * i) / data.nodes.length;
    graph.addNode(String(node.id), {
      x: Math.cos(angle),
      y: Math.sin(angle),
      size: pvalueSize(node.pvalue, maxLogP),
      color: effectColor(node.cohens_d ?? 0),
      label: shortLabel(node.label),
      finding: node,
    });
  });
  for (const [source, target] of data.edges) {
    const [a, b] = [String(source), String(target)];
    if (graph.hasNode(a) && graph.hasNode(b) && !graph.hasEdge(a, b)) {
      graph.addEdge(a, b, { color: "#d8d7d2", size: 1 });
    }
  }
  forceAtlas2.assign(graph, { iterations: 300, settings: { gravity: 2, scalingRatio: 12, barnesHutOptimize: false } });
  return graph;
}

function NodePanel({ finding, cluster, virus }) {
  if (!finding) {
    return (
      <div className="node-panel empty">
        <p>Click a finding to see the comparison it came from.</p>
        <p className="legend-note">
          Node size is −log10(p), colour is Cohen's d: <span className="swatch lower" /> lower {virus},{" "}
          <span className="swatch higher" /> higher. Edges join findings the LLM judged related.
        </p>
      </div>
    );
  }
  return (
    <div className="node-panel">
      <h3>{finding.label}</h3>
      <a
        className="chip link"
        href={`https://www.ncbi.nlm.nih.gov/bioproject/${finding.bioproject}`}
        target="_blank"
        rel="noreferrer"
      >
        {finding.bioproject}
      </a>
      <div className="stat-grid">
        <div className="stat">
          <div className="stat-label">Cohen's d</div>
          <div className="stat-value">{formatNumber(finding.cohens_d, 2)}</div>
        </div>
        <div className="stat">
          <div className="stat-label">p</div>
          <div className="stat-value">{formatP(finding.pvalue)}</div>
        </div>
        <div className="stat">
          <div className="stat-label">With attributes</div>
          <div className="stat-value">
            {formatNumber(finding.mean_positive, 2)} <small>n={finding.n_positive}</small>
          </div>
        </div>
        <div className="stat">
          <div className="stat-label">Other samples</div>
          <div className="stat-value">
            {formatNumber(finding.mean_negative, 2)} <small>n={finding.n_negative}</small>
          </div>
        </div>
      </div>
      {finding.hypothesis && <p className="hypothesis">{finding.hypothesis}</p>}
      <p className="legend-note">Cluster {cluster.cluster_id}, finding {finding.id}</p>
    </div>
  );
}

export default function ClusterGraph({ cluster, graph: data, virus, onClose }) {
  const containerRef = useRef(null);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  useEffect(() => {
    if (!data || !containerRef.current) return undefined;
    const graph = buildGraph(data);
    const renderer = new Sigma(graph, containerRef.current, {
      renderEdgeLabels: false,
      labelColor: { color: "#52514e" },
      labelSize: 11,
      defaultEdgeColor: "#d8d7d2",
      minCameraRatio: 0.05,
      maxCameraRatio: 10,
    });
    renderer.on("clickNode", ({ node }) => setSelected(graph.getNodeAttribute(node, "finding")));
    renderer.on("clickStage", () => setSelected(null));
    return () => renderer.kill();
  }, [data]);

  return (
    <div className="overlay" role="dialog" aria-label={`Graph for ${cluster.variable_name}`}>
      <div className="overlay-head">
        <div>
          <h2>{cluster.variable_name}</h2>
          <p className="subtitle">
            {cluster.cluster_size} findings · {cluster.n_bioprojects} BioProjects · Z{" "}
            {formatNumber(cluster.stouffer_z, 2)} · q {formatP(cluster.qvalue)}
          </p>
        </div>
        <button className="close" onClick={onClose} title="Close (Esc)">
          ✕
        </button>
      </div>
      <div className="overlay-body">
        <div className="graph" ref={containerRef}>
          {!data && <div className="message">No graph data for this cluster.</div>}
        </div>
        <aside className="sidebar">
          <NodePanel finding={selected} cluster={cluster} virus={virus} />
        </aside>
      </div>
    </div>
  );
}
