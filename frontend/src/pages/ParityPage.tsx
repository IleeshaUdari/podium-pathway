import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, ExternalLink, X } from "lucide-react";
import { api } from "../api/client";
import { EmptyStateCard, KpiCard } from "../components/Badges";
import type { Season } from "../types/api";

export const ParityPage: React.FC = () => {
  const [season, setSeason] = useState<Season>("Summer");
  const [fromYear, setFromYear] = useState(1996);
  const [toYear, setToYear] = useState(2016);
  const [sport, setSport] = useState<string>("All");
  const [drillTarget, setDrillTarget] = useState<{
    season: Season;
    year: number;
    sport: string;
  } | null>(null);

  const { data: filters } = useQuery({
    queryKey: ["filters-parity", season, fromYear, toYear],
    queryFn: () => api.filters({ season, from_year: fromYear, to_year: toYear }),
  });

  const { data, isLoading } = useQuery({
    queryKey: ["parity-statement", season, fromYear, toYear, sport],
    queryFn: () =>
      api.parityStatement({ season, from_year: fromYear, to_year: toYear, sport }),
    enabled: fromYear <= toYear,
  });

  const { data: drillData, isFetching: drillLoading } = useQuery({
    queryKey: ["parity-drill", drillTarget],
    queryFn: () =>
      api.parityDrillthrough({
        season: drillTarget!.season,
        games_year: drillTarget!.year,
        sport: drillTarget!.sport,
      }),
    enabled: drillTarget !== null,
  });

  const exportCsv = () => {
    if (!data?.rows.length) return;
    const header =
      "Games,Year,Season,Sport,WomenEntered,MenEntered,TotalEntered,WomenSharePct,WomenEventsOpen,MenEventsOpen,ShareChangePctPts\n";
    const body = data.rows
      .map(
        (r) =>
          `"${r.games_name}",${r.games_year},${r.season},"${r.sport}",${r.women_entered},${r.men_entered},${r.total_entered},${r.women_share_pct},${r.women_events_open},${r.men_events_open},${r.share_change_pct_pts ?? ""}`,
      )
      .join("\n");
    const blob = new Blob([header + body], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `podium_pathway_parity_${season}_${fromYear}_${toYear}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const firstPoint = data?.games_summary_trend?.[0];
  const lastPoint = data?.games_summary_trend?.[data.games_summary_trend.length - 1];

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-widest text-teal-700">
            Governance · Gender Parity &amp; Event Drill-Through
          </div>
          <h2 className="mt-1 font-editorial text-2xl font-semibold text-slate-900">
            Gender Parity Statement &amp; Event Access Audit
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Cascading filters (<code className="font-mono-num text-xs bg-slate-100 px-1 rounded">Season &rarr; Games &rarr; Sport</code>) backed by{" "}
            <code className="font-mono-num text-xs bg-slate-100 px-1 rounded">rpt.usp_ParityStatement</code>. Click any sport row to drill into events.
          </p>
        </div>
        <button
          type="button"
          onClick={exportCsv}
          disabled={!data?.rows.length}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
        >
          <Download className="h-3.5 w-3.5" /> Export Statement CSV
        </button>
      </header>

      {/* Cascading Parameter Controls */}
      <section className="bg-white border border-slate-200 rounded-xl p-4 shadow-2xs grid grid-cols-1 md:grid-cols-4 gap-4">
        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">1. Season</label>
          <div className="grid grid-cols-2 gap-2">
            {(["Summer", "Winter"] as Season[]).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => {
                  setSeason(s);
                  setSport("All");
                  setFromYear(s === "Summer" ? 1996 : 1998);
                  setToYear(s === "Summer" ? 2016 : 2014);
                }}
                className={`py-2 rounded-lg text-xs font-semibold border ${
                  season === s
                    ? "bg-teal-700 text-white border-teal-700"
                    : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                }`}
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">2. From Games</label>
          <select
            value={fromYear}
            onChange={(e) => {
              const v = Number(e.target.value);
              setFromYear(v);
              if (v > toYear) setToYear(v);
            }}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono-num"
          >
            {(filters?.games ?? []).map((g) => (
              <option key={g.games_key} value={g.games_year}>
                {g.games_name} ({g.host_city})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">2b. To Games</label>
          <select
            value={toYear}
            onChange={(e) => {
              const v = Number(e.target.value);
              setToYear(v);
              if (v < fromYear) setFromYear(v);
            }}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs font-mono-num"
          >
            {(filters?.games ?? []).map((g) => (
              <option key={g.games_key} value={g.games_year}>
                {g.games_name} ({g.host_city})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700 mb-1">
            3. Sport (Cascaded)
          </label>
          <select
            value={sport}
            onChange={(e) => setSport(e.target.value)}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs"
          >
            <option value="All">All {season} Sports</option>
            {(filters?.sports ?? []).map((sp) => (
              <option key={sp} value={sp}>
                {sp}
              </option>
            ))}
          </select>
        </div>
      </section>

      {isLoading && <div className="text-sm text-slate-500">Loading parity statement...</div>}

      {data && data.row_count === 0 && (
        <EmptyStateCard
          title="No Matching Parity Records"
          message={
            data.empty_message ??
            "No rows matched this parameter combination."
          }
        />
      )}

      {data && data.row_count > 0 && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            <KpiCard
              label={`Baseline (${firstPoint?.games_name ?? fromYear})`}
              value={`${firstPoint?.women_share_pct.toFixed(2)}%`}
              detail={`${firstPoint?.women_entered.toLocaleString()} women / ${firstPoint?.total_entered.toLocaleString()} entries`}
              accent="slate"
            />
            <KpiCard
              label={`Latest (${lastPoint?.games_name ?? toYear})`}
              value={`${lastPoint?.women_share_pct.toFixed(2)}%`}
              detail={`${lastPoint?.women_entered.toLocaleString()} women / ${lastPoint?.total_entered.toLocaleString()} entries`}
              accent="teal"
            />
            <KpiCard
              label="Net Shift Across Window"
              value={
                firstPoint && lastPoint
                  ? `${lastPoint.women_share_pct - firstPoint.women_share_pct >= 0 ? "+" : ""}${(lastPoint.women_share_pct - firstPoint.women_share_pct).toFixed(2)} pp`
                  : "—"
              }
              detail={`Women events: ${firstPoint?.women_events_open ?? 0} → ${lastPoint?.women_events_open ?? 0}`}
              accent="gold"
            />
          </div>

          <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
            <h3 className="text-sm font-semibold text-slate-900 mb-1">
              Women&apos;s Entry Share Trajectory ({season} Games)
            </h3>
            <p className="text-xs text-slate-500 mb-4">
              Dashed reference line indicates 50.0% exact numerical parity
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={data.games_summary_trend}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="games_name" tick={{ fontSize: 11 }} />
                  <YAxis domain={[20, 55]} unit="%" tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: "12px" }} />
                  <ReferenceLine y={50} stroke="#94a3b8" strokeDasharray="4 4" />
                  <Line
                    type="monotone"
                    dataKey="women_share_pct"
                    name="Women's Share (%)"
                    stroke="#0d9488"
                    strokeWidth={2.5}
                    dot={{ r: 4 }}
                    isAnimationActive={false}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
            <div className="flex items-center justify-between mb-3">
              <h3 className="text-sm font-semibold text-slate-900">
                Games &times; Sport Parity Statement ({data.row_count} rows)
              </h3>
              <span className="text-xs text-slate-500">Click any row for event drill-through</span>
            </div>
            <div className="overflow-x-auto max-h-96">
              <table className="w-full text-xs">
                <thead className="sticky top-0 bg-slate-50 border-b border-slate-200 text-slate-600">
                  <tr>
                    <th className="py-2 px-2 text-left">Games</th>
                    <th className="py-2 px-2 text-left">Sport</th>
                    <th className="py-2 px-2 text-right">Women</th>
                    <th className="py-2 px-2 text-right">Men</th>
                    <th className="py-2 px-2 text-right">Women Share</th>
                    <th className="py-2 px-2 text-right">&Delta; vs Prev</th>
                    <th className="py-2 px-2 text-right">W Events</th>
                    <th className="py-2 px-2 text-right">M Events</th>
                    <th className="py-2 px-2 text-right">Drill</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 font-mono-num">
                  {data.rows.map((r) => (
                    <tr
                      key={`${r.games_year}-${r.sport}`}
                      onClick={() =>
                        setDrillTarget({ season: r.season, year: r.games_year, sport: r.sport })
                      }
                      className="hover:bg-teal-50/50 cursor-pointer transition-colors"
                    >
                      <td className="py-2 px-2 font-sans text-slate-700">{r.games_name}</td>
                      <td className="py-2 px-2 font-sans font-medium text-slate-900">{r.sport}</td>
                      <td className="py-2 px-2 text-right">{r.women_entered.toLocaleString()}</td>
                      <td className="py-2 px-2 text-right">{r.men_entered.toLocaleString()}</td>
                      <td className="py-2 px-2 text-right font-semibold text-teal-800">
                        {r.women_share_pct.toFixed(2)}%
                      </td>
                      <td className="py-2 px-2 text-right">
                        {r.share_change_pct_pts === null ? (
                          <span className="text-slate-400">—</span>
                        ) : (
                          <span
                            className={
                              r.share_change_pct_pts >= 0 ? "text-emerald-700" : "text-rose-700"
                            }
                          >
                            {r.share_change_pct_pts >= 0 ? "+" : ""}
                            {r.share_change_pct_pts.toFixed(2)} pp
                          </span>
                        )}
                      </td>
                      <td className="py-2 px-2 text-right">{r.women_events_open}</td>
                      <td className="py-2 px-2 text-right">{r.men_events_open}</td>
                      <td className="py-2 px-2 text-right">
                        <ExternalLink className="h-3.5 w-3.5 inline text-teal-700" />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </>
      )}

      {/* Event Drill-Through Slide-Over Drawer */}
      {drillTarget && (
        <div className="fixed inset-0 z-50 bg-slate-900/40 flex justify-end">
          <div className="w-full max-w-2xl bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col">
            <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-teal-700">
                  Drill-Through Detail · rpt.usp_ParityEventDrillthrough
                </div>
                <h3 className="font-editorial text-xl font-semibold text-slate-900">
                  {drillTarget.sport} — {drillTarget.year} {drillTarget.season}
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setDrillTarget(null)}
                className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="p-6 overflow-y-auto flex-1">
              {drillLoading && <div className="text-sm text-slate-500">Loading events...</div>}
              {drillData && (
                <table className="w-full text-xs">
                  <thead className="border-b border-slate-200 text-slate-600">
                    <tr>
                      <th className="py-2 text-left">Event</th>
                      <th className="py-2 text-center">Class</th>
                      <th className="py-2 text-right">Women</th>
                      <th className="py-2 text-right">Men</th>
                      <th className="py-2 text-right">NOCs</th>
                      <th className="py-2 text-right">W Share</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 font-mono-num">
                    {drillData.events.map((ev) => (
                      <tr key={ev.event_name}>
                        <td className="py-2 pr-2 font-sans text-slate-900">{ev.event_name}</td>
                        <td className="py-2 text-center font-sans">
                          <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px]">
                            {ev.event_gender_category}
                          </span>
                        </td>
                        <td className="py-2 text-right">{ev.women_entered}</td>
                        <td className="py-2 text-right">{ev.men_entered}</td>
                        <td className="py-2 text-right">{ev.participating_nocs}</td>
                        <td className="py-2 text-right font-semibold text-teal-800">
                          {ev.women_share_pct.toFixed(1)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
