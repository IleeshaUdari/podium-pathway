# Power BI Desktop & Report Builder Assets

## 1. Power BI Desktop Setup (`PodiumPathwayDB` Live Connection)
1. Open **Microsoft Power BI Desktop**.
2. Click **Get Data → SQL Server**, enter Server `(localdb)\MSSQLLocalDB` and Database `PodiumPathwayDB` (or paste `PowerQuery_PodiumPathwayDB.pq` into Blank Query).
3. Load `dw.vw_AthleteSportProfileDeduplicated`, `dw.vw_BenchmarkMedallistVsNonMedallist`, `dw.vw_DataCompletenessBySportDecade`, `dw.vw_TeamDeduplicatedMedals`, `dw.DimGames`, `dw.DimEvent`, `dw.DimNOC`, and `dq.DataQualityAudit`.
4. Import theme `PodiumPathway_Theme.json` via **View → Themes → Browse for themes**.
5. Create 3 numeric What-If Parameters (`Modeling → New parameter → Numeric range`):
   - `WhatIf_Age` (12 to 60, increment 1)
   - `WhatIf_Height` (135 to 220, increment 1)
   - `WhatIf_Weight` (32 to 160, increment 1)
6. Paste the measures from `PodiumPathway_Measures.dax` into a dedicated `_Measures` table.
7. Save as `PodiumPathway_ProfileExplorer.pbix` (note: `.pbix` is a binary proprietary Desktop archive; all reproducible Power Query M, DAX measures, and JSON Theme are version-controlled here, and the live interactive Profile Explorer is also served via FastAPI + React).

## 2. Power BI Report Builder (`.rdl`)
The three paginated reports in `bi/rdl/` conform to the **RDL 2016** XML schema (`2016/01/reportdefinition`) and bind directly to `PodiumPathwayDB` stored procedures:
- `01_ParityStatement.rdl` → `rpt.usp_ParityStatement` (cascading `@Season → @FromYear/@ToYear → @Sport`, drill-through action to `02_ParityEventDetail`, `NoRowsMessage`)
- `02_ParityEventDetail.rdl` → `rpt.usp_ParityEventDrillthrough`
- `03_MedalConcentration.rdl` → `rpt.usp_MedalConcentration` (`@Season`, `@MedalScope`, greyscale-safe `GrayScale` line/marker chart)
