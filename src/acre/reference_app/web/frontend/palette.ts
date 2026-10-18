/** Shared categorical order for charts, legends and expense lines. */
export const chartColor = (index: number) => `var(--chart-${(index % 6) + 1})`;
export const chartLabelColor = (index: number) => `var(--chart-label-${(index % 6) + 1})`;
