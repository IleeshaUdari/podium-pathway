"""Domain constants, governance disclosures, and analytical thresholds."""

from __future__ import annotations

DATASET_PROVENANCE_NOTE = (
    "Source: Randi Griffin (2018), Olympic history scraped from www.sports-reference.com "
    "(Figshare DOI: 10.6084/m9.figshare.6121274.v1). Scope: Atlanta 1996 to Rio 2016 "
    "(6 Summer, 5 Winter editions; 1994 Lillehammer precedes 1996). Third-party historical "
    "records may contain missing biometrics and transcription gaps."
)

ETHICAL_NON_EXCLUSION_NOTICE = (
    "Advisory Notice: Physical-profile benchmarks and ML relative-likelihood indices are "
    "strictly descriptive references. They must NOT be used as exclusionary thresholds or "
    "to screen athletes out of talent pathways. Athlete PII (names) is excluded from all "
    "analytical views and API responses."
)

TEAM_MEDAL_DEDUP_RULE = (
    "Events whose minimum winning NOC roster size >= 2 (IsTeamEvent = 1) are deduplicated "
    "to 1 NOC medal per (Games, Event, NOC, MedalType); individual ties (IsTeamEvent = 0) "
    "remain uncollapsed."
)

MIN_RELIABLE_SAMPLE = 30
MIN_CAUTION_SAMPLE = 15
