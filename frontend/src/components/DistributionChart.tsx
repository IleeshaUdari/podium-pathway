import React from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { DistributionCurvePoint } from "../types/api";

interface Props {
  title: string;
  unit: string;
  data: DistributionCurvePoint[];
  inputValue: number;
  medMedian: number | null;
  pctMedallist: number | null;
  pctAll: number | null;
}

export const DistributionChart: React.FC<Props> = ({
  title,
  unit,
  data,
  inputValue,
  medMedian,
  pctMedallist,
  pctAll,
}) => {
  return (
    <div className="bg-white border border-slate-200 rounded-xl p-4 shadow-2xs">
      <div className="flex items-start justify-between gap-2 mb-3">
        <div>
          <h4 className="text-sm font-semibold text-slate-900">{title}</h4>
          <p className="text-xs text-slate-500">
            Medallist median:{" "}
            <span className="font-mono-num font-medium text-slate-800">
              {medMedian !== null ? `${medMedian} ${unit}` : "N/A"}
            </span>
          </p>
        </div>
        <div className="text-right">
          <div className="text-xs font-medium text-amber-800 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-md font-mono-num">
            {pctMedallist !== null ? `${pctMedallist.toFixed(1)}th %ile (Med)` : "N/A"}
          </div>
          <div className="text-[11px] text-slate-500 font-mono-num mt-0.5">
            {pctAll !== null ? `${pctAll.toFixed(1)}th %ile (All)` : ""}
          </div>
        </div>
      </div>

      <div className="h-48 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 22, right: 14, left: -12, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
            <XAxis
              dataKey="x"
              type="number"
              domain={["dataMin", "dataMax"]}
              tick={{ fontSize: 11, fill: "#64748b" }}
              tickFormatter={(v) => `${Math.round(Number(v))}`}
            />
            <YAxis hide />
            <Tooltip
              formatter={(value: number, name: string) => [
                value.toFixed(4),
                name === "medallist_density" ? "Medallists" : "Non-medallists",
              ]}
              labelFormatter={(lbl) => `${lbl} ${unit}`}
            />
            <Area
              type="monotone"
              dataKey="non_medallist_density"
              stroke="#64748b"
              fill="#cbd5e1"
              fillOpacity={0.35}
              strokeWidth={1.75}
              isAnimationActive={false}
              name="non_medallist_density"
            />
            <Area
              type="monotone"
              dataKey="medallist_density"
              stroke="#b45309"
              fill="#f59e0b"
              fillOpacity={0.28}
              strokeWidth={2.2}
              isAnimationActive={false}
              name="medallist_density"
            />
            <ReferenceLine
              x={inputValue}
              stroke="#0f172a"
              strokeWidth={2}
              strokeDasharray="4 3"
              label={{
                value: `You: ${inputValue}`,
                position: "top",
                fill: "#0f172a",
                fontSize: 11,
                fontWeight: 600,
              }}
            />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};
