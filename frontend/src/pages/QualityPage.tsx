import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";
import { KpiCard } from "../components/Badges";

export const QualityPage: React.FC = () => {
  const { data, isLoading } = useQuery({
    queryKey: ["quality-audit"],
    queryFn: api.qualityAudit,
  });
  const [scopeTab, setScopeTab] = useState<"1996-2016" | "Full Staging">("1996-2016");

  if (isLoading || !data) {
    return <div className="text-sm text-slate-500">Loading warehouse audit...</div>;
  }

  const c = data.warehouse_counts;
  const profiles = data.column_profiles.filter((p) => p.scope_label === scopeTab);
  const scopeMiss = data.missingness_by_sport_decade
    .filter((m) => m.in_analysis_scope)
    .sort((a, b) => b.missing_height_pct - a.missing_height_pct)
    .slice(0, 15);

  return (
    <div className="space-y-6">
      <header className="border-b border-slate-200 pb-4">
        <div className="text-xs font-semibold uppercase tracking-widest text-slate-600">
          Data Engineering &amp; Governance
        </div>
        <h2 className="mt-1 font-editorial text-2xl font-semibold text-slate-900">
          Star Schema Lineage, Data Quality Audit &amp; Missingness
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Direct audit of <code className="font-mono-num text-xs bg-slate-100 px-1 rounded">dq.DataQualityAudit</code>, Kimball star schema constraints, and team-medal deduplication.
        </p>
      </header>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard
          label="Staged Historical Rows"
          value={c.staged_rows?.toLocaleString() ?? "271,116"}
          detail="1896–2016 preserved in stg.RawAthleteEvents"
          accent="slate"
        />
        <KpiCard
          label="FactResult Scope Rows"
          value={c.fact_result_rows?.toLocaleString() ?? "102,643"}
          detail={`${c.dim_games ?? 11} Games · ${c.dim_events ?? 456} Events · ${c.dim_nocs ?? 210} NOCs`}
          accent="blue"
        />
        <KpiCard
          label="Team Medal Deduplication"
          value={`${c.raw_medallist_rows?.toLocaleString()} → ${c.deduplicated_noc_medals?.toLocaleString()}`}
          detail="Raw athlete medals collapsed to NOC podium count"
          accent="gold"
        />
        <KpiCard
          label="Anonymized Athletes"
          value={c.dim_athletes?.toLocaleString() ?? "53,201"}
          detail="Names excluded from dw.DimAthlete (DQ-010)"
          accent="teal"
        />
      </div>

      {/* Star Schema Visual Architecture */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">
          PodiumPathwayDB Star Schema (Schema: [dw])
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-5 gap-3 text-xs items-center">
          <div className="border border-slate-200 rounded-lg p-3 bg-slate-50">
            <div className="font-semibold text-slate-900">dw.DimAthlete</div>
            <div className="text-[11px] text-slate-500 font-mono-num mt-1">
              PK AthleteKey<br />UQ SourceAthleteID<br />Sex (M/F)<br />
              <span className="text-teal-700 font-sans">No PII Name</span>
            </div>
          </div>
          <div className="border border-slate-200 rounded-lg p-3 bg-slate-50">
            <div className="font-semibold text-slate-900">dw.DimEvent</div>
            <div className="text-[11px] text-slate-500 font-mono-num mt-1">
              PK EventKey<br />Sport, EventName<br />GenderCategory<br />IsTeamEvent (BIT)
            </div>
          </div>
          <div className="border-2 border-amber-500 rounded-lg p-3.5 bg-amber-50/40">
            <div className="font-semibold text-amber-900">dw.FactResult</div>
            <div className="text-[11px] text-slate-700 font-mono-num mt-1">
              PK ResultKey<br />FK AthleteKey, EventKey<br />FK GamesKey, NOCKey<br />
              Age, HeightCm, WeightKg, Bmi<br />MedalType, IsMedallist<br />IsImplausibleBiometric
            </div>
          </div>
          <div className="border border-slate-200 rounded-lg p-3 bg-slate-50">
            <div className="font-semibold text-slate-900">dw.DimGames</div>
            <div className="text-[11px] text-slate-500 font-mono-num mt-1">
              PK GamesKey<br />UQ GamesName<br />GamesYear (1996–2016)<br />Season, HostCity
            </div>
          </div>
          <div className="border border-slate-200 rounded-lg p-3 bg-slate-50">
            <div className="font-semibold text-slate-900">dw.DimNOC</div>
            <div className="text-[11px] text-slate-500 font-mono-num mt-1">
              PK NOCKey<br />UQ NOCCode (CHAR 3)<br />RegionName<br />Notes (SGP mapped)
            </div>
          </div>
        </div>
      </section>

      {/* Data Quality Rules */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">
          Persisted Audit Rules (dq.DataQualityAudit)
        </h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs">
            <thead className="border-b border-slate-200 text-slate-600">
              <tr>
                <th className="py-2 px-2 text-left">Code</th>
                <th className="py-2 px-2 text-left">Category</th>
                <th className="py-2 px-2 text-left">Rule Description</th>
                <th className="py-2 px-2 text-right">Affected</th>
                <th className="py-2 px-2 text-right">%</th>
                <th className="py-2 px-2 text-left">Action Taken</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.rules.map((r) => (
                <tr key={r.rule_code}>
                  <td className="py-2 px-2 font-mono-num font-semibold text-slate-900">
                    {r.rule_code}
                  </td>
                  <td className="py-2 px-2 text-slate-700 font-medium">{r.rule_category}</td>
                  <td className="py-2 px-2 text-slate-600">{r.rule_description}</td>
                  <td className="py-2 px-2 text-right font-mono-num">
                    {r.affected_row_count.toLocaleString()}
                  </td>
                  <td className="py-2 px-2 text-right font-mono-num">
                    {r.affected_pct.toFixed(2)}%
                  </td>
                  <td className="py-2 px-2 text-slate-600">{r.action_taken}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* Column Profile & Missingness */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Column Profile Summary</h3>
            <div className="inline-flex rounded border border-slate-300 overflow-hidden text-xs">
              {(["1996-2016", "Full Staging"] as const).map((sc) => (
                <button
                  key={sc}
                  type="button"
                  onClick={() => setScopeTab(sc)}
                  className={`px-2.5 py-1 ${
                    scopeTab === sc ? "bg-slate-900 text-white" : "bg-white text-slate-700"
                  }`}
                >
                  {sc}
                </button>
              ))}
            </div>
          </div>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-xs">
              <thead className="border-b border-slate-200 text-slate-600">
                <tr>
                  <th className="py-1.5 text-left">Column</th>
                  <th className="py-1.5 text-right">Null %</th>
                  <th className="py-1.5 text-right">Distinct</th>
                  <th className="py-1.5 text-right">Min</th>
                  <th className="py-1.5 text-right">Max</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono-num">
                {profiles.map((p) => (
                  <tr key={`${p.scope_label}-${p.column_name}`}>
                    <td className="py-1.5 font-sans font-medium text-slate-900">{p.column_name}</td>
                    <td className="py-1.5 text-right">{p.null_pct.toFixed(2)}%</td>
                    <td className="py-1.5 text-right">{p.distinct_count.toLocaleString()}</td>
                    <td className="py-1.5 text-right text-slate-500 truncate max-w-24">
                      {p.min_value ?? "—"}
                    </td>
                    <td className="py-1.5 text-right text-slate-500 truncate max-w-24">
                      {p.max_value ?? "—"}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Highest Biometric Missingness by Sport &times; Decade (1996–2016)
          </h3>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-xs">
              <thead className="border-b border-slate-200 text-slate-600">
                <tr>
                  <th className="py-1.5 text-left">Sport</th>
                  <th className="py-1.5 text-center">Decade</th>
                  <th className="py-1.5 text-right">Rows</th>
                  <th className="py-1.5 text-right">Missing Ht %</th>
                  <th className="py-1.5 text-right">Missing Wt %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono-num">
                {scopeMiss.map((m) => (
                  <tr key={`${m.sport}-${m.decade_label}`}>
                    <td className="py-1.5 font-sans font-medium text-slate-900">{m.sport}</td>
                    <td className="py-1.5 text-center">{m.decade_label}</td>
                    <td className="py-1.5 text-right">{m.total_rows}</td>
                    <td className="py-1.5 text-right text-amber-800">
                      {m.missing_height_pct.toFixed(1)}%
                    </td>
                    <td className="py-1.5 text-right text-amber-800">
                      {m.missing_weight_pct.toFixed(1)}%
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </div>
  );
};
