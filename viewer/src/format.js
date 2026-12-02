export function formatNumber(value, digits = 2) {
  return value == null || Number.isNaN(value) ? "–" : value.toFixed(digits);
}

// p and q values span many orders of magnitude, keep the small ones readable
export function formatP(value) {
  if (value == null || Number.isNaN(value)) return "–";
  if (value === 0) return "0";
  return value < 1e-3 ? value.toExponential(1) : value.toFixed(3);
}
