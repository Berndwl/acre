/** Shared categorical order for charts, legends and expense lines. */
export const chartColor = (index: number) => `var(--chart-${(index % 4) + 1})`;
export const chartLabelColor = (index: number) => `var(--chart-label-${(index % 4) + 1})`;
/** Four discrete bands preserve the reference colours without inventing a ramp. */
export const heatColor = (ratio: number) => chartColor(Math.min(3, Math.max(0, Math.floor(ratio * 4))));
