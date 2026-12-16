export type Season = "Summer" | "Winter";
export type Sex = "F" | "M";
export type MedalScope = "ALL" | "GOLD";

export interface HealthResponse {
  status: "ok";
  app_version: string;
  active_backend: "sqlserver" | "duckdb";
  model_version: string;
  dataset_scope: string;
  staged_rows: number;
  fact_result_rows: number;
  deduplicated_profiles: number;
  deduplicated_noc_medals: number;
  provenance_note: string;
  ethical_notice: string;
}

export interface GamesOption {
  games_key: number;
  games_name: string;
  games_year: number;
  season: Season;
  host_city: string;
}

export interface FilterOptionsResponse {
  seasons: Season[];
  games: GamesOption[];
  sports: string[];
  sexes: Sex[];
}

export interface ProfileEvaluateRequest {
  sport: string;
  sex: Sex;
  from_year: number;
  to_year: number;
  age: number;
  height_cm: number;
  weight_kg: number;
}

export interface DistributionCurvePoint {
  x: number;
  medallist_density: number;
  non_medallist_density: number;
}

export interface ScatterPoint {
  height_cm: number;
  weight_kg: number;
  age: number | null;
  cohort_group: "Medallist" | "Non-medallist";
}

export interface LocalAttribution {
  dimension: string;
  input_value: number;
  cohort_median: number;
  likelihood_delta_pct_pts: number;
  direction: "favorable" | "lower" | "neutral";
}

export interface MLScoreResult {
  model_version: string;
  winning_family: string;
  calibration_method: string;
  calibrated_probability: number;
  cohort_baseline_probability: number;
  relative_likelihood_index: number;
  bmi: number;
  ponderal_index: number;
  sport_sex_age_z: number;
  sport_sex_height_z: number;
  sport_sex_weight_z: number;
  mahalanobis_distance: number;
  medallist_proximity_score: number;
  local_attributions: LocalAttribution[];
}

export interface ProfileEvaluateResponse {
  sport: string;
  sex: Sex;
  season: Season;
  from_year: number;
  to_year: number;
  input_age: number;
  input_height_cm: number;
  input_weight_kg: number;
  all_participant_n: number;
  medallist_n: number;
  all_height_completeness_pct: number | null;
  all_weight_completeness_pct: number | null;
  med_height_completeness_pct: number | null;
  med_weight_completeness_pct: number | null;
  age_pct_all: number | null;
  age_pct_medallist: number | null;
  height_pct_all: number | null;
  height_pct_medallist: number | null;
  weight_pct_all: number | null;
  weight_pct_medallist: number | null;
  med_age_p25: number | null;
  med_age_median: number | null;
  med_age_p75: number | null;
  med_height_p25: number | null;
  med_height_median: number | null;
  med_height_p75: number | null;
  med_weight_p25: number | null;
  med_weight_median: number | null;
  med_weight_p75: number | null;
  all_age_p25: number | null;
  all_age_median: number | null;
  all_age_p75: number | null;
  all_height_p25: number | null;
  all_height_median: number | null;
  all_height_p75: number | null;
  all_weight_p25: number | null;
  all_weight_median: number | null;
  all_weight_p75: number | null;
  is_low_sample_size: boolean;
  reliability_tier: string;
  empty_result: boolean;
  empty_message: string | null;
  age_distribution: DistributionCurvePoint[];
  height_distribution: DistributionCurvePoint[];
  weight_distribution: DistributionCurvePoint[];
  scatter_sample: ScatterPoint[];
  ml_assessment: MLScoreResult | null;
  ethical_notice: string;
}

export interface MetricEffect {
  medallist_median: number;
  non_medallist_median: number;
  median_diff: number;
  cliffs_delta: number;
  cliffs_delta_ci95: [number, number];
  cohens_d: number;
  p_value: number;
  fdr_q_value: number;
  significant_fdr_05: boolean;
}

export interface CohortSeparation {
  sport: string;
  sex: Sex;
  medallist_n: number;
  non_medallist_n: number;
  completeness_pct: number;
  within_sport_cv_auc: number;
  max_abs_cliffs_delta: number;
  casi_score: number;
  metrics: {
    age: MetricEffect;
    height: MetricEffect;
    weight: MetricEffect;
    bmi: MetricEffect;
  };
}

export interface SportSeparationItem {
  sport: string;
  cohort_count: number;
  total_medallist_n: number;
  min_completeness_pct: number;
  mean_casi_score: number;
  mean_cv_auc: number;
  max_abs_cliffs_delta: number;
  cohorts: CohortSeparation[];
}

export interface SeparationReport {
  methodology: Record<string, string>;
  total_qualified_cohorts: number;
  total_qualified_sports: number;
  top3_high_separation_sports: SportSeparationItem[];
  top3_low_separation_sports: SportSeparationItem[];
  cohorts: CohortSeparation[];
  sports: SportSeparationItem[];
}

