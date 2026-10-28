import React from 'react';
import type { QuantitativeMetric, ComparisonRow, CodeReference } from '../types';
import { ExternalLink, Check, X, ShieldAlert, Cpu, Clock, Award, FileCode } from 'lucide-react';

export const MetricGrid: React.FC<{ metrics?: QuantitativeMetric[] }> = ({ metrics = [] }) => {
  const safeMetrics = metrics || [];
  return (
    <div className="grid grid-cols-2 md:grid-cols-4 gap-3 my-5">
      {safeMetrics.map((m, idx) => (
        <div 
          key={idx}
          className="bg-[#141916] border border-[#232f26] rounded-lg p-3.5 flex flex-col justify-between hover:border-emerald-700/50 transition-colors"
        >
          <span className="text-[11px] text-zinc-400 font-medium">{m.label}</span>
          <div className="my-2">
            <span className={`text-xl font-bold tracking-tight font-mono ${
              m.isPositive === false ? 'text-rose-400' : 'text-emerald-300'
            }`}>
              {m.value}
            </span>
            {m.benchmark && (
              <span className="block text-[10px] text-zinc-500 font-mono mt-0.5">
                vs {m.benchmark}
              </span>
            )}
          </div>
          {m.subtext && (
            <p className="text-[10px] text-zinc-400 border-t border-[#202922] pt-1.5 mt-1 line-clamp-1">
              {m.subtext}
            </p>
          )}
        </div>
      ))}
    </div>
  );
};

export const ComparisonTable: React.FC<{ 
  rows?: ComparisonRow[];
  aspects?: ComparisonRow[];
  traditionalHeader?: string;
  acreHeader?: string;
}> = ({ 
  rows, 
  aspects,
  traditionalHeader = 'Traditionele Generatieve LLM / Agent Loop', 
  acreHeader = 'ACRE Neuro-Symbolische Runtime' 
}) => {
  const tableRows = rows || aspects || [];
  return (
    <div className="my-6 border border-[#222d25] rounded-xl overflow-hidden bg-[#111513]">
      <div className="p-3.5 bg-[#161c18] border-b border-[#222d25] flex items-center justify-between">
        <h4 className="text-xs font-semibold text-zinc-200">Architectuurvergelijking</h4>
        <span className="text-[10px] font-mono text-zinc-400">Verifieerbare Controle vs Vrije Generatie</span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-[#202922] bg-[#131815] text-zinc-400 font-mono text-[11px]">
              <th className="py-2.5 px-4 font-medium w-1/4">Dimensie</th>
              <th className="py-2.5 px-4 font-medium text-rose-300/80 w-3/8">{traditionalHeader}</th>
              <th className="py-2.5 px-4 font-medium text-emerald-300/90 w-3/8">{acreHeader}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#1b231d]">
            {tableRows.map((row, idx) => (
              <tr 
                key={idx}
                className={`transition-colors ${
                  row.highlight ? 'bg-emerald-950/20' : 'hover:bg-[#151b17]'
                }`}
              >
                <td className="py-2.5 px-4 font-medium text-zinc-300">{row.aspect}</td>
                <td className="py-2.5 px-4 text-zinc-400 leading-relaxed">
                  <div className="flex items-start gap-1.5">
                    <span className="text-rose-400 mt-0.5">•</span>
                    <span>{row.traditional}</span>
                  </div>
                </td>
                <td className="py-2.5 px-4 text-zinc-200 leading-relaxed font-medium">
                  <div className="flex items-start gap-1.5">
                    <span className="text-emerald-400 mt-0.5 font-bold">✓</span>
                    <span>{row.acreApproach}</span>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const CodeRefList: React.FC<{ references?: CodeReference[] }> = ({ references = [] }) => {
  const safeRefs = references || [];
  return (
    <div className="my-6 bg-[#131715] border border-[#232c25] rounded-xl p-4">
      <div className="flex items-center gap-2 mb-3 pb-2 border-b border-[#202821]">
        <FileCode size={15} className="text-emerald-400" />
        <h4 className="text-xs font-semibold text-zinc-200">Geverifieerde Codebase Bestanden & Tests</h4>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
        {safeRefs.map((ref, idx) => (
          <div 
            key={idx} 
            className="p-2.5 bg-[#171d19] border border-[#263228] rounded-md text-xs hover:border-emerald-600/50 transition-colors"
          >
            <div className="flex items-center justify-between gap-2 mb-1">
              <span className="font-semibold text-zinc-300">{ref.label}</span>
              <span className="text-[10px] font-mono text-emerald-400 px-1 py-0.2 rounded bg-emerald-950/50 border border-emerald-900/40">
                repo
              </span>
            </div>
            <p className="text-[11px] text-zinc-400 mb-2 leading-relaxed">
              {ref.description}
            </p>
            <code className="text-[10px] font-mono text-zinc-400 bg-[#111613] px-1.5 py-0.5 rounded border border-[#1f2821] block truncate">
              {ref.path}
            </code>
          </div>
        ))}
      </div>
    </div>
  );
};
