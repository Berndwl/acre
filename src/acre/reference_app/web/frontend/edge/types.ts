// The server validates all blocks with the discriminated Pydantic contract.
export type Content =
  | { component: 'Metrics'; items: { label: string; value: string; detail: string }[] }
  | { component: 'DataTable'; columns: string[]; rows: string[][] }
  | { component: 'BarChart'; items: { label: string; value: number }[] }
  | { component: 'Tasks'; items: { label: string; done: boolean }[] }
  | { component: 'Form'; fields: { name: string; label: string; kind: 'text' | 'email' | 'number' | 'date' | 'textarea'; required: boolean }[]; submit: string }
  | { component: 'Settings'; items: { label: string; description: string; enabled: boolean }[] }
  | { component: 'Pricing'; plans: { name: string; price: string; features: string[] }[] }
  | { component: 'Summary'; text: string };
export type Block = { id: string; title: string; source: 'demo' | 'provided' | 'input'; content: Content };
export type Spec = { version: 'acre.ui/1'; layout: 'stack' | 'grid'; blocks: Block[] };
export type Diagnostics = { mode: string; model: string | null; cache_hit: boolean; fallback: string | null; total_ms: number; retrieval_ms: number; llm_calls: number; status: string; candidates: { clause: string; top: { component: string; score: number; semantic: number | null; matches: string[] }[] }[] };
export type Message = { id: number; role: 'user' | 'assistant'; text: string; spec?: Spec; diagnostics?: Diagnostics; streaming?: boolean };
export type Example = { title: string; description: string; prompt: string; followup: string };
