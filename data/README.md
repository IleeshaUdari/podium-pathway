# Dataset Provenance, Schema & Ethics

## Source & Citation
- **Title:** Olympic history: longitudinal data scraped from www.sports-reference.com
- **Author:** Randi Griffin (2018)
- **Repository:** Figshare Dataset DOI [`10.6084/m9.figshare.6121274.v1`](https://doi.org/10.6084/m9.figshare.6121274.v1)
- **Direct Download Endpoint:** `https://ndownloader.figshare.com/files/11693840` (`athlete_events.csv`, 41,500,688 bytes)
- **NOC Mapping Companion:** `noc_regions.csv` from [rgriff23/Olympic_history](https://github.com/rgriff23/Olympic_history)

## Licence & Third-Party Limitations
- Figshare metadata lists `license: null` (publicly archived research dataset compiled from third-party historical records on `www.sports-reference.com`, scraped May 2018).
- Because the records were scraped from a third-party sports reference website, historical coverage contains gaps (notably missing height/weight in earlier eras and certain events) and potential transcription discrepancies. All missingness and implausible biometrics are explicitly audited in `dq.DataQualityAudit`.

## Assignment Scope
- **Staging (`stg.RawAthleteEvents`):** Loads all 271,116 historical rows (Athens 1896 – Rio 2016).
- **Analytical Star Schema (`dw.*`):** Filtered to **Atlanta 1996 to Rio 2016** (`Year BETWEEN 1996 AND 2016`), retaining out-of-scope rows in staging only.

## Privacy & Ethical Governance
- `Name` in `athlete_events.csv` represents personal data about real athletes. **Athlete names are never promoted into `dw` analytical tables, API responses, ML features, UI views, or PDF reports.** All reporting is aggregated to `(Sport, Sex)`, `(Games, Sport)`, or `(Games, NOC)`.
- Physical profile benchmarks and ML relative-likelihood scores are strictly descriptive and **must never be used as exclusion criteria** for athlete selection.
