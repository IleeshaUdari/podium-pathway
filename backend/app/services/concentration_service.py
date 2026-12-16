"""Service layer for Task 2 Medal Concentration & Openness Audit."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from backend.app.domain.constants import TEAM_MEDAL_DEDUP_RULE
from backend.app.domain.schemas import (
    ConcentrationAuditResponse,
    ConcentrationRow,
    TopNocRow,
)
from backend.app.repositories.base import AnalyticsRepository
from ml.config import TASK2_TRENDS_PATH


@lru_cache(maxsize=1)
def _load_trends() -> dict[str, Any]:
    return json.loads(TASK2_TRENDS_PATH.read_text(encoding="utf-8"))


class ConcentrationService:
    def __init__(self, repo: AnalyticsRepository) -> None:
        self._repo = repo

    def get_audit(
        self,
        season: str,
        medal_scope: str,
        selected_games_year: int | None = None,
    ) -> ConcentrationAuditResponse:
        raw_rows = self._repo.get_medal_concentration(season, medal_scope)
        rows = [
            ConcentrationRow(
                games_key=int(r["GamesKey"]),
                games_name=str(r["GamesName"]),
                games_year=int(r["GamesYear"]),
                season=r["Season"],
                host_city=str(r["HostCity"]),
                medal_scope=r["MedalScope"],
                distinct_participating_nocs=int(r["DistinctParticipatingNOCs"]),
                distinct_medalling_nocs=int(r["DistinctMedallingNOCs"]),
                total_deduplicated_medals=int(r["TotalDeduplicatedMedals"]),
                top5_medal_count=int(r["Top5MedalCount"]),
                top5_share_pct=float(r["Top5SharePct"]),
                hhi_10000=float(r["HHI_10000"]),
                hhi_unit=float(r["HHI_Unit"]),
                effective_medalling_nations=float(r["EffectiveMedallingNations"]),
                noc_medal_conversion_pct=float(r["NOCMedalConversionPct"]),
                first_time_window_medalling_nocs=int(r["FirstTimeWindowMedallingNOCs"]),
                first_time_medallist_share_pct=float(r["FirstTimeMedallistSharePct"]),
            )
            for r in raw_rows
        ]
        default_year = rows[-1].games_year if rows else (2016 if season == "Summer" else 2014)
        chosen_year = selected_games_year or default_year
        if rows and chosen_year not in {r.games_year for r in rows}:
            chosen_year = default_year

        raw_nocs = self._repo.get_top_noc_hierarchy(season, chosen_year, medal_scope, top_n=12)
        top_nocs = [
            TopNocRow(
                noc_rank=int(n["NocRank"]),
                games_year=int(n["GamesYear"]),
                games_name=str(n["GamesName"]),
                noc_code=str(n["NOCCode"]),
                region_name=str(n["RegionName"]),
                gold_medals=int(n["GoldMedals"]),
                silver_medals=int(n["SilverMedals"]),
                bronze_medals=int(n["BronzeMedals"]),
                total_medals=int(n["TotalMedals"]),
                medal_share_pct=float(n["MedalSharePct"]),
            )
            for n in raw_nocs
        ]

        trends = _load_trends()
        return ConcentrationAuditResponse(
            season=season,  # type: ignore[arg-type]
            medal_scope=medal_scope,  # type: ignore[arg-type]
            selected_games_year=chosen_year,
            rows=rows,
            top_nocs=top_nocs,
            openness_definition={
                "primary_metric": "NOC Medal Conversion Rate (%) = DistinctMedallingNOCs / DistinctParticipatingNOCs * 100",
                "secondary_metric": "Effective Number of Medalling Nations = 1 / HHI_unit, plus First-Time-in-Window Medalling NOCs",
                "justification": "Normalizes podium breadth against total participating delegations so rising NOC counts do not masquerade as broader podium access.",
                "weakness": "Does not weight by delegation size or distinguish 1-bronze breakthroughs from broad multi-sport competitiveness.",
            },
            statistical_trend=trends["concentration"].get(f"{season}_{medal_scope}", {}),
            team_dedup_rule=TEAM_MEDAL_DEDUP_RULE,
        )
