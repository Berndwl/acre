import React from 'react';

export type TrackStatus = 'SUPPORTED' | 'INCONCLUSIVE' | 'NOT_SUPPORTED' | 'IN_PROGRESS' | 'PLANNED';

export interface QuantitativeMetric {
  label: string;
  value: string;
  subtext?: string;
  isPositive?: boolean;
  benchmark?: string;
}

export interface ComparisonRow {
  aspect: string;
  traditional: string;
  acreApproach: string;
  highlight?: boolean;
}

export interface PipelineStep {
  number: string;
  title: string;
  description: string;
  technology: string;
  latency?: string;
}

export interface CodeReference {
  label: string;
  path: string;
  description: string;
}

export interface ResearchTrack {
  id: string; // e.g. 'h01_cns'
  hypothesis: string; // e.g. 'H1'
  trackNumber: number;
  title: string;
  shortTitle: string;
  category: string;
  status: TrackStatus;
  statusLabel: string;
  verdictDetail: string;
  summary: string;
  researchQuestion: string;
  coreInsight: string;
  baseline: string;
  falsificationCriterion: string;
  latencyMs: number;
  accuracyLabel: string;
  vramFootprint: string;
  keyMetrics: QuantitativeMetric[];
  comparisonTable: ComparisonRow[];
  pipelineSteps: PipelineStep[];
  codeReferences: CodeReference[];
  pitfalls: string[];
  component: React.ComponentType;
}

export interface ResearchCategory {
  id: string;
  title: string;
  description: string;
  trackIds: string[];
}
