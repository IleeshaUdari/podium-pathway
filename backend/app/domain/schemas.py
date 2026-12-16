"""Strict Pydantic v2 data transfer objects (zero athlete PII)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class HealthResponse(BaseModel):
    status: Literal["ok"]
    app_version: str
    active_backend: Literal["sqlserver", "duckdb"]
    model_version: str
    dataset_scope: str
    staged_rows: int
    fact_result_rows: int
    deduplicated_profiles: int
    deduplicated_noc_medals: int
    provenance_note: str
    ethical_notice: str


class GamesOption(BaseModel):
    games_key: int
    games_name: str
    games_year: int
    season: Literal["Summer", "Winter"]
    host_city: str


class FilterOptionsResponse(BaseModel):
    seasons: list[Literal["Summer", "Winter"]]
    games: list[GamesOption]
    sports: list[str]
    sexes: list[Literal["F", "M"]]


class CohortQuantiles(BaseModel):
    sport: str
    sex: Literal["F", "M"]
    cohort_group: Literal["Medallist", "Non-medallist"]
    sample_size: int
    age_sample_size: int
    height_sample_size: int
    weight_sample_size: int
    age_completeness_pct: float
    height_completeness_pct: float
    weight_completeness_pct: float
    age_p25: float | None
    age_median: float | None
    age_p75: float | None
    height_p25: float | None
    height_median: float | None
    height_p75: float | None
    weight_p25: float | None
    weight_median: float | None
    weight_p75: float | None


class BenchmarkSummaryResponse(BaseModel):
    sport: str
    sex: Literal["F", "M"]
    cohorts: list[CohortQuantiles]
    reliability_tier: str
    is_low_sample_size: bool
    ethical_notice: str


class ProfileEvaluateRequest(BaseModel):
    sport: str = Field(min_length=2, max_length=100)
    sex: Literal["F", "M"]
    from_year: int = Field(default=1996, ge=1996, le=2016)
    to_year: int = Field(default=2016, ge=1996, le=2016)
    age: float = Field(ge=12.0, le=75.0)
    height_cm: float = Field(ge=120.0, le=235.0)
    weight_kg: float = Field(ge=28.0, le=225.0)

    @model_validator(mode="after")
    def validate_year_range(self) -> ProfileEvaluateRequest:
        if self.from_year > self.to_year:
            raise ValueError("from_year cannot exceed to_year")
        return self


class DistributionCurvePoint(BaseModel):
    x: float
    medallist_density: float
    non_medallist_density: float


class ScatterPoint(BaseModel):
    height_cm: float
    weight_kg: float
    age: float | None
    cohort_group: Literal["Medallist", "Non-medallist"]


class LocalAttribution(BaseModel):
    dimension: str
    input_value: float
    cohort_median: float
    likelihood_delta_pct_pts: float
    direction: Literal["favorable", "lower", "neutral"]


class MLScoreResult(BaseModel):
    model_version: str
    winning_family: str
    calibration_method: str
    calibrated_probability: float
    cohort_baseline_probability: float
    relative_likelihood_index: float
    bmi: float
    ponderal_index: float
    sport_sex_age_z: float
    sport_sex_height_z: float
    sport_sex_weight_z: float
    mahalanobis_distance: float
    medallist_proximity_score: float
    local_attributions: list[LocalAttribution]


class ProfileEvaluateResponse(BaseModel):
    sport: str
    sex: Literal["F", "M"]
    season: Literal["Summer", "Winter"]
    from_year: int
    to_year: int
    input_age: float
    input_height_cm: float
    input_weight_kg: float
    all_participant_n: int
    medallist_n: int
    all_height_completeness_pct: float | None
    all_weight_completeness_pct: float | None
    med_height_completeness_pct: float | None
    med_weight_completeness_pct: float | None
    age_pct_all: float | None
    age_pct_medallist: float | None
    height_pct_all: float | None
    height_pct_medallist: float | None
    weight_pct_all: float | None
    weight_pct_medallist: float | None
    med_age_p25: float | None
    med_age_median: float | None
    med_age_p75: float | None
    med_height_p25: float | None
    med_height_median: float | None
    med_height_p75: float | None
    med_weight_p25: float | None
    med_weight_median: float | None
    med_weight_p75: float | None
    all_age_p25: float | None
    all_age_median: float | None
    all_age_p75: float | None
    all_height_p25: float | None
    all_height_median: float | None
    all_height_p75: float | None
    all_weight_p25: float | None
    all_weight_median: float | None
    all_weight_p75: float | None
    is_low_sample_size: bool
    reliability_tier: str
    empty_result: bool
    empty_message: str | None = None
    age_distribution: list[DistributionCurvePoint]
    height_distribution: list[DistributionCurvePoint]
    weight_distribution: list[DistributionCurvePoint]
    scatter_sample: list[ScatterPoint]
    ml_assessment: MLScoreResult | None
    ethical_notice: str


class ParityRow(BaseModel):
    games_key: int
    games_name: str
    games_year: int
    season: Literal["Summer", "Winter"]
    sport: str
    women_entered: int
    men_entered: int
    total_entered: int
    distinct_women_athletes: int
    distinct_men_athletes: int
    women_share_pct: float
    women_events_open: int
    men_events_open: int
    total_events_held: int
    prev_games_women_share_pct: float | None
    share_change_pct_pts: float | None
    women_events_delta: int | None


class ParityTrendPoint(BaseModel):
    games_year: int
    games_name: str
    women_entered: int
    men_entered: int
    total_entered: int
    women_share_pct: float
    women_events_open: int
    men_events_open: int


class ParityStatementResponse(BaseModel):
    season: Literal["Summer", "Winter"]
    from_year: int
    to_year: int
    sport_filter: str | None
    row_count: int
    empty_message: str | None
    rows: list[ParityRow]
    games_summary_trend: list[ParityTrendPoint]
    statistical_trend: dict[str, Any]


class ParityEventRow(BaseModel):
    games_name: str
    games_year: int
    season: Literal["Summer", "Winter"]
    sport: str
    event_name: str
    event_gender_category: Literal["Women", "Men", "Mixed"]
    is_team_event: bool
    women_entered: int
    men_entered: int
    total_entered: int
    participating_nocs: int
    women_share_pct: float


class ParityDrillthroughResponse(BaseModel):
    season: Literal["Summer", "Winter"]
    games_year: int
    sport: str
    row_count: int
    empty_message: str | None
    events: list[ParityEventRow]


class ConcentrationRow(BaseModel):
    games_key: int
    games_name: str
    games_year: int
    season: Literal["Summer", "Winter"]
    host_city: str
    medal_scope: Literal["ALL", "GOLD"]
    distinct_participating_nocs: int
    distinct_medalling_nocs: int
    total_deduplicated_medals: int
    top5_medal_count: int
    top5_share_pct: float
    hhi_10000: float
    hhi_unit: float
    effective_medalling_nations: float
    noc_medal_conversion_pct: float
    first_time_window_medalling_nocs: int
    first_time_medallist_share_pct: float


class TopNocRow(BaseModel):
    noc_rank: int
    games_year: int
    games_name: str
    noc_code: str
    region_name: str
    gold_medals: int
    silver_medals: int
    bronze_medals: int
    total_medals: int
    medal_share_pct: float


class ConcentrationAuditResponse(BaseModel):
    season: Literal["Summer", "Winter"]
    medal_scope: Literal["ALL", "GOLD"]
    selected_games_year: int
    rows: list[ConcentrationRow]
    top_nocs: list[TopNocRow]
    openness_definition: dict[str, str]
    statistical_trend: dict[str, Any]
    team_dedup_rule: str


class DataQualityRuleRow(BaseModel):
    audit_id: int
    rule_code: str
    rule_category: str
    column_name: str
    scope_label: str
    rule_description: str
    affected_row_count: int
    scope_total_rows: int
    affected_pct: float
    action_taken: str


class MissingnessDecadeRow(BaseModel):
    sport: str
    decade_label: str
    decade_start_year: int
    in_analysis_scope: bool
    total_rows: int
    missing_age_pct: float
    missing_height_pct: float
    missing_weight_pct: float


class ColumnProfileRow(BaseModel):
    scope_label: str
    column_name: str
    data_type_expected: str
    total_rows: int
    null_count: int
    null_pct: float
    distinct_count: int
    min_value: str | None
    max_value: str | None


class QualityAuditResponse(BaseModel):
    warehouse_counts: dict[str, int]
    rules: list[DataQualityRuleRow]
    column_profiles: list[ColumnProfileRow]
    missingness_by_sport_decade: list[MissingnessDecadeRow]
    provenance_note: str
    team_dedup_rule: str
