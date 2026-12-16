import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Check, XCircle } from "lucide-react";
import { api } from "../api/client";
import { InfoTooltip } from "../components/Badges";

export const SeparationPage: React.FC = () => {
  const { data, isLoading } = useQuery({
    queryKey: ["separation"],
    queryFn: api.separation,
  });
  const [search, setSearch] = useState("");

  if (isLoading || !data) {
    return <div className="text-sm text-slate-500">Computing sport effect sizes...</div>;
  }

  const topChartData = [
    ...data.sports.slice(0, 8).map((s) => ({ ...s, tier: "High" })),
    ...data.sports.slice(-6).map((s) => ({ ...s, tier: "Low" })),
  ];

  const filteredCohorts = data.cohorts.filter(
    (c) =>
      c.sport.toLowerCase().includes(search.toLowerCase()) ||
      c.sex.toLowerCase() === search.toLowerCase(),
  );

  return (
    <div className="space-y-6">
      <header className="border-b border-slate-200 pb-4">
        <div className="text-xs font-semibold uppercase tracking-widest text-amber-700">
          Anthropometry · Inferential Effect Sizes &amp; Separation Science
        </div>
        <h2 className="mt-1 font-editorial text-2xl font-semibold text-slate-900">
          Where Physical Morphology Separates Medallists vs. Non-Medallists
        </h2>
        <p className="mt-1 text-sm text-slate-600 max-w-3xl">
          Ranked by Composite Anthropometric Separation Index (CASI)
          <InfoTooltip text="0–1 score measuring how strongly physical size and age separate medallists from non-medallists in each sport." />{" "}
          combining 5-fold athlete-grouped CV ROC-AUC and peak Cliff&apos;s |&delta;| across {data.total_qualified_cohorts} qualified Sport &times; Sex cohorts (N &ge; 30).
        </p>
      </header>

      {/* Top 3 High vs Top 3 Low Highlight Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-white border border-slate-200 border-t-2 border-t-amber-600 rounded-xl p-5 shadow-2xs">
          <h3 className="text-sm font-semibold text-slate-900">
            Top 3 High Physical-Separation Sports
          </h3>
          <p className="text-xs text-slate-500 mt-0.5 mb-3">
            Strongest morphological/age differentiation between medallists and peers
          </p>
          <div className="space-y-2.5">
            {data.top3_high_separation_sports.map((s, idx) => (
              <div
                key={s.sport}
                className="flex items-center justify-between bg-amber-50/50 border border-amber-200/70 rounded-lg px-3.5 py-2.5"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {idx + 1}. {s.sport}
                  </div>
                  <div className="text-xs text-slate-600">
                    Medallists N={s.total_medallist_n} · Completeness {s.min_completeness_pct}%
                  </div>
                </div>
                <div className="text-right font-mono-num">
                  <div className="text-sm font-semibold text-amber-800">
                    CASI {s.mean_casi_score.toFixed(3)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    CV AUC {s.mean_cv_auc.toFixed(3)} · |&delta;| {s.max_abs_cliffs_delta.toFixed(2)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white border border-slate-200 border-t-2 border-t-slate-600 rounded-xl p-5 shadow-2xs">
          <h3 className="text-sm font-semibold text-slate-900">
            Top 3 Low Physical-Separation Sports
          </h3>
          <p className="text-xs text-slate-500 mt-0.5 mb-3">
            Weight classes, tactical skill, or equipment dominate over raw size
          </p>
          <div className="space-y-2.5">
            {data.top3_low_separation_sports.map((s, idx) => (
              <div
                key={s.sport}
                className="flex items-center justify-between bg-slate-50 border border-slate-200 rounded-lg px-3.5 py-2.5"
              >
                <div>
                  <div className="text-sm font-semibold text-slate-900">
                    {idx + 1}. {s.sport}
                  </div>
                  <div className="text-xs text-slate-600">
                    Medallists N={s.total_medallist_n} · Completeness {s.min_completeness_pct}%
                  </div>
                </div>
                <div className="text-right font-mono-num">
                  <div className="text-sm font-semibold text-slate-700">
                    CASI {s.mean_casi_score.toFixed(3)}
                  </div>
                  <div className="text-[11px] text-slate-500">
                    CV AUC {s.mean_cv_auc.toFixed(3)} · |&delta;| {s.max_abs_cliffs_delta.toFixed(2)}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Advisory: What NOC should and should not conclude */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="bg-teal-50/60 border border-teal-200 rounded-xl p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-teal-800 mb-2">
            <Check className="h-4 w-4" /> What the NOC Should Conclude
          </div>
          <ul className="text-xs text-teal-950 space-y-1.5 list-disc pl-4 leading-relaxed">
            <li>
              Use sport-specific percentile envelopes as descriptive context for conditioning and
              event-discipline guidance (e.g., openweight vs. lightweight rowing, alpine speed vs. technical events).
            </li>
            <li>
              Recognize that high CASI sports still overlap substantially—even AUC 0.72 leaves large room for physiological and tactical outliers.
            </li>
          </ul>
        </div>
        <div className="bg-rose-50/60 border border-rose-200 rounded-xl p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-rose-800 mb-2">
            <XCircle className="h-4 w-4" /> What the NOC Must Not Conclude
          </div>
          <ul className="text-xs text-rose-950 space-y-1.5 list-disc pl-4 leading-relaxed">
            <li>
              Never exclude athletes based on anthropometric cutoffs—doing so systematically discards outliers in skill- and weight-class sports (Baseball, Judo, Weightlifting).
            </li>
            <li>
              Do not treat sport-level averages as event-level prescriptions where weight classes (e.g. Judo, Boxing, Weightlifting) cancel out at sport aggregation.
            </li>
          </ul>
        </div>
      </div>

      {/* Chart */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
        <h3 className="text-sm font-semibold text-slate-900 mb-1">
          Highest vs. Lowest Physical Separation Sports (CASI Score)
        </h3>
        <p className="text-xs text-slate-500 mb-4">
          Gold bars: Top 8 highest separation · Slate bars: Bottom 6 lowest separation
        </p>
        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={topChartData} layout="vertical" margin={{ left: 130, right: 20 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" horizontal={false} />
              <XAxis type="number" domain={[0, 0.5]} tick={{ fontSize: 11 }} />
              <YAxis dataKey="sport" type="category" width={125} tick={{ fontSize: 11 }} />
              <Tooltip formatter={(val: number) => [val.toFixed(4), "Mean CASI"]} />
              <Bar dataKey="mean_casi_score" radius={[0, 4, 4, 0]} isAnimationActive={false}>
                {topChartData.map((entry) => (
                  <Cell
                    key={entry.sport}
                    fill={entry.tier === "High" ? "#b45309" : "#64748b"}
                  />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      </section>

      {/* Full Cohort Table */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h3 className="text-sm font-semibold text-slate-900">
            Qualified Sport &times; Sex Effect-Size Matrix (BH-FDR Corrected)
          </h3>
          <input
            type="text"
            placeholder="Filter sport (e.g. Rowing, Judo)..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs w-64"
          />
        </div>
        <div className="overflow-x-auto max-h-96">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-600">
              <tr>
                <th className="py-2 px-2 text-left">Sport</th>
                <th className="py-2 px-2 text-center">Sex</th>
                <th className="py-2 px-2 text-right">Med N</th>
                <th className="py-2 px-2 text-right">CASI</th>
                <th className="py-2 px-2 text-right">CV AUC</th>
                <th className="py-2 px-2 text-right">Height &Delta; (cm)</th>
                <th className="py-2 px-2 text-right">Height Cliff &delta;</th>
                <th className="py-2 px-2 text-right">Weight &Delta; (kg)</th>
                <th className="py-2 px-2 text-right">Age Cliff &delta;</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 font-mono-num">
              {filteredCohorts.map((c) => (
                <tr key={`${c.sport}-${c.sex}`} className="hover:bg-slate-50">
                  <td className="py-2 px-2 font-sans font-medium text-slate-900">{c.sport}</td>
                  <td className="py-2 px-2 text-center">{c.sex}</td>
                  <td className="py-2 px-2 text-right">{c.medallist_n}</td>
                  <td className="py-2 px-2 text-right font-semibold text-amber-800">
                    {c.casi_score.toFixed(3)}
                  </td>
                  <td className="py-2 px-2 text-right">{c.within_sport_cv_auc.toFixed(3)}</td>
                  <td className="py-2 px-2 text-right">
                    {c.metrics.height.median_diff >= 0 ? "+" : ""}
                    {c.metrics.height.median_diff.toFixed(1)}
                  </td>
                  <td className="py-2 px-2 text-right">
                    {c.metrics.height.cliffs_delta.toFixed(3)}
                    {c.metrics.height.significant_fdr_05 ? "*" : ""}
                  </td>
                  <td className="py-2 px-2 text-right">
                    {c.metrics.weight.median_diff >= 0 ? "+" : ""}
                    {c.metrics.weight.median_diff.toFixed(1)}
                  </td>
                  <td className="py-2 px-2 text-right">
                    {c.metrics.age.cliffs_delta.toFixed(3)}
                    {c.metrics.age.significant_fdr_05 ? "*" : ""}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
};
