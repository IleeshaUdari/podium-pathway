import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Printer } from "lucide-react";
import { api } from "../api/client";
import { KpiCard } from "../components/Badges";
import type { MedalScope, Season } from "../types/api";

export const ConcentrationPage: React.FC = () => {
  const [season, setSeason] = useState<Season>("Summer");
  const [medalScope, setMedalScope] = useState<MedalScope>("ALL");
  const [selectedYear, setSelectedYear] = useState<number | undefined>(undefined);
  const [greyscaleMode, setGreyscaleMode] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["concentration-audit", season, medalScope, selectedYear],
    queryFn: () =>
      api.concentrationAudit({ season, medal_scope: medalScope, games_year: selectedYear }),
  });

  const latest = data?.rows?.[data.rows.length - 1];
  const earliest = data?.rows?.[0];

  const cTop5 = greyscaleMode ? "#0f172a" : "#1d4ed8";
  const cConv = greyscaleMode ? "#52525b" : "#0d9488";
  const cHhi = greyscaleMode ? "#18181b" : "#b45309";

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-widest text-blue-700">
            Governance · Medal Concentration &amp; Openness
          </div>
          <h2 className="mt-1 font-editorial text-2xl font-semibold text-slate-900">
            Medal Concentration (HHI &amp; Top-5 Share) &amp; Podium Openness
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Team-deduplicated NOC medal shares from <code className="font-mono-num text-xs bg-slate-100 px-1 rounded">rpt.usp_MedalConcentration</code>.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setGreyscaleMode((g) => !g)}
          className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-xs font-medium transition-colors ${
            greyscaleMode
              ? "bg-slate-900 text-white border-slate-900"
              : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
          }`}
        >
          <Printer className="h-3.5 w-3.5" />
          {greyscaleMode ? "Print Greyscale Mode: ON" : "Preview Greyscale Print Mode"}
        </button>
      </header>

      {/* Parameter Bar */}
      <section className="bg-white border border-slate-200 rounded-xl p-4 shadow-2xs flex flex-wrap items-center gap-6">
        <div>
          <div className="text-xs font-medium text-slate-600 mb-1">Season</div>
          <div className="inline-flex rounded-lg border border-slate-300 overflow-hidden">
            {(["Summer", "Winter"] as Season[]).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => {
                  setSeason(s);
                  setSelectedYear(undefined);
                }}
                className={`px-4 py-1.5 text-xs font-semibold ${
                  season === s ? "bg-slate-900 text-white" : "bg-white text-slate-700"
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div>
          <div className="text-xs font-medium text-slate-600 mb-1">Medal Scope</div>
          <div className="inline-flex rounded-lg border border-slate-300 overflow-hidden">
            {(
              [
                { k: "ALL", lbl: "All Medals (G+S+B)" },
                { k: "GOLD", lbl: "Gold Only" },
              ] as { k: MedalScope; lbl: string }[]
            ).map((opt) => (
              <button
                key={opt.k}
                type="button"
                onClick={() => setMedalScope(opt.k)}
                className={`px-4 py-1.5 text-xs font-semibold ${
                  medalScope === opt.k ? "bg-amber-700 text-white" : "bg-white text-slate-700"
                }`}
              >
                {opt.lbl}
              </button>
            ))}
          </div>
        </div>

        {data && (
          <div className="ml-auto text-xs text-slate-500">
            Showing NOC podium breakdown for{" "}
            <select
              value={data.selected_games_year}
              onChange={(e) => setSelectedYear(Number(e.target.value))}
              className="ml-1 rounded border border-slate-300 px-2 py-1 font-mono-num text-slate-900"
            >
              {data.rows.map((r) => (
                <option key={r.games_year} value={r.games_year}>
                  {r.games_name}
                </option>
              ))}
            </select>
          </div>
        )}
      </section>

      {isLoading || !data ? (
        <div className="text-sm text-slate-500">Loading concentration metrics...</div>
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <KpiCard
              label={`Medalling NOCs (${latest?.games_year})`}
              value={String(latest?.distinct_medalling_nocs ?? 0)}
              detail={`vs ${earliest?.distinct_medalling_nocs ?? 0} in ${earliest?.games_year} · Out of ${latest?.distinct_participating_nocs ?? 0} entered`}
              accent="slate"
            />
            <KpiCard
              label="Top-5 NOC Medal Share"
              value={`${latest?.top5_share_pct.toFixed(1)}%`}
              detail={`vs ${earliest?.top5_share_pct.toFixed(1)}% in ${earliest?.games_year}`}
              accent="blue"
            />
            <KpiCard
              label="Herfindahl-Hirschman Index"
              tooltip="Concentration score (0–10,000). Lower HHI means medals are spread across more nations; higher HHI means fewer nations dominate."
              value={latest?.hhi_10000.toFixed(1) ?? "0"}
              detail={`Effective nations (1/HHI): ${latest?.effective_medalling_nations.toFixed(1)}`}
              accent="gold"
            />
            <KpiCard
              label="Openness (NOC Conversion)"
              tooltip="Percentage of participating nations that won at least one medal (Medalling NOCs divided by Participating NOCs)."
              value={`${latest?.noc_medal_conversion_pct.toFixed(1)}%`}
              detail={`${latest?.first_time_window_medalling_nocs ?? 0} new-in-window NOCs in ${latest?.games_year}`}
              accent="teal"
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
            <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
              <h3 className="text-sm font-semibold text-slate-900 mb-1">
                Top-5 Medal Share (%) vs. NOC Medal Conversion (%)
              </h3>
              <p className="text-xs text-slate-500 mb-3">
                Distinguished by solid vs. dashed strokes &amp; square vs. circle markers for greyscale print legibility
              </p>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.rows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="games_year" tick={{ fontSize: 11 }} />
                    <YAxis domain={[0, 75]} unit="%" tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="top5_share_pct"
                      name="Top-5 NOC Share (%)"
                      stroke={cTop5}
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: cTop5 }}
                      isAnimationActive={false}
                    />
                    <Line
                      type="monotone"
                      dataKey="noc_medal_conversion_pct"
                      name="NOC Conversion Rate (%)"
                      stroke={cConv}
                      strokeWidth={2.2}
                      strokeDasharray="6 3"
                      dot={{ r: 4, strokeWidth: 2, fill: "#ffffff" }}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
              <h3 className="text-sm font-semibold text-slate-900 mb-1">
                Herfindahl-Hirschman Index (HHI, 0–10,000 Scale)
              </h3>
              <p className="text-xs text-slate-500 mb-3">
                Lower HHI indicates broader international distribution of {medalScope === "GOLD" ? "Gold medals" : "all medals"}
              </p>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={data.rows}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="games_year" tick={{ fontSize: 11 }} />
                    <YAxis domain={["auto", "auto"]} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="hhi_10000"
                      name="HHI (0–10,000)"
                      stroke={cHhi}
                      strokeWidth={2.5}
                      dot={{ r: 4, fill: cHhi }}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <section className="lg:col-span-2 bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Games Concentration &amp; Openness Table ({season}, {medalScope})
              </h3>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead className="border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="py-2 text-left">Games</th>
                      <th className="py-2 text-right">Part. NOCs</th>
                      <th className="py-2 text-right">Med. NOCs</th>
                      <th className="py-2 text-right">Medals</th>
                      <th className="py-2 text-right">Top-5 %</th>
                      <th className="py-2 text-right">HHI</th>
                      <th className="py-2 text-right">Eff. Nations</th>
                      <th className="py-2 text-right">Conv. %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono-num">
                    {data.rows.map((r) => (
                      <tr key={r.games_key} className="hover:bg-slate-50">
                        <td className="py-2 font-sans font-medium text-slate-900">{r.games_name}</td>
                        <td className="py-2 text-right">{r.distinct_participating_nocs}</td>
                        <td className="py-2 text-right">{r.distinct_medalling_nocs}</td>
                        <td className="py-2 text-right">{r.total_deduplicated_medals}</td>
                        <td className="py-2 text-right">{r.top5_share_pct.toFixed(2)}%</td>
                        <td className="py-2 text-right font-semibold">{r.hhi_10000.toFixed(1)}</td>
                        <td className="py-2 text-right">{r.effective_medalling_nations.toFixed(1)}</td>
                        <td className="py-2 text-right text-teal-800 font-semibold">
                          {r.noc_medal_conversion_pct.toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
              <h3 className="text-sm font-semibold text-slate-900 mb-3">
                Top NOCs in {data.selected_games_year} ({medalScope})
              </h3>
              <div className="space-y-1.5 text-xs">
                {data.top_nocs.slice(0, 8).map((n) => (
                  <div
                    key={n.noc_code}
                    className="flex items-center justify-between py-1.5 border-b border-slate-100"
                  >
                    <div>
                      <span className="font-mono-num text-slate-400 mr-2">#{n.noc_rank}</span>
                      <span className="font-semibold text-slate-900">{n.noc_code}</span>
                      <span className="text-slate-500 ml-1.5">{n.region_name}</span>
                    </div>
                    <div className="font-mono-num text-slate-800">
                      <strong>{n.total_medals}</strong>{" "}
                      <span className="text-slate-400">({n.medal_share_pct.toFixed(1)}%)</span>
                    </div>
                  </div>
                ))}
              </div>
            </section>
          </div>

          <section className="bg-white border border-slate-200 rounded-xl p-5 text-xs text-slate-600 space-y-2 leading-relaxed">
            <div>
              <strong className="text-slate-900">Openness Metric Definition: </strong>
              {data.openness_definition.primary_metric} — {data.openness_definition.justification}
            </div>
            <div>
              <strong className="text-slate-900">Known Metric Weakness: </strong>
              {data.openness_definition.weakness}
            </div>
            <div>
              <strong className="text-slate-900">Team-Medal Deduplication Rule: </strong>
              {data.team_dedup_rule}
            </div>
          </section>
        </>
      )}
    </div>
  );
};
