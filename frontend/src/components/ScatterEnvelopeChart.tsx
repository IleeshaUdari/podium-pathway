import React from "react";
import {
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts";
import type { ScatterPoint } from "../types/api";

interface Props {
  points: ScatterPoint[];
  inputHeight: number;
  inputWeight: number;
}

export const ScatterEnvelopeChart: React.FC<Props> = ({
  points,
  inputHeight,
  inputWeight,
}) => {
  const nonMeds = points.filter((p) => p.cohort_group === "Non-medallist");
  const meds = points.filter((p) => p.cohort_group === "Medallist");
  const candidate = [{ height_cm: inputHeight, weight_kg: inputWeight, age: null }];

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-2xs">
      <div className="flex items-center justify-between mb-2">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">
            Height vs. Weight Podium Envelope
          </h4>
          <p className="text-xs text-slate-500">
            Stratified sample of deduplicated athlete-sport-Games profiles (1996–2016)
          </p>
        </div>
      </div>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart margin={{ top: 10, right: 16, bottom: 10, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              type="number"
              dataKey="height_cm"
              name="Height"
              unit=" cm"
              domain={["auto", "auto"]}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <YAxis
              type="number"
              dataKey="weight_kg"
              name="Weight"
              unit=" kg"
              domain={["auto", "auto"]}
              tick={{ fontSize: 11, fill: "#64748b" }}
            />
            <ZAxis range={[28, 28]} />
            <Tooltip
              cursor={{ strokeDasharray: "3 3" }}
              formatter={(value: number, name: string) => [
                `${value}`,
                name === "Height" ? "Height (cm)" : "Weight (kg)",
              ]}
            />
            <Legend wrapperStyle={{ fontSize: "12px" }} />
            <Scatter
              name="Non-medallists"
              data={nonMeds}
              fill="#94a3b8"
              fillOpacity={0.45}
              isAnimationActive={false}
            />
            <Scatter
              name="Medallists"
              data={meds}
              fill="#d97706"
              fillOpacity={0.78}
              isAnimationActive={false}
            />
            <Scatter
              name="Candidate Profile"
              data={candidate}
              fill="#0f172a"
              shape="diamond"
              isAnimationActive={false}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
