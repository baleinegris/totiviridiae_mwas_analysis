// the five categories the LLM was asked for in cluster_hypotheses.ipynb, in the order the tabs show them
export const CLASSIFICATIONS = [
  "sample variable",
  "sample condition",
  "genetic perturbation",
  "chemical treatment",
  "other",
];

// a handful of clusters came back with a stray label or none at all, they belong with "other"
export function normaliseClassification(value) {
  const cleaned = (value ?? "").trim().toLowerCase();
  return CLASSIFICATIONS.includes(cleaned) ? cleaned : "other";
}
