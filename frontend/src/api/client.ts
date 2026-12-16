import type {
  ConcentrationAuditResponse,
  FilterOptionsResponse,
  HealthResponse,
  MedalScope,
  ModelCardResponse,
  ParityDrillthroughResponse,
  ParityStatementResponse,
  ProfileEvaluateRequest,
  ProfileEvaluateResponse,
  QualityAuditResponse,
  Season,
  SeparationReport,
} from "../types/api";

const BASE = "/api/v1";

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${url}`, {
    headers: { "Content-Type": "application/json" },
    ...init,
  });
  if (!res.ok) {
    const errBody = await res.text();
    throw new Error(`API ${res.status}: ${errBody}`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  health: () => fetchJson<HealthResponse>("/health"),

  filters: (params?: { season?: string; from_year?: number; to_year?: number }) => {
    const sp = new URLSearchParams();
    if (params?.season) sp.set("season", params.season);
    if (params?.from_year) sp.set("from_year", String(params.from_year));
    if (params?.to_year) sp.set("to_year", String(params.to_year));
    const q = sp.toString();
    return fetchJson<FilterOptionsResponse>(`/filters${q ? `?${q}` : ""}`);
  },

  evaluateBenchmark: (payload: ProfileEvaluateRequest) =>
    fetchJson<ProfileEvaluateResponse>("/benchmarks/evaluate", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  separation: () => fetchJson<SeparationReport>("/benchmarks/separation"),

  modelCard: () => fetchJson<ModelCardResponse>("/ml/model-card"),

  parityStatement: (params: {
    season: Season;
    from_year: number;
    to_year: number;
    sport?: string;
  }) => {
    const sp = new URLSearchParams({
      season: params.season,
      from_year: String(params.from_year),
      to_year: String(params.to_year),
    });
    if (params.sport && params.sport !== "All") sp.set("sport", params.sport);
    return fetchJson<ParityStatementResponse>(`/parity/statement?${sp.toString()}`);
  },

  parityDrillthrough: (params: { season: Season; games_year: number; sport: string }) => {
    const sp = new URLSearchParams({
      season: params.season,
      games_year: String(params.games_year),
      sport: params.sport,
    });
    return fetchJson<ParityDrillthroughResponse>(`/parity/drillthrough?${sp.toString()}`);
  },

  concentrationAudit: (params: {
    season: Season;
    medal_scope: MedalScope;
    games_year?: number;
  }) => {
    const sp = new URLSearchParams({
      season: params.season,
      medal_scope: params.medal_scope,
    });
    if (params.games_year) sp.set("games_year", String(params.games_year));
    return fetchJson<ConcentrationAuditResponse>(`/concentration/audit?${sp.toString()}`);
  },

  qualityAudit: () => fetchJson<QualityAuditResponse>("/quality/audit"),
};
