import React, { createContext, useContext, useEffect, useRef, useState } from 'react';

export type Props = Record<string, any>;
export type SceneNode = { id: string; component_id: string; label?: string; properties: Props };
type Bridge = { p: Props; node: SceneNode; preview: boolean; patch: (p: Props) => void; action: (name: string, payload?: Props) => void };
const Context = createContext<Bridge>(null!);
export const useBlock = () => useContext(Context);

// Bencho's visual state reads and writes the same properties as ACRE's scene.
// Refs keep successive gestures correct before React commits the next frame.
export function useField<T = any>(key: string, decode: (v: any) => T = v => v, encode: (v: T) => any = v => v) {
  const { p, patch } = useBlock();
  const value = decode(p[key]);
  const ref = useRef(value);
  ref.current = value;
  const set = (next: T | ((old: T) => T)) => {
    const resolved = typeof next === 'function' ? (next as (old: T) => T)(ref.current) : next;
    ref.current = resolved;
    patch({ [key]: encode(resolved) });
  };
  return [value, set] as const;
}

export function BlockProvider({ node, preview = false, children }: { node: SceneNode; preview?: boolean; children: React.ReactNode }) {
  const [p, setP] = useState(node.properties || {});
  const pending = useRef<Props>({});
  const optimistic = useRef<Props>({});
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const latest = useRef(node);
  latest.current = node;
  useEffect(() => {
    const external = node.properties || {};
    for (const key of Object.keys(optimistic.current)) {
      if (JSON.stringify(external[key]) === JSON.stringify(optimistic.current[key])) delete optimistic.current[key];
    }
    setP({ ...external, ...optimistic.current });
  }, [node.properties]);
  const send = () => {
    const changes = pending.current;
    pending.current = {};
    timer.current = null;
    if (!preview && Object.keys(changes).length) {
      (window as any).dispatchComponentAction(latest.current.id, 'update_all_props', { properties: changes });
    }
  };
  useEffect(() => () => { if (timer.current) clearTimeout(timer.current); }, []);
  const patch = (changes: Props) => {
    if (changes.notifications) changes = { ...changes, unread_count: changes.notifications.filter((n: Props) => n.unread).length };
    setP(old => ({ ...old, ...changes }));
    if (preview) return;
    optimistic.current = { ...optimistic.current, ...changes };
    pending.current = { ...pending.current, ...changes };
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(send, 160);
  };
  const action = (name: string, payload: Props = {}) => {
    if (preview) {
      if (name === 'sort') patch({ rows: [...(p.rows || [])].sort((a, b) => String(a[payload.column]).localeCompare(String(b[payload.column]), undefined, {numeric: true}) * (payload.direction === 'desc' ? -1 : 1)) });
      if (name === 'edit_quantity') {
        const items = (p.items || []).map((i: Props) => i.id === payload.itemId ? {...i, quantity: Math.max(0, i.quantity + payload.delta)} : i).filter((i: Props) => i.quantity > 0);
        const subtotal = items.reduce((sum: number, i: Props) => sum + numeric(i.price) * i.quantity, 0);
        patch({items, subtotal: `€ ${subtotal.toFixed(2)}`, tax: `€ ${(subtotal * .21).toFixed(2)}`, total: `€ ${(subtotal * 1.21).toFixed(2)}`});
      }
      return;
    }
    if (!preview) { if (timer.current) { clearTimeout(timer.current); send(); } (window as any).dispatchComponentAction(node.id, name, payload); }
  };
  return <Context.Provider value={{ p, node, preview, patch, action }}>{children}</Context.Provider>;
}

export const numeric = (v: any) => typeof v === 'number' ? v : Number(String(v ?? '').replace(/[^\d.-]/g, '')) || 0;
export const text = (v: any): string => v == null ? '—' : typeof v === 'object' ? JSON.stringify(v) : String(v);
export const label = (v: any) => typeof v === 'string' ? v : v?.label ?? v?.title ?? v?.name ?? v?.text ?? v?.id ?? '';
export const hash = (s: string) => [...s].reduce((h, c) => (h * 31 + c.charCodeAt(0)) | 0, 0);
