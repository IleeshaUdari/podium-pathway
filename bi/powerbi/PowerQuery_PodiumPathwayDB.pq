// Power Query M Script: Connects Power BI Desktop directly to PodiumPathwayDB
// Server: (localdb)\MSSQLLocalDB | Database: PodiumPathwayDB
let
    Source = Sql.Database("(localdb)\MSSQLLocalDB", "PodiumPathwayDB"),
    FactResult = Source{[Schema="dw", Item="FactResult"]}[Data],
    DimAthlete = Source{[Schema="dw", Item="DimAthlete"]}[Data],
    DimEvent = Source{[Schema="dw", Item="DimEvent"]}[Data],
    DimGames = Source{[Schema="dw", Item="DimGames"]}[Data],
    DimNOC = Source{[Schema="dw", Item="DimNOC"]}[Data],
    vw_Profiles = Source{[Schema="dw", Item="vw_AthleteSportProfileDeduplicated"]}[Data],
    vw_Benchmarks = Source{[Schema="dw", Item="vw_BenchmarkMedallistVsNonMedallist"]}[Data],
    vw_TeamMedals = Source{[Schema="dw", Item="vw_TeamDeduplicatedMedals"]}[Data],
    vw_Completeness = Source{[Schema="dw", Item="vw_DataCompletenessBySportDecade"]}[Data],
    dq_Audit = Source{[Schema="dq", Item="DataQualityAudit"]}[Data]
in
    [
        FactResult = FactResult,
        DimAthlete = DimAthlete,
        DimEvent = DimEvent,
        DimGames = DimGames,
        DimNOC = DimNOC,
        vw_Profiles = vw_Profiles,
        vw_Benchmarks = vw_Benchmarks,
        vw_TeamMedals = vw_TeamMedals,
        vw_Completeness = vw_Completeness,
        dq_Audit = dq_Audit
    ]
