"""Service layer for Task 2 Gender Parity Statement & Event Drill-Through."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from backend.app.domain.schemas import (
    ParityDrillthroughResponse,
    ParityEventRow,
    ParityRow,
    ParityStatementResponse,
    ParityTrendPoint,
)
from backend.app.repositories.base import AnalyticsRepository
from ml.config import TASK2_TRENDS_PATH


@lru_cache(maxsize=1)
def _load_task2_trends() -> dict[str, Any]:
    return json.loads(TASK2_TRENDS_PATH.read_text(encoding="utf-8"))


class ParityService:
    def __init__(self, repo: AnalyticsRepository) -> None:
        self._repo = repo

    def get_statement(
        self,
        season: str,
        from_year: int,
        to_year: int,
        sport: str | None = None,
    ) -> ParityStatementResponse:
        raw_rows = self._repo.get_parity_statement(season, from_year, to_year, sport)
        rows: list[ParityRow] = []
        trend_agg: dict[int, dict[str, Any]] = {}

        for r in raw_rows:
            yr = int(r["GamesYear"])
            w_cnt = int(r["WomenEntered"])
            m_cnt = int(r["MenEntered"])
            tot = int(r["TotalEntered"])
            w_ev = int(r["WomenEventsOpen"])
            m_ev = int(r["MenEventsOpen"])
            rows.append(
                ParityRow(
                    games_key=int(r["GamesKey"]),
                    games_name=str(r["GamesName"]),
                    games_year=yr,
                    season=r["Season"],
                    sport=str(r["Sport"]),
                    women_entered=w_cnt,
                    men_entered=m_cnt,
                    total_entered=tot,
                    distinct_women_athletes=int(r["DistinctWomenAthletes"]),
                    distinct_men_athletes=int(r["DistinctMenAthletes"]),
                    women_share_pct=float(r["WomenSharePct"]),
                    women_events_open=w_ev,
                    men_events_open=m_ev,
                    total_events_held=int(r["TotalEventsHeld"]),
                    prev_games_women_share_pct=(
                        float(r["PrevGamesWomenSharePct"])
                        if r["PrevGamesWomenSharePct"] is not None
                        else None
                    ),
                    share_change_pct_pts=(
                        float(r["ShareChangePctPts"])
                        if r["ShareChangePctPts"] is not None
                        else None
                    ),
                    women_events_delta=(
                        int(r["WomenEventsDelta"])
                        if r["WomenEventsDelta"] is not None
                        else None
                    ),
                )
            )
            bucket = trend_agg.setdefault(
                yr,
                {
                    "games_year": yr,
                    "games_name": str(r["GamesName"]),
                    "women_entered": 0,
                    "men_entered": 0,
                    "total_entered": 0,
                    "women_events_open": 0,
                    "men_events_open": 0,
                },
            )
            bucket["women_entered"] += w_cnt
            bucket["men_entered"] += m_cnt
            bucket["total_entered"] += tot
            bucket["women_events_open"] += w_ev
            bucket["men_events_open"] += m_ev

        trend_points = [
            ParityTrendPoint(
                games_year=b["games_year"],
                games_name=b["games_name"],
                women_entered=b["women_entered"],
                men_entered=b["men_entered"],
                total_entered=b["total_entered"],
                women_share_pct=round(
                    100.0 * b["women_entered"] / max(b["total_entered"], 1), 2
                ),
                women_events_open=b["women_events_open"],
                men_events_open=b["men_events_open"],
            )
            for b in sorted(trend_agg.values(), key=lambda x: x["games_year"])
        ]

        empty_msg = None
        if not rows:
            empty_msg = (
                f"No parity records matched Season='{season}', Years={from_year}-{to_year}"
                + (f", Sport='{sport}'" if sport and sport != "All" else "")
                + ". Verify that the selected sport belongs to this Olympic season and year range."
            )

        all_trends = _load_task2_trends()
        return ParityStatementResponse(
            season=season,  # type: ignore[arg-type]
            from_year=from_year,
            to_year=to_year,
            sport_filter=sport,
            row_count=len(rows),
            empty_message=empty_msg,
            rows=rows,
            games_summary_trend=trend_points,
            statistical_trend=all_trends["parity"].get(season, {}),
        )

    def get_drillthrough(
        self,
        season: str,
        games_year: int,
        sport: str,
    ) -> ParityDrillthroughResponse:
        raw = self._repo.get_parity_drillthrough(season, games_year, sport)
        events = [
            ParityEventRow(
                games_name=str(r["GamesName"]),
                games_year=int(r["GamesYear"]),
                season=r["Season"],
                sport=str(r["Sport"]),
                event_name=str(r["EventName"]),
                event_gender_category=r["EventGenderCategory"],
                is_team_event=bool(r["IsTeamEvent"]),
                women_entered=int(r["WomenEntered"]),
                men_entered=int(r["MenEntered"]),
                total_entered=int(r["TotalEntered"]),
                participating_nocs=int(r["ParticipatingNOCs"]),
                women_share_pct=float(r["WomenSharePct"]),
            )
            for r in raw
        ]
        empty_msg = None
        if not events:
            empty_msg = f"No event records found for {sport} in {games_year} {season}."
        return ParityDrillthroughResponse(
            season=season,  # type: ignore[arg-type]
            games_year=games_year,
            sport=sport,
            row_count=len(events),
            empty_message=empty_msg,
            events=events,
        )
