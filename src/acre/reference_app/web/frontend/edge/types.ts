// The server validates all blocks with the discriminated Pydantic contract.
export type Content =
  | { component: 'Metrics'; items: { label: string; value: string; detail: string }[] }
  | { component: 'DataTable'; columns: string[]; rows: string[][] }
  | { component: 'BarChart'; items: { label: string; value: number }[] }
  | { component: 'LineChart'; unit: string; series: {label: string; items: {label: string; value: number}[]}[] }
  | { component: 'Tasks'; items: { label: string; done: boolean }[] }
  | { component: 'Form'; fields: { name: string; label: string; kind: 'text' | 'email' | 'number' | 'date' | 'textarea'; required: boolean }[]; submit: string }
  | { component: 'Settings'; items: { label: string; description: string; enabled: boolean }[] }
  | { component: 'Pricing'; plans: { name: string; price: string; features: string[] }[] }
  | { component: 'Summary'; text: string };
export type DataFilter = { column: string; operator: 'eq' | 'ne' | 'gte' | 'lte'; value: string | number };
export type DataPlan = { dataset_id: string; measures: { column: string; aggregate: string }[]; group_by: string | null; time_grain: string; filters: DataFilter[]; limit: number };
export type Binding = { plan: DataPlan; dataset_version: string; result_hash: string; rows_matched: number; unit: string; attribution: string };
export type Block = { id: string; title: string; source: 'demo' | 'provided' | 'input' | 'dataset'; content: Content; binding?: Binding | null };
export type Region = { id: string; layout: 'stack' | 'grid'; children: string[]; block_ids: string[] };
export type Spec = { version: 'acre.ui/1' | 'acre.ui/2'; layout: 'stack' | 'grid'; blocks: Block[]; regions?: Region[]; relations?: { source: string; target: string; kind: string }[] };
export type Diagnostics = { mode: string; model: string | null; cache_hit: boolean; fallback: string | null; total_ms: number; retrieval_ms: number; llm_calls: number; status: string; inference?: string; backend_error?: string; plan?: { operation?: string; requirements?: number; patch?: {operation: string; id: string}[]; preserved_ids?: string[]; dataset_id?: string | null; committed?: boolean; reason?: string }; decisions?: unknown[]; candidates: { clause: string; top: { component: string; score: number; semantic: number | null; matches: string[] }[] }[] };
export type Message = { id: number; role: 'user' | 'assistant'; text: string; spec?: Spec; diagnostics?: Diagnostics & { extraction?: unknown }; streaming?: boolean };
export type Example = { title: string; description: string; prompt: string; followup: string; dataset_id?: string };
export type Backend = { id: 'retrieval' | 'gemma_choice' | 'mediapipe' | 'gliner' | 'gliner_decide'; label: string; available: boolean; role: string };
export type Dataset = { id: string; title: string; rows: number; date_range: string[]; attribution: string };
