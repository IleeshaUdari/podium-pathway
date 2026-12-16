import React from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  Award,
  BarChart3,
  Database,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../api/client";

const NAV_ITEMS = [
  { to: "/", label: "Executive Brief", sub: "NOC Decision Summary", icon: Activity },
  { to: "/benchmark", label: "Profile Explorer", sub: "Quantiles & ML Scorer", icon: SlidersHorizontal },
  { to: "/separation", label: "Physical Separation", sub: "Effect Sizes & CASI", icon: BarChart3 },
  { to: "/parity", label: "Gender Parity", sub: "Entry Share & Drill-Through", icon: Scale },
  { to: "/concentration", label: "Medal Concentration", sub: "HHI, Top-5 & Openness", icon: Award },
  { to: "/quality", label: "Data Quality & Lineage", sub: "Star Schema & Rules", icon: Database },
];

export const Layout: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.health,
    staleTime: 60_000,
  });

  return (
    <div className="min-h-screen flex bg-slate-50 text-slate-900">
      <aside className="w-68 shrink-0 bg-white border-r border-slate-200 flex flex-col justify-between sticky top-0 h-screen">
        <div>
          <div className="px-6 py-5 border-b border-slate-200">
            <div className="flex items-center gap-2.5">
              <div className="h-8 w-8 rounded-lg bg-slate-900 text-amber-400 flex items-center justify-center font-bold text-sm tracking-tight">
                PP
              </div>
              <div>
                <h1 className="font-editorial text-lg font-semibold leading-tight text-slate-900">
                  Podium Pathway
                </h1>
                <p className="text-[11px] uppercase tracking-wider text-slate-500 font-medium">
                  NOC Performance Intelligence
                </p>
              </div>
            </div>
          </div>

          <nav className="p-3 space-y-1">
            {NAV_ITEMS.map(({ to, label, sub, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/"}
                className={({ isActive }) =>
                  `flex items-start gap-3 px-3.5 py-2.5 rounded-lg transition-colors ${
                    isActive
                      ? "bg-slate-900 text-white shadow-xs"
                      : "text-slate-700 hover:bg-slate-100"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={`h-4 w-4 mt-0.5 shrink-0 ${
                        isActive ? "text-amber-400" : "text-slate-400"
                      }`}
                    />
                    <div>
                      <div className="text-sm font-medium leading-snug">{label}</div>
                      <div
                        className={`text-[11px] leading-tight ${
                          isActive ? "text-slate-300" : "text-slate-500"
                        }`}
                      >
                        {sub}
                      </div>
                    </div>
                  </>
                )}
              </NavLink>
            ))}
          </nav>
        </div>

        <div className="p-4 border-t border-slate-200 bg-slate-50/70 space-y-2.5">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-500 font-medium">Engine</span>
            <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200 font-medium">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              {health?.active_backend === "sqlserver" ? "SQL Server" : "DuckDB Mirror"}
            </span>
          </div>
          <div className="text-[11px] text-slate-500 leading-relaxed">
            <div className="font-medium text-slate-700">Scope: 1996 – 2016</div>
            <div>
              {health
                ? `${health.fact_result_rows.toLocaleString()} entries · ${health.deduplicated_noc_medals.toLocaleString()} NOC medals`
                : "Connecting to warehouse..."}
            </div>
          </div>
          <div className="flex items-center gap-1.5 text-[11px] text-teal-800 bg-teal-50 border border-teal-200 rounded-md px-2.5 py-1.5">
            <ShieldCheck className="h-3.5 w-3.5 shrink-0 text-teal-700" />
            <span>PII-Free · Non-Exclusionary</span>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0">
        <div className="max-w-7xl mx-auto px-6 py-7 lg:px-10">{children}</div>
      </main>
    </div>
  );
};
