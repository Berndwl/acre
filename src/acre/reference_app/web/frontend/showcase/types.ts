export type Evidence = {quote: string; start: number; end: number};
export type SourceProof = Evidence & {field: string};
export type Candidate = {id: string; value: string; normalized?: {amount: string; currency: string; basis: string}; evidence: Evidence[]};
export type Field = {id: string; label: string; value: string | null; status: string; selected_id?: string; candidates: Candidate[]};
export type Product = {id: string; name: string; category: string; price_cents: number; version: number; stock: number; color: string};
export type Event = {type: string; timestamp: string; sequence: number; data: Record<string, any>};
export type Run = {id: string; status: string; verified: boolean; repaired: boolean; mode: string; before: Product; after: Product; events: Event[]; usage: Record<string, number>};
export type Stage = {type: string; title: string; at: string; detail: string};
export type Review = {
  id: string; fields: Field[]; source: {text: string; sha256?: string};
  patterns: {component: string; field_id?: string; question?: string; candidate_ids?: string[]}[];
  graph?: {nodes: any[]}; acre?: {status: string; run_id?: string};
  acre_decision?: {selected?: string; reason?: string};
  diagnostics?: {backend: string; extractor_version: string; llm_calls: number};
};
export type Workspace = {id: string; revision: number; status: string; source: string; view: string; busy: boolean; catalog: Product[]; write_count: number; run: Run | null; review: Review | null; messages: {role: string; text: string}[]; stages: Stage[]};
export type Recording = {id: string; stages: Stage[]; run: Run | null; read_only: boolean};
export type Layer = 'extract' | 'genui' | 'acre' | 'replay';
