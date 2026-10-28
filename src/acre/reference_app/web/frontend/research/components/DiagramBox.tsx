import React from 'react';
import { ArrowRight, CheckCircle2, AlertTriangle, Layers, Cpu, ShieldCheck } from 'lucide-react';
import type { PipelineStep } from '../types';

interface DiagramBoxProps {
  title: string;
  subtitle?: string;
  steps: PipelineStep[];
  typeBadge?: string;
}

export const DiagramBox: React.FC<DiagramBoxProps> = ({
  title,
  subtitle,
  steps,
  typeBadge = 'Neuro-Symbolische Pipeline'
}) => {
  return (
    <div className="bg-[#121614] border border-[#212c24] rounded-xl p-5 my-6 shadow-md shadow-black/20">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-5 pb-3 border-b border-[#1f2821]">
        <div>
          <span className="text-[10px] font-mono tracking-wider text-emerald-400 uppercase bg-emerald-950/40 border border-emerald-800/30 px-2 py-0.5 rounded">
            {typeBadge}
          </span>
          <h4 className="text-sm font-semibold text-zinc-100 mt-1">{title}</h4>
          {subtitle && <p className="text-xs text-zinc-400 mt-0.5">{subtitle}</p>}
        </div>
        <div className="flex items-center gap-2 text-[11px] font-mono text-zinc-400">
          <span className="inline-block w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          <span>Geverifieerde Uitvoering</span>
        </div>
      </div>

      {/* Responsive Step-by-Step Flow */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
        {steps.map((step, idx) => (
          <div 
            key={step.number}
            className="relative bg-[#171c19] border border-[#263329] rounded-lg p-3.5 flex flex-col justify-between hover:border-emerald-600/40 transition-colors"
          >
            <div>
              <div className="flex items-center justify-between gap-2 mb-2">
                <span className="w-5 h-5 rounded-full bg-[#203628] text-emerald-300 font-mono text-[10px] flex items-center justify-center font-bold">
                  {step.number}
                </span>
                {step.latency && (
                  <span className="text-[9px] font-mono px-1.5 py-0.5 rounded bg-zinc-800 text-zinc-300 border border-zinc-700/50">
                    {step.latency}
                  </span>
                )}
              </div>
              <h5 className="text-xs font-semibold text-zinc-200 mb-1">{step.title}</h5>
              <p className="text-[11px] text-zinc-400 leading-relaxed mb-3">{step.description}</p>
            </div>

            <div className="pt-2 border-t border-[#222c24] flex items-center justify-between text-[10px] font-mono text-emerald-400">
              <span className="truncate max-w-[150px]">{step.technology}</span>
              {idx < steps.length - 1 && (
                <ArrowRight size={12} className="text-zinc-500 hidden lg:block -mr-1" />
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
