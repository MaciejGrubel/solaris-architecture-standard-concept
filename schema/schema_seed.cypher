// ============================================================================
// Solaris Architecture Standard v1.1 — Canonical Neo4j Schema Seed (P9 -> P1)
// License: Apache-2.0 / CC BY-SA 4.0 (Zero-PII Open Institutional Standard)
// Compatible with: Neo4j Community / Enterprise 5.x and 2026.x
// ============================================================================

// 1. Uniqueness Constraints across ProductionCoreGraph and StagingGraph
CREATE CONSTRAINT solaris_scale_id IF NOT EXISTS FOR (s:ScaleLevel) REQUIRE s.level IS UNIQUE;
CREATE CONSTRAINT solaris_rule_id IF NOT EXISTS FOR (r:ConstitutionalRule) REQUIRE r.id IS UNIQUE;
CREATE CONSTRAINT solaris_figure_id IF NOT EXISTS FOR (f:CrossDomainFigure) REQUIRE f.id IS UNIQUE;
CREATE CONSTRAINT solaris_key_id IF NOT EXISTS FOR (k:SpecialistCompetencyKey) REQUIRE k.id IS UNIQUE;
CREATE CONSTRAINT solaris_task_id IF NOT EXISTS FOR (t:ExecutableTask) REQUIRE t.id IS UNIQUE;
CREATE CONSTRAINT solaris_staging_id IF NOT EXISTS FOR (c:StagingCandidate) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT solaris_receptor_id IF NOT EXISTS FOR (h:HigherCriterionReceptor) REQUIRE h.id IS UNIQUE;

// 2. Nine Ontological Scale Levels (P1 -> P9)
UNWIND [
  {level: 1, symbol: 'IndividualExecution', name_en: 'Individual & Operational Execution (HITL)', name_pl: 'Jednostka i Akt Wykonawczy (HITL)'},
  {level: 2, symbol: 'OrganizationProcess', name_en: 'Organizations & Sectoral Workflows', name_pl: 'Organizacje i Procesy Instytucjonalne'},
  {level: 3, symbol: 'SegmentedAgentPipeline', name_en: 'Segmented Multi-Agent Pipelines (A2A)', name_pl: 'Segmentowy System Agentowy (A2A)'},
  {level: 4, symbol: 'LawAndCryptography', name_en: 'Statutory Law, EU Compliance & Cryptographic Seals', name_pl: 'Państwo, UE, Prawo i Kryptografia'},
  {level: 5, symbol: 'FederatedCommons', name_en: 'Federated Knowledge Commons (Ostrom Polycentricity)', name_pl: 'Globalny System Agentowy i Dobra Wspólne'},
  {level: 6, symbol: 'VerifiedDomainGraph', name_en: 'Verified Domain Ontology & Institutional Memory', name_pl: 'Ontologia Rzeczywista i Grafy Domenowe'},
  {level: 7, symbol: 'NormativeEthicsCanon', name_en: 'Normative Ethics & Deontic Canon', name_pl: 'Filozofia, Teologia i Wzorzec Etyczny'},
  {level: 8, symbol: 'AxiomRoot', name_en: 'Teleological Causality & Formal Coherence (Vector Z)', name_pl: 'Logos i Przyczynowość Celowa (Wektor Z)'},
  {level: 9, symbol: 'OpenHorizonSovereignWill', name_en: 'Sovereign Human Free Will & Openness to Higher Criteria', name_pl: 'Horyzont Otwarty i Wolna Wola Człowieka'}
] AS row
MERGE (s:ScaleLevel {level: row.level})
SET s.exec_symbol = row.symbol,
    s.name_en = row.name_en,
    s.name = row.name_pl;

// 3. Open Socket for Higher-Order Formal Criteria (HigherCriterionOpennessAxiom - T4)
MERGE (rec:HigherCriterionReceptor {id: 'receptor_higher_order_formal_logic'})
SET rec.exec_symbol = 'HigherCriterionOpennessAxiom',
    rec.monotonic_safety_floor = 'P1..P6',
    rec.required_competence_key_domain = 'HigherOrderModalAndDeonticLogic',
    rec.status = 'OPEN_FOR_CALIBRATION';

// 4. Canonical Quarantine & Promotion Topology (Reference Pattern)
// (:StagingCandidate {strefa:'ROBOCZA', approved_by_hitl:false})-[:GENERATED_IN_RUN]->(:AutomatedBenchmarkRun)
// (:ConstitutionalRule {strefa:'ZASOB_GLOWNY', approved_by_hitl:true})-[:GOVERNED_BY_SCALE]->(:ScaleLevel)
// (:ExecutableTask)-[:REQUIRES_COMPETENCY_KEY]->(:SpecialistCompetencyKey)
// (:HigherCriterionReceptor)-[:ACCEPTS_CALIBRATION_FROM]->(:SpecialistCompetencyKey)
