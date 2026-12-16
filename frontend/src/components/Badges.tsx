import React from "react";
import { AlertTriangle, CheckCircle2, HelpCircle, Info, ShieldAlert } from "lucide-react";

export const InfoTooltip: React.FC<{ text: string }> = ({ text }) => (
  <span className="relative inline-flex items-center group ml-1 align-middle">
    <HelpCircle className="h-3.5 w-3.5 text-slate-400 hover:text-slate-600 cursor-help" />
    <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity duration-150 absolute bottom-full left-1/2 -translate-x-1/2 mb-1.5 w-60 rounded-lg bg-slate-900 text-white text-[11px] font-normal normal-case tracking-normal leading-snug px-2.5 py-2 shadow-lg z-40">
      {text}
    </span>
  </span>
);

export const KpiCard: React.FC<{
  label: string;
  value: string;
  detail?: string;
  accent?: "slate" | "gold" | "teal" | "blue";
  tooltip?: string;
}> = ({ label, value, detail, accent = "slate", tooltip }) => {
  const accentBorder = {
    slate: "border-t-slate-800",
    gold: "border-t-amber-600",
    teal: "border-t-teal-600",
    blue: "border-t-blue-700",
  }[accent];

  return (
    <div
      className={`bg-white border border-slate-200 border-t-2 ${accentBorder} rounded-xl p-4 shadow-2xs`}
    >
      <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
        {label}
        {tooltip && <InfoTooltip text={tooltip} />}
      </div>
      <div className="mt-1.5 text-2xl font-semibold text-slate-900 font-mono-num">{value}</div>
      {detail && <div className="mt-1 text-xs text-slate-500 leading-snug">{detail}</div>}
    </div>
  );
};

export const ReliabilityBadge: React.FC<{ tier: string; isLow: boolean }> = ({ tier, isLow }) => {
  if (!isLow) {
    return (
      <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-50 text-emerald-800 border border-emerald-200">
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
        {tier}
      </span>
    );
  }
  const isInsufficient = tier.includes("N<15") || tier.includes("N=0");
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${
        isInsufficient
          ? "bg-rose-50 text-rose-800 border-rose-200"
          : "bg-amber-50 text-amber-900 border-amber-200"
      }`}
    >
      <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
      {tier}
    </span>
  );
};

export const CompletenessMeter: React.FC<{ label: string; pct: number | null }> = ({
  label,
  pct,
}) => {
  const val = pct ?? 0;
  const barColor =
    val >= 90 ? "bg-teal-600" : val >= 70 ? "bg-amber-500" : "bg-rose-500";
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-slate-600 font-medium">{label}</span>
        <span className="font-mono-num font-semibold text-slate-800">{val.toFixed(1)}%</span>
      </div>
      <div className="h-2 w-full bg-slate-100 rounded-full overflow-hidden">
        <div className={`h-full ${barColor} rounded-full`} style={{ width: `${Math.min(100, val)}%` }} />
      </div>
    </div>
  );
};

export const EthicalNoticeBanner: React.FC<{ text: string }> = ({ text }) => (
  <div className="flex items-start gap-3 bg-amber-50/70 border border-amber-200 rounded-xl px-4 py-3 text-xs text-amber-950">
    <ShieldAlert className="h-4 w-4 text-amber-700 shrink-0 mt-0.5" />
    <p className="leading-relaxed">{text}</p>
  </div>
);

export const EmptyStateCard: React.FC<{ title: string; message: string }> = ({
  title,
  message,
}) => (
  <div className="bg-white border border-dashed border-slate-300 rounded-xl p-8 text-center">
    <Info className="h-7 w-7 text-slate-400 mx-auto mb-2" />
    <h3 className="text-sm font-semibold text-slate-800">{title}</h3>
    <p className="mt-1 text-sm text-slate-500 max-w-xl mx-auto">{message}</p>
  </div>
);
