// the virus families the viewer can show, in tab order. Each reads public/data/<name>/, written by
// scripts/network_summary_stats/export_viewer_data.ipynb. A family whose folder is not there yet still gets a
// tab, which explains how to build it rather than failing to load
export const DATASETS = [
  { name: "totiviridae", label: "Totiviridae" },
  { name: "narnaviridae", label: "Narnaviridae" },
  { name: "coronaviridae", label: "Coronaviridae" },
];

export function findDataset(name) {
  return DATASETS.find((d) => d.name === name) ?? DATASETS[0];
}