export interface ModelComparisonRow {
  model: string;
  cv_5fold: {
    roc_auc: number;
    pr_auc: number;
    brier_score: number;
    log_loss: number;
    ece: number;
    fold_roc_auc_std: number;
  };
  temporal_holdout: {
    roc_auc: number;
    pr_auc: number;
    brier_score: number;
    log_loss: number;
    ece: number;
  };
}

export interface ModelCardResponse {
  metrics: {
    model_version: string;
    winning_model: string;
    dataset: {
      total_profiles: number;
      unique_athletes: number;
      global_medallist_rate: number;
      train_1996_2012_rows: number;
      holdout_2014_2016_rows: number;
    };
    validation_protocol: {
      cv_strategy: string;
      temporal_holdout: string;
      calibration_selected: string;
    };
    winning_holdout_metrics: {
      roc_auc: number;
      pr_auc: number;
      brier_score: number;
      log_loss: number;
      ece: number;
    };
    model_comparison: ModelComparisonRow[];
    calibration_curve: { mean_predicted_prob: number; observed_medallist_rate: number }[];
    raw_input_permutation_importance: { feature: string; auc_drop_mean: number; auc_drop_std: number }[];
    engineered_permutation_importance: { feature: string; auc_drop_mean: number; auc_drop_std: number }[];
  };
  model_card_markdown: string;
}

export interface ParityRow {
  games_key: number;
  games_name: string;
  games_year: number;
  season: Season;
  sport: string;
  women_entered: number;
  men_entered: number;
  total_entered: number;
  distinct_women_athletes: number;
  distinct_men_athletes: number;
  women_share_pct: number;
  women_events_open: number;
  men_events_open: number;
  total_events_held: number;
  prev_games_women_share_pct: number | null;
  share_change_pct_pts: number | null;
  women_events_delta: number | null;
}

export interface ParityTrendPoint {
  games_year: number;
  games_name: string;
  women_entered: number;
  men_entered: number;
  total_entered: number;
  women_share_pct: number;
  women_events_open: number;
  men_events_open: number;
}

export interface ParityStatementResponse {
  season: Season;
  from_year: number;
  to_year: number;
  sport_filter: string | null;
  row_count: number;
  empty_message: string | null;
  rows: ParityRow[];
  games_summary_trend: ParityTrendPoint[];
  statistical_trend: Record<string, unknown>;
}

export interface ParityEventRow {
  games_name: string;
  games_year: number;
  season: Season;
  sport: string;
  event_name: string;
  event_gender_category: "Women" | "Men" | "Mixed";
  is_team_event: boolean;
  women_entered: number;
  men_entered: number;
  total_entered: number;
  participating_nocs: number;
  women_share_pct: number;
}

export interface ParityDrillthroughResponse {
  season: Season;
  games_year: number;
  sport: string;
  row_count: number;
  empty_message: string | null;
  events: ParityEventRow[];
}

export interface ConcentrationRow {
  games_key: number;
  games_name: string;
  games_year: number;
  season: Season;
  host_city: string;
  medal_scope: MedalScope;
  distinct_participating_nocs: number;
  distinct_medalling_nocs: number;
  total_deduplicated_medals: number;
  top5_medal_count: number;
  top5_share_pct: number;
  hhi_10000: number;
  hhi_unit: number;
  effective_medalling_nations: number;
  noc_medal_conversion_pct: number;
  first_time_window_medalling_nocs: number;
  first_time_medallist_share_pct: number;
}

export interface TopNocRow {
  noc_rank: number;
  games_year: number;
  games_name: string;
  noc_code: string;
  region_name: string;
  gold_medals: number;
  silver_medals: number;
  bronze_medals: number;
  total_medals: number;
  medal_share_pct: number;
}

export interface ConcentrationAuditResponse {
  season: Season;
  medal_scope: MedalScope;
  selected_games_year: number;
  rows: ConcentrationRow[];
  top_nocs: TopNocRow[];
  openness_definition: Record<string, string>;
  statistical_trend: Record<string, unknown>;
  team_dedup_rule: string;
}

export interface QualityAuditResponse {
  warehouse_counts: Record<string, number>;
  rules: {
    audit_id: number;
    rule_code: string;
    rule_category: string;
    column_name: string;
    scope_label: string;
    rule_description: string;
    affected_row_count: number;
    scope_total_rows: number;
    affected_pct: number;
    action_taken: string;
  }[];
  column_profiles: {
    scope_label: string;
    column_name: string;
    data_type_expected: string;
    total_rows: number;
    null_count: number;
    null_pct: number;
    distinct_count: number;
    min_value: string | null;
    max_value: string | null;
  }[];
  missingness_by_sport_decade: {
    sport: string;
    decade_label: string;
    decade_start_year: number;
    in_analysis_scope: boolean;
    total_rows: number;
    missing_age_pct: number;
    missing_height_pct: number;
    missing_weight_pct: number;
  }[];
  provenance_note: string;
  team_dedup_rule: string;
}
