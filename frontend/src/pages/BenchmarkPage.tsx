import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BrainCircuit, CheckCircle, Sliders } from "lucide-react";
import { api } from "../api/client";
import {
  CompletenessMeter,
  EmptyStateCard,
  EthicalNoticeBanner,
  KpiCard,
  ReliabilityBadge,
} from "../components/Badges";
import { DistributionChart } from "../components/DistributionChart";
import { ScatterEnvelopeChart } from "../components/ScatterEnvelopeChart";
import type { Sex } from "../types/api";

export const BenchmarkPage: React.FC = () => {
  const { data: filters } = useQuery({
    queryKey: ["filters-all"],
    queryFn: () => api.filters(),
  });
  const { data: modelCard } = useQuery({
    queryKey: ["model-card"],
    queryFn: api.modelCard,
  });

  const [sport, setSport] = useState("Rowing");
  const [sex, setSex] = useState<Sex>("F");
  const [fromYear, setFromYear] = useState(1996);
  const [toYear, setToYear] = useState(2016);
  const [age, setAge] = useState(26);
  const [heightCm, setHeightCm] = useState(181);
  const [weightKg, setWeightKg] = useState(75);
  const [showModelDiag, setShowModelDiag] = useState(false);

  const { data, isFetching, error } = useQuery({
    queryKey: ["benchmark-eval", sport, sex, fromYear, toYear, age, heightCm, weightKg],
    queryFn: () =>
      api.evaluateBenchmark({
        sport,
        sex,
        from_year: fromYear,
        to_year: toYear,
        age,
        height_cm: heightCm,
        weight_kg: weightKg,
      }),
    enabled: Boolean(sport) && fromYear <= toYear,
  });

  useEffect(() => {
    if (filters?.sports.length && !filters.sports.includes(sport)) {
      setSport(filters.sports[0]);
    }
  }, [filters, sport]);

  const bmi = weightKg / ((heightCm / 100) ** 2);

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4 border-b border-slate-200 pb-4">
        <div>
          <div className="text-xs font-semibold uppercase tracking-widest text-amber-700">
            Anthropometry · What-If Profile Explorer &amp; ML Scoring
          </div>
          <h2 className="mt-1 font-editorial text-2xl font-semibold text-slate-900">
            Athlete Profile Benchmark Engine
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Live query against <code className="font-mono-num text-xs bg-slate-100 px-1.5 py-0.5 rounded">dbo.usp_ProfileBenchmark</code> paired with calibrated HistGradientBoosting scoring.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowModelDiag((s) => !s)}
          className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <BrainCircuit className="h-3.5 w-3.5 text-blue-700" />
          {showModelDiag ? "Hide ML Validation Card" : "View ML Validation & Calibration"}
        </button>
      </header>

      {/* Parameter Control Deck */}
      <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-5">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
          <Sliders className="h-3.5 w-3.5" />
          Cohort &amp; Candidate What-If Parameters
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Sport</label>
            <select
              value={sport}
              onChange={(e) => setSport(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-900"
            >
              {(filters?.sports ?? ["Rowing"]).map((sp) => (
                <option key={sp} value={sp}>
                  {sp}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Sex</label>
            <div className="grid grid-cols-2 gap-2">
              {(["F", "M"] as Sex[]).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => setSex(s)}
                  className={`py-2 rounded-lg text-sm font-medium border transition-colors ${
                    sex === s
                      ? "bg-slate-900 text-white border-slate-900"
                      : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
                  }`}
                >
                  {s === "F" ? "Women (F)" : "Men (M)"}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">From Year</label>
            <select
              value={fromYear}
              onChange={(e) => {
                const v = Number(e.target.value);
                setFromYear(v);
                if (v > toYear) setToYear(v);
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-mono-num"
            >
              {[1996, 1998, 2000, 2002, 2004, 2006, 2008, 2010, 2012, 2014, 2016].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">To Year</label>
            <select
              value={toYear}
              onChange={(e) => {
                const v = Number(e.target.value);
                setToYear(v);
                if (v < fromYear) setFromYear(v);
              }}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-mono-num"
            >
              {[1996, 1998, 2000, 2002, 2004, 2006, 2008, 2010, 2012, 2014, 2016].map((y) => (
                <option key={y} value={y}>
                  {y}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-4 gap-5 pt-2 border-t border-slate-100">
          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="font-medium text-slate-700">Age (years)</span>
              <span className="font-mono-num font-semibold text-slate-900">{age} yrs</span>
            </div>
            <input
              type="range"
              min={13}
              max={60}
              step={1}
              value={age}
              onChange={(e) => setAge(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="font-medium text-slate-700">Height (cm)</span>
              <span className="font-mono-num font-semibold text-slate-900">{heightCm} cm</span>
            </div>
            <input
              type="range"
              min={135}
              max={220}
              step={1}
              value={heightCm}
              onChange={(e) => setHeightCm(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </div>

          <div>
            <div className="flex justify-between text-xs mb-1">
              <span className="font-medium text-slate-700">Weight (kg)</span>
              <span className="font-mono-num font-semibold text-slate-900">{weightKg} kg</span>
            </div>
            <input
              type="range"
              min={32}
              max={160}
              step={1}
              value={weightKg}
              onChange={(e) => setWeightKg(Number(e.target.value))}
              className="w-full accent-slate-900"
            />
          </div>

          <div className="bg-slate-50 rounded-lg px-3.5 py-2 border border-slate-200 flex items-center justify-between gap-2">
            <div>
              <div className="text-[11px] uppercase tracking-wider text-slate-500 font-medium">
                Derived BMI
              </div>
              <div className="text-lg font-semibold font-mono-num text-slate-900">
                {bmi.toFixed(1)} <span className="text-xs font-normal text-slate-500">kg/m²</span>
              </div>
            </div>
            <span
              className={`inline-flex items-center px-2.5 py-1 rounded-full text-xs font-medium border ${
                bmi < 13 || bmi > 50
                  ? "bg-rose-50 text-rose-800 border-rose-200"
                  : bmi < 18.5 || bmi >= 30
                    ? "bg-amber-50 text-amber-900 border-amber-200"
                    : "bg-emerald-50 text-emerald-800 border-emerald-200"
              }`}
            >
              {bmi < 13 || bmi > 50
                ? "Extreme (<13 or >50)"
                : bmi < 18.5
                  ? "Underweight (<18.5)"
                  : bmi < 25
                    ? "Normal (18.5–24.9)"
                    : bmi < 30
                      ? "Athletic / Over (25–29.9)"
                      : "High Mass (30–50)"}
            </span>
          </div>
        </div>
      </section>

      {error && (
        <EmptyStateCard title="Evaluation Error" message={(error as Error).message} />
      )}

      {data?.empty_result && (
        <EmptyStateCard
          title="No Historical Benchmark Records for This Filter Combination"
          message={data.empty_message ?? "Broaden the year range or verify sport/sex pairing."}
        />
      )}

      {data && !data.empty_result && (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-white border border-slate-200 border-t-2 border-t-slate-800 rounded-xl p-4 shadow-2xs flex flex-col justify-between">
              <div>
                <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
                  Sample Size (Medallists / All)
                </div>
                <div className="mt-1.5 text-2xl font-semibold text-slate-900 font-mono-num">
                  {`${data.medallist_n.toLocaleString()} / ${data.all_participant_n.toLocaleString()}`}
                </div>
                <div className="mt-1 text-xs text-slate-500 leading-snug">
                  {isFetching ? "Updating..." : `${data.season} cohort (${data.from_year}–${data.to_year})`}
                </div>
              </div>
              <div className="mt-2.5">
                <ReliabilityBadge tier={data.reliability_tier} isLow={data.is_low_sample_size} />
              </div>
            </div>
            <div className="bg-white border border-slate-200 border-t-2 border-t-amber-600 rounded-xl p-4 shadow-2xs flex flex-col justify-between">
              <div>
                <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
                  ML Medallist Proximity
                </div>
                <div className="mt-1.5 text-2xl font-semibold text-slate-900 font-mono-num">
                  {data.ml_assessment
                    ? `${data.ml_assessment.medallist_proximity_score.toFixed(1)} / 100`
                    : "N/A"}
                </div>
                <div className="mt-1 text-xs text-slate-500 leading-snug">
                  {data.ml_assessment
                    ? `Mahalanobis d = ${data.ml_assessment.mahalanobis_distance.toFixed(2)}`
                    : ""}
                </div>
              </div>
              {data.ml_assessment && (
                <div className="mt-2.5">
                  <span
                    className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-[11px] font-medium border ${
                      data.ml_assessment.medallist_proximity_score >= 70
                        ? "bg-teal-50 text-teal-800 border-teal-200"
                        : data.ml_assessment.medallist_proximity_score >= 40
                          ? "bg-amber-50 text-amber-900 border-amber-200"
                          : "bg-slate-100 text-slate-700 border-slate-300"
                    }`}
                  >
                    {data.ml_assessment.medallist_proximity_score >= 70
                      ? "Strong Envelope Alignment"
                      : data.ml_assessment.medallist_proximity_score >= 40
                        ? "Moderate Alignment · Advisory"
                        : "Outside Typical P25–P75 · Advisory Only"}
                  </span>
                </div>
              )}
            </div>
            <KpiCard
              label="Relative Likelihood Index"
              value={
                data.ml_assessment
                  ? `${data.ml_assessment.relative_likelihood_index.toFixed(2)}×`
                  : "N/A"
              }
              detail={
                data.ml_assessment
                  ? `Calibrated p = ${(data.ml_assessment.calibrated_probability * 100).toFixed(1)}% vs cohort ${(data.ml_assessment.cohort_baseline_probability * 100).toFixed(1)}%`
                  : ""
              }
              accent="blue"
            />
            <div className="bg-white border border-slate-200 border-t-2 border-t-teal-600 rounded-xl p-4 shadow-2xs space-y-2.5">
              <div className="text-xs font-medium uppercase tracking-wider text-slate-500">
                Data Completeness (Medallists)
              </div>
              <CompletenessMeter label="Height Recorded" pct={data.med_height_completeness_pct} />
              <CompletenessMeter label="Weight Recorded" pct={data.med_weight_completeness_pct} />
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
            <DistributionChart
              title="Age Distribution"
              unit="yrs"
              data={data.age_distribution}
              inputValue={data.input_age}
              medMedian={data.med_age_median}
              pctMedallist={data.age_pct_medallist}
              pctAll={data.age_pct_all}
            />
            <DistributionChart
              title="Height Distribution"
              unit="cm"
              data={data.height_distribution}
              inputValue={data.input_height_cm}
              medMedian={data.med_height_median}
              pctMedallist={data.height_pct_medallist}
              pctAll={data.height_pct_all}
            />
            <DistributionChart
              title="Weight Distribution"
              unit="kg"
              data={data.weight_distribution}
              inputValue={data.input_weight_kg}
              medMedian={data.med_weight_median}
              pctMedallist={data.weight_pct_medallist}
              pctAll={data.weight_pct_all}
            />
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
            <div className="lg:col-span-2">
              <ScatterEnvelopeChart
                points={data.scatter_sample}
                inputHeight={data.input_height_cm}
                inputWeight={data.input_weight_kg}
              />
            </div>

            <div className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-4">
              <div>
                <h4 className="text-sm font-semibold text-slate-900">
                  Local Feature Attributions &amp; Quartiles
                </h4>
                <p className="text-xs text-slate-500 mt-0.5">
                  Marginal sensitivity vs. {data.sport} ({data.sex}) median athlete
                </p>
              </div>

              {data.ml_assessment && (
                <div className="space-y-3">
                  {data.ml_assessment.local_attributions.map((attr) => {
                    const pos = attr.likelihood_delta_pct_pts >= 0;
                    return (
                      <div key={attr.dimension} className="border border-slate-100 rounded-lg p-3 bg-slate-50/70">
                        <div className="flex justify-between text-xs font-medium text-slate-800">
                          <span>{attr.dimension}</span>
                          <span
                            className={`font-mono-num font-semibold ${
                              Math.abs(attr.likelihood_delta_pct_pts) < 0.05
                                ? "text-slate-600"
                                : pos
                                  ? "text-teal-700"
                                  : "text-amber-700"
                            }`}
                          >
                            {pos ? "+" : ""}
                            {attr.likelihood_delta_pct_pts.toFixed(2)} pp
                          </span>
                        </div>
                        <div className="mt-1 flex justify-between text-[11px] text-slate-500 font-mono-num">
                          <span>Input: {attr.input_value}</span>
                          <span>Cohort Median: {attr.cohort_median}</span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              <div className="border-t border-slate-200 pt-3">
                <div className="text-xs font-semibold text-slate-700 mb-2">
                  Medallist IQR (P25 – P50 – P75)
                </div>
                <table className="w-full text-xs font-mono-num">
                  <tbody className="divide-y divide-slate-100">
                    <tr>
                      <td className="py-1.5 font-sans text-slate-600">Age</td>
                      <td className="py-1.5 text-right text-slate-900">
                        {data.med_age_p25} / <strong>{data.med_age_median}</strong> / {data.med_age_p75}
                      </td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-600">Height (cm)</td>
                      <td className="py-1.5 text-right text-slate-900">
                        {data.med_height_p25} / <strong>{data.med_height_median}</strong> / {data.med_height_p75}
                      </td>
                    </tr>
                    <tr>
                      <td className="py-1.5 font-sans text-slate-600">Weight (kg)</td>
                      <td className="py-1.5 text-right text-slate-900">
                        {data.med_weight_p25} / <strong>{data.med_weight_median}</strong> / {data.med_weight_p75}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>

          <EthicalNoticeBanner text={data.ethical_notice} />
        </>
      )}

      {showModelDiag && modelCard && (
        <section className="bg-white border border-slate-200 rounded-xl p-5 shadow-2xs space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-900">
              ML Model Comparison &amp; Calibration Validation (5-Fold Group-CV + 2014–2016 Holdout)
            </h3>
            <span className="inline-flex items-center gap-1 text-xs text-emerald-700 font-medium">
              <CheckCircle className="h-3.5 w-3.5" /> Zero Athlete-ID Leakage
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-200 text-left text-slate-500 uppercase">
                  <th className="py-2 pr-4">Model Family</th>
                  <th className="py-2 px-3 text-right">5-Fold CV AUC</th>
                  <th className="py-2 px-3 text-right">Holdout AUC</th>
                  <th className="py-2 px-3 text-right">Holdout Brier</th>
                  <th className="py-2 px-3 text-right">Holdout ECE</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 font-mono-num">
                {modelCard.metrics.model_comparison.map((m) => (
                  <tr
                    key={m.model}
                    className={
                      m.model === modelCard.metrics.winning_model
                        ? "bg-amber-50/60 font-semibold"
                        : ""
                    }
                  >
                    <td className="py-2 pr-4 font-sans text-slate-900">{m.model}</td>
                    <td className="py-2 px-3 text-right">{m.cv_5fold.roc_auc.toFixed(4)}</td>
                    <td className="py-2 px-3 text-right">{m.temporal_holdout.roc_auc.toFixed(4)}</td>
                    <td className="py-2 px-3 text-right">{m.temporal_holdout.brier_score.toFixed(4)}</td>
                    <td className="py-2 px-3 text-right">{m.temporal_holdout.ece.toFixed(4)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
};
