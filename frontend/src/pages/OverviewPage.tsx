import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Award, BarChart3, Scale, SlidersHorizontal } from "lucide-react";
import { api } from "../api/client";
import { EthicalNoticeBanner, KpiCard } from "../components/Badges";

export const OverviewPage: React.FC = () => {
  const { data: health } = useQuery({ queryKey: ["health"], queryFn: api.health });
  const { data: sep } = useQuery({ queryKey: ["separation"], queryFn: api.separation });
  const { data: card } = useQuery({ queryKey: ["model-card"], queryFn: api.modelCard });

  const highTop = sep?.top3_high_separation_sports?.[0];
  const lowTop = sep?.top3_low_separation_sports?.[0];

  return (
    <div className="space-y-6">
      <header className="border-b border-slate-200 pb-5">
        <div className="text-xs font-semibold uppercase tracking-widest text-amber-700">
          National Olympic Committee · Performance & Governance Brief
        </div>
        <h2 className="mt-1 font-editorial text-3xl font-semibold text-slate-900">
          Athlete Profile Benchmarking &amp; Olympic Parity Audit (1996–2016)
        </h2>
        <p className="mt-2 text-sm text-slate-600 max-w-3xl leading-relaxed">
          Evidence-based decision support built on a normalized Microsoft SQL Server star schema
          and calibrated machine learning models covering Atlanta 1996 through Rio 2016.
        </p>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="Analytical Entries (1996–2016)"
          value={health ? health.fact_result_rows.toLocaleString() : "102,643"}
          detail={health ? `From ${health.staged_rows.toLocaleString()} staged historical rows` : ""}
          accent="slate"
        />
        <KpiCard
          label="Deduplicated NOC Medals"
          value={health ? health.deduplicated_noc_medals.toLocaleString() : "6,830"}
          detail="Team-event rosters collapsed to 1 NOC podium finish"
          accent="gold"
        />
        <KpiCard
          label="Athlete-Sport Profiles"
          value={health ? health.deduplicated_profiles.toLocaleString() : "76,514"}
          detail="Deduplicated per (Athlete, Sport, Games) · Zero PII"
          accent="teal"
        />
        <KpiCard
          label="Calibrated Holdout AUC"
          value={card ? card.metrics.winning_holdout_metrics.roc_auc.toFixed(3) : "0.669"}
          detail={
            card
              ? `${card.metrics.winning_model} (${card.metrics.validation_protocol.calibration_selected}) · ECE ${card.metrics.winning_holdout_metrics.ece.toFixed(4)}`
              : "2014–2016 temporal holdout"
          }
          accent="blue"
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-700">
              <SlidersHorizontal className="h-4 w-4" />
              Anthropometry · Physical Benchmark Engine
            </div>
            <h3 className="mt-2 font-editorial text-xl font-semibold text-slate-900">
              Where Physical Morphology Matters—and Where It Does Not
            </h3>
            <p className="mt-2 text-sm text-slate-600 leading-relaxed">
              Across {sep?.total_qualified_sports ?? 42} qualified sports (N &ge; 30 medallists),
              morphological separation varies dramatically.{" "}
              <span className="font-semibold text-slate-900">
                {highTop ? highTop.sport : "Rhythmic Gymnastics"}
              </span>{" "}
              exhibits strong anthropometric separation (CASI{" "}
              <span className="font-mono-num font-semibold">
                {highTop ? highTop.mean_casi_score.toFixed(3) : "0.420"}
              </span>
              ), whereas weight-classed or technical sports like{" "}
              <span className="font-semibold text-slate-900">
                {lowTop ? lowTop.sport : "Baseball"}
              </span>{" "}
              and <span className="font-semibold text-slate-900">Judo / Weightlifting</span> show
              near-zero aggregate separation.
            </p>
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              to="/benchmark"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-medium hover:bg-slate-800 transition-colors"
            >
              Launch Profile Explorer <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              to="/separation"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-100 text-slate-800 text-xs font-medium hover:bg-slate-200 transition-colors"
            >
              <BarChart3 className="h-3.5 w-3.5" /> Effect-Size Rankings
            </Link>
          </div>
        </div>

        <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs flex flex-col justify-between">
          <div>
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-teal-700">
              <Scale className="h-4 w-4" />
              Governance · Parity &amp; Concentration Audit
            </div>
            <h3 className="mt-2 font-editorial text-xl font-semibold text-slate-900">
              Near-Monotonic Gender Gains vs. Divergent Podium Concentration
            </h3>
            <p className="mt-2 text-sm text-slate-600 leading-relaxed">
              Summer women&apos;s entry share climbed monotonically from{" "}
              <span className="font-mono-num font-semibold text-slate-900">36.3%</span> (Atlanta
              1996) to <span className="font-mono-num font-semibold text-slate-900">45.5%</span>{" "}
              (Rio 2016; Kendall &tau; = 1.00, p = 0.003). Meanwhile, Summer medal concentration
              remained structurally stable (HHI 442.9 &rarr; 417.6), whereas Winter Gold
              concentration broadened sharply (HHI 995.8 &rarr; 758.1, p = 0.036).
            </p>
          </div>
          <div className="mt-5 flex flex-wrap gap-3">
            <Link
              to="/parity"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-700 text-white text-xs font-medium hover:bg-teal-800 transition-colors"
            >
              Audit Gender Parity <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              to="/concentration"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-slate-100 text-slate-800 text-xs font-medium hover:bg-slate-200 transition-colors"
            >
              <Award className="h-3.5 w-3.5" /> Medal HHI &amp; Openness
            </Link>
          </div>
        </div>
      </div>

      {health && <EthicalNoticeBanner text={health.ethical_notice} />}

      {health && (
        <div className="bg-white border border-slate-200 rounded-xl p-4 text-xs text-slate-600 leading-relaxed">
          <span className="font-semibold text-slate-800">Dataset Provenance: </span>
          {health.provenance_note}
        </div>
      )}
    </div>
  );
};
