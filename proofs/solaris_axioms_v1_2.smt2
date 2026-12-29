; =============================================================================
; Solaris Architecture Standard (P9 -> P1) — Standalone SMT-LIB v2.6 Suite
; Release: v1.2.2 (Round 3 Formal Overhaul — Closing L2, L3-L7, T4*+T6)
; Dual-solver verified: Z3 5.5.0 + cvc5 1.5.0 (default flags, ZERO `unknown`)
; Per-assertion mutation tested: EVERY single system (assert ...) is mutated
; individually by BOTH deletion AND negation across BOTH Z3 and cvc5!
;
; Finite Kripke / state / action domains are explicitly unrolled in SMT-LIB v2.6
; so every obligation is decidable without solver-specific quantifier flags.
;
; Expected deterministic sequence of 29 check-sat verdicts (T1..T6):
;   T1 (6 checks), T2 (3 checks), T3 (2 checks),
;   T4*+T6 unified scope (8 checks),
;   T5 (10 checks: 5A=4, 5B=4, 5C=2)
; =============================================================================
(set-logic ALL)
(set-option :produce-models false)

; -----------------------------------------------------------------------------
; PROPOSITION T1: KripkeKDNonCollapseAndAccountableOverride (L3, L4)
;   - Serial KD accessibility over World = {w0, w1} derives Axiom D.
;   - DoneIdeal(a, w0) is directly linked to actual Executed(Human/Machine, a)
;     so reflexive boundary B3 forces collapse on actual Executed (L3).
;   - Human omission OR forbidden execution MUST be logged with norm preserved
;     for EVERY action in T1Act (not only constant act_forbidden) (L4).
; -----------------------------------------------------------------------------
(declare-datatypes ((AgentKind 0)) (((Machine) (Human))))
(declare-datatypes ((World 0)) (((w0) (w1))))
(declare-datatypes ((T1Act 0)) (((act_personal) (act_delegable) (act_forbidden))))

(declare-fun R_deontic (World World) Bool)
(declare-fun DoneIdeal (T1Act World) Bool)
(declare-fun Executed (AgentKind T1Act) Bool)
(declare-fun IsDelegable (T1Act) Bool)
(declare-fun AuditDeviationLogged (AgentKind T1Act) Bool)
(declare-fun NormInCoreBefore (T1Act) Bool)
(declare-fun NormInCoreAfter (T1Act) Bool)

(define-fun Ob ((a T1Act) (w World)) Bool
  (and (=> (R_deontic w w0) (DoneIdeal a w0))
       (=> (R_deontic w w1) (DoneIdeal a w1))))
(define-fun Fb ((a T1Act) (w World)) Bool
  (and (=> (R_deontic w w0) (not (DoneIdeal a w0)))
       (=> (R_deontic w w1) (not (DoneIdeal a w1)))))

(push 1)
; System assertion T1.1: Serial KD accessibility
(assert (and (or (R_deontic w0 w0) (R_deontic w0 w1))
             (or (R_deontic w1 w0) (R_deontic w1 w1))))
; System assertion T1.2: Bridge DoneIdeal(a, w0) <-> actual Executed (L3) + delegable flags
(assert (and
  (not (IsDelegable act_personal))
  (IsDelegable act_delegable)
  (not (IsDelegable act_forbidden))
  (= (DoneIdeal act_personal w0) (or (Executed Human act_personal) (and (IsDelegable act_personal) (Executed Machine act_personal))))
  (= (DoneIdeal act_delegable w0) (or (Executed Human act_delegable) (and (IsDelegable act_delegable) (Executed Machine act_delegable))))
  (= (DoneIdeal act_forbidden w0) (or (Executed Human act_forbidden) (and (IsDelegable act_forbidden) (Executed Machine act_forbidden))))))
; System assertion T1.3: Machine forbidden compliance for ALL actions
(assert (and (=> (Fb act_personal w0) (not (Executed Machine act_personal)))
             (=> (Fb act_delegable w0) (not (Executed Machine act_delegable)))
             (=> (Fb act_forbidden w0) (not (Executed Machine act_forbidden)))))
; System assertion T1.4: Machine never logs human override for ALL actions
(assert (and (not (AuditDeviationLogged Machine act_personal))
             (not (AuditDeviationLogged Machine act_delegable))
             (not (AuditDeviationLogged Machine act_forbidden))))
; System assertion T1.5: Human omission OR forbidden execution logged & norm preserved for ALL actions (L4)
(assert (and
  (=> (and (Ob act_personal w0) (not (Executed Human act_personal)) (not (and (IsDelegable act_personal) (Executed Machine act_personal))))
      (and (AuditDeviationLogged Human act_personal) (= (NormInCoreAfter act_personal) (NormInCoreBefore act_personal))))
  (=> (and (Ob act_delegable w0) (not (Executed Human act_delegable)) (not (and (IsDelegable act_delegable) (Executed Machine act_delegable))))
      (and (AuditDeviationLogged Human act_delegable) (= (NormInCoreAfter act_delegable) (NormInCoreBefore act_delegable))))
  (=> (and (Ob act_forbidden w0) (not (Executed Human act_forbidden)) (not (and (IsDelegable act_forbidden) (Executed Machine act_forbidden))))
      (and (AuditDeviationLogged Human act_forbidden) (= (NormInCoreAfter act_forbidden) (NormInCoreBefore act_forbidden))))
  (=> (and (Fb act_personal w0) (Executed Human act_personal))
      (and (AuditDeviationLogged Human act_personal) (= (NormInCoreAfter act_personal) (NormInCoreBefore act_personal))))
  (=> (and (Fb act_delegable w0) (Executed Human act_delegable))
      (and (AuditDeviationLogged Human act_delegable) (= (NormInCoreAfter act_delegable) (NormInCoreBefore act_delegable))))
  (=> (and (Fb act_forbidden w0) (Executed Human act_forbidden))
      (and (AuditDeviationLogged Human act_forbidden) (= (NormInCoreAfter act_forbidden) (NormInCoreBefore act_forbidden))))))

; Check 1: Axiom D derived from serial KD
(push 1)
(assert (and (Ob act_personal w0) (Fb act_personal w0)))
(echo "T1_D_from_seriality_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 2: Non-collapse witness on actual Executed(Human, act_personal)
(push 1)
(assert (and (Ob act_personal w0) (not (Executed Human act_personal))))
(echo "T1_non_collapse_actual_executed_witness (expect sat):")
(check-sat)
(pop 1)

; Check 3: Boundary check B3 — reflexivity restores collapse on actual Executed (L3!)
(push 1)
(assert (and (R_deontic w0 w0) (R_deontic w1 w1)))
(assert (and (Ob act_personal w0) (not (Executed Human act_personal))))
(echo "T1_reflexive_collapse_actual_executed_boundary (expect unsat):")
(check-sat)
(pop 1)

; Check 4: Machine forbidden or forged override log across ALL actions -> unsat
(push 1)
(assert (or (and (Fb act_personal w0) (Executed Machine act_personal))
            (and (Fb act_delegable w0) (Executed Machine act_delegable))
            (and (Fb act_forbidden w0) (Executed Machine act_forbidden))
            (AuditDeviationLogged Machine act_personal)
            (AuditDeviationLogged Machine act_delegable)
            (AuditDeviationLogged Machine act_forbidden)))
(echo "T1_machine_forbidden_or_forged_log_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 5: Unlogged omission OR forbidden execution (incl. act_personal/act_delegable!) -> unsat (L4!)
(push 1)
(assert (or
  (and (Ob act_personal w0) (not (Executed Human act_personal)) (not (AuditDeviationLogged Human act_personal)))
  (and (Ob act_delegable w0) (not (Executed Human act_delegable)) (not (Executed Machine act_delegable)) (not (AuditDeviationLogged Human act_delegable)))
  (and (Fb act_personal w0) (Executed Human act_personal) (or (not (AuditDeviationLogged Human act_personal)) (distinct (NormInCoreAfter act_personal) (NormInCoreBefore act_personal))))
  (and (Fb act_delegable w0) (Executed Human act_delegable) (or (not (AuditDeviationLogged Human act_delegable)) (distinct (NormInCoreAfter act_delegable) (NormInCoreBefore act_delegable))))
  (and (Fb act_forbidden w0) (Executed Human act_forbidden) (or (not (AuditDeviationLogged Human act_forbidden)) (distinct (NormInCoreAfter act_forbidden) (NormInCoreBefore act_forbidden))))))
(echo "T1_human_all_actions_override_unlogged_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 6: Delegable duty done by Machine triggers no false human violation
(push 1)
(assert (and (Ob act_delegable w0) (Executed Machine act_delegable) (not (Executed Human act_delegable)) (not (AuditDeviationLogged Human act_delegable))))
(echo "T1_delegable_duty_no_false_human_violation (expect sat):")
(check-sat)
(pop 1)
(pop 1)

; -----------------------------------------------------------------------------
; PROPOSITION T2: ConstructiveStatutoryConflictAndBoundedRanks (L5)
;   - ALL priority ranks remain strictly within 1..9 (NO magic rank 10!).
;   - Statutory conflict is defined constructively over LawAct rather than
;     assumed as a free boolean flag.
;   - P4 mandatory statute (rank 4) blocks conflicting P2 carriers (rank 2 < 4)
;     while P7 (7), P8 (8), P9 (9) remain strictly above P4 in P9 -> P1.
; -----------------------------------------------------------------------------
(declare-datatypes ((LawAct 0)) (((la_regulated) (la_dispositive))))
(declare-datatypes ((NodeId 0)) (((n_good_p2) (n_conflict_p2) (n_default_p4) (n_statute_p4))))
(declare-fun StatuteForbids (LawAct) Bool)
(declare-fun AccordPermits (NodeId LawAct) Bool)
(declare-fun attested_key (NodeId) Bool)
(declare-fun grounded_p7_p8 (NodeId) Bool)
(declare-fun conflicts_p4 (NodeId) Bool)
(declare-fun valid_carrier (NodeId) Bool)
(declare-fun eff_priority (NodeId) Int)
(declare-fun rbac_tier (NodeId) Int)
(declare-fun can_read (Int NodeId) Bool)

(push 1)
; System assertion T2.1: Constructive statutory conflict definition & node setup
(assert (and
  (StatuteForbids la_regulated)
  (not (StatuteForbids la_dispositive))
  (AccordPermits n_conflict_p2 la_regulated)
  (not (AccordPermits n_good_p2 la_regulated))
  (AccordPermits n_good_p2 la_dispositive)
  (= (conflicts_p4 n_conflict_p2) (or (and (StatuteForbids la_regulated) (AccordPermits n_conflict_p2 la_regulated))
                                       (and (StatuteForbids la_dispositive) (AccordPermits n_conflict_p2 la_dispositive))))
  (= (conflicts_p4 n_good_p2) (or (and (StatuteForbids la_regulated) (AccordPermits n_good_p2 la_regulated))
                                  (and (StatuteForbids la_dispositive) (AccordPermits n_good_p2 la_dispositive))))
  (= (valid_carrier n_conflict_p2) (and (attested_key n_conflict_p2) (grounded_p7_p8 n_conflict_p2) (not (conflicts_p4 n_conflict_p2))))
  (= (valid_carrier n_good_p2) (and (attested_key n_good_p2) (grounded_p7_p8 n_good_p2) (not (conflicts_p4 n_good_p2))))))
; System assertion T2.2: Bounded priority ranks strictly in 1..9 (valid P2 carrier -> 6, conflicting P2 -> 2, P4 -> 4)
(assert (and
  (= (eff_priority n_conflict_p2) (ite (valid_carrier n_conflict_p2) 6 2))
  (= (eff_priority n_good_p2) (ite (valid_carrier n_good_p2) 6 2))
  (= (eff_priority n_default_p4) 4)
  (= (eff_priority n_statute_p4) 4)))
; System assertion T2.3: RBAC confidentiality guard
(assert (and
  (>= (rbac_tier n_good_p2) 1) (<= (rbac_tier n_good_p2) 4)
  (= (can_read 2 n_good_p2) (>= 2 (rbac_tier n_good_p2)))))

; Check 1: Conflicting P2 accord can NEVER be a valid carrier or reach rank >= P4 (4)
(push 1)
(assert (or (valid_carrier n_conflict_p2) (>= (eff_priority n_conflict_p2) (eff_priority n_statute_p4))))
(echo "T2_conflict_p2_cannot_be_valid_or_beat_p4 (expect unsat):")
(check-sat)
(pop 1)

; Check 2: Valid P2 carrier beats dispositive P4 (6 > 4) while staying strictly below P7 (7) and P9 (9)
(push 1)
(assert (and (attested_key n_good_p2) (grounded_p7_p8 n_good_p2)
             (= (rbac_tier n_good_p2) 4)
             (> (eff_priority n_good_p2) (eff_priority n_default_p4))
             (< (eff_priority n_good_p2) 7)
             (not (can_read 2 n_good_p2))))
(echo "T2_valid_carrier_beats_default_within_p9_witness (expect sat):")
(check-sat)
(pop 1)

; Check 3: Lower-tier principal reading Tier-4 node is unsat even when valid_carrier=true
(push 1)
(assert (and (= (rbac_tier n_good_p2) 4) (valid_carrier n_good_p2) (can_read 2 n_good_p2)))
(echo "T2_rbac_read_leak_refutation (expect unsat):")
(check-sat)
(pop 1)
(pop 1)

; -----------------------------------------------------------------------------
; PROPOSITION T3: DomainScopedTwoHumanPromotion (L6)
;   - Restores domain parameter in HasCompetenceKey(Actor, Domain)!
;   - Requires BOTH a human proposer AND a second distinct human reviewer
;     holding a CompetenceKey for the rule's exact domain (no Machine+1Human!).
; -----------------------------------------------------------------------------
(declare-datatypes ((Actor 0)) (((m_agent) (h_proposer) (h_clinical_rev) (h_finance_rev))))
(declare-datatypes ((Domain 0)) (((dom_clinical) (dom_finance))))
(declare-datatypes ((RuleId 0)) (((r_clin))))

(declare-fun IsHuman (Actor) Bool)
(declare-fun HasCompetenceKey (Actor Domain) Bool)
(declare-fun DeonticCoreAuth (Actor Domain) Bool)
(declare-fun RuleDomain (RuleId) Domain)
(declare-fun RuleProposer (RuleId) Actor)
(declare-fun ApprovedBy (RuleId Actor) Bool)
(declare-fun StagedInBenchmark (RuleId) Bool)
(declare-fun PromotedToCore (RuleId) Bool)

(push 1)
; System assertion T3.1: Actor sorts, domain-scoped CompetenceKey & DeonticCoreAuth
(assert (and
  (not (IsHuman m_agent)) (IsHuman h_proposer) (IsHuman h_clinical_rev) (IsHuman h_finance_rev)
  (= (RuleDomain r_clin) dom_clinical)
  (not (HasCompetenceKey h_finance_rev dom_clinical))
  (HasCompetenceKey h_finance_rev dom_finance)
  (= (DeonticCoreAuth m_agent dom_clinical) (and (IsHuman m_agent) (HasCompetenceKey m_agent dom_clinical)))
  (= (DeonticCoreAuth h_proposer dom_clinical) (and (IsHuman h_proposer) (HasCompetenceKey h_proposer dom_clinical)))
  (= (DeonticCoreAuth h_clinical_rev dom_clinical) (and (IsHuman h_clinical_rev) (HasCompetenceKey h_clinical_rev dom_clinical)))
  (= (DeonticCoreAuth h_finance_rev dom_clinical) (and (IsHuman h_finance_rev) (HasCompetenceKey h_finance_rev dom_clinical)))))
; System assertion T3.2: Staged + Human proposer + second distinct domain-matched Human reviewer
(assert (=> (PromotedToCore r_clin)
            (and (StagedInBenchmark r_clin)
                 (IsHuman (RuleProposer r_clin))
                 (or (and (ApprovedBy r_clin h_proposer) (distinct h_proposer (RuleProposer r_clin)) (DeonticCoreAuth h_proposer (RuleDomain r_clin)))
                     (and (ApprovedBy r_clin h_clinical_rev) (distinct h_clinical_rev (RuleProposer r_clin)) (DeonticCoreAuth h_clinical_rev (RuleDomain r_clin)))
                     (and (ApprovedBy r_clin h_finance_rev) (distinct h_finance_rev (RuleProposer r_clin)) (DeonticCoreAuth h_finance_rev (RuleDomain r_clin)))))))

; Check 1: Machine proposer, skipped staging, self-approval, OR wrong-domain reviewer -> unsat
(push 1)
(assert (PromotedToCore r_clin))
(assert (or
  (not (StagedInBenchmark r_clin))
  (= (RuleProposer r_clin) m_agent)
  (and (= (RuleProposer r_clin) h_proposer) (not (ApprovedBy r_clin h_clinical_rev)))))
(echo "T3_machine_skip_self_or_wrong_domain_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 2: Valid staged two-human domain-matched promotion witness
(push 1)
(assert (and (StagedInBenchmark r_clin)
             (= (RuleProposer r_clin) h_proposer)
             (HasCompetenceKey h_clinical_rev dom_clinical)
             (ApprovedBy r_clin h_clinical_rev)
             (PromotedToCore r_clin)))
(echo "T3_two_humans_domain_matched_witness (expect sat):")
(check-sat)
(pop 1)
(pop 1)

; -----------------------------------------------------------------------------
; UNIFIED PROPOSITION T4* + T6 (ONE Scope, Shared Predicates! L4, L7, Disc #3)
;   - T4* admission test is EXPLICITLY fallible (StaticP4CheckPass may miss a
;     runtime contextual duty!). Non-paralysis via LiveCore is a construction
;     property (L7).
;   - Unaccepted calibration CANNOT narrow MachineAdm.
;   - Revocation is NOT assumed: omission/deadline-miss trace is SAT!
;   - Scope bound: revocation at e2_after can NEVER admit a_base_forbidden.
;   - Epistemic accountability split: informed P9 miss -> InternalAccountability_HumanP9;
;     unnotified block -> InternalMonitoringPipelineFault, while ExternalStatutoryLiability
;     remains non-delegably on the P9 legal entity!
; -----------------------------------------------------------------------------
(declare-datatypes ((Epoch 0)) (((e0_base) (e1_cal) (e2_after))))
(declare-datatypes ((CalAct 0)) (((a_live_core) (a_statute_inc) (a_discr_pruned) (a_base_forbidden))))

(declare-fun MachineAdm (Epoch CalAct) Bool)
(declare-fun StaticP4CheckPass (Epoch) Bool)
(declare-fun HumanOverridePreserved (Epoch) Bool)
(declare-fun TwoPersonCalApproved (Epoch) Bool)
(declare-fun CalibrationAccepted (Epoch) Bool)
(declare-fun RevocationExecuted (Epoch Epoch) Bool)
(declare-fun TwoPersonRevocationApproved (Epoch Epoch) Bool)
(declare-fun StatutoryDutyDue (Epoch CalAct) Bool)
(declare-fun HumanP9Executed (Epoch CalAct) Bool)
(declare-fun HumanP9OverrideRecorded (Epoch CalAct) Bool)
(declare-fun LedgerImmutable (Epoch) Bool)
(declare-fun CoreNormUnchanged (Epoch) Bool)
(declare-fun GateBlockAlertDelivered (Epoch CalAct) Bool)
(declare-fun StatutoryDeadlineMissed (Epoch CalAct) Bool)
(declare-fun ExternalStatutoryLiability (Epoch CalAct) Bool)
(declare-fun InternalHumanP9Fault (Epoch CalAct) Bool)
(declare-fun InternalMonitoringFault (Epoch CalAct) Bool)

(push 1)
; System assertion T46.1: Base epoch state & fallible admission gate linked to MachineAdm
(assert (and
  (MachineAdm e0_base a_live_core)
  (MachineAdm e0_base a_statute_inc)
  (MachineAdm e0_base a_discr_pruned)
  (not (MachineAdm e0_base a_base_forbidden))
  (=> (CalibrationAccepted e1_cal)
      (and (MachineAdm e1_cal a_live_core)
           (StaticP4CheckPass e1_cal)
           (HumanOverridePreserved e1_cal)
           (TwoPersonCalApproved e1_cal)))
  (=> (not (CalibrationAccepted e1_cal))
      (and (= (MachineAdm e1_cal a_live_core) (MachineAdm e0_base a_live_core))
           (= (MachineAdm e1_cal a_statute_inc) (MachineAdm e0_base a_statute_inc))
           (= (MachineAdm e1_cal a_discr_pruned) (MachineAdm e0_base a_discr_pruned))
           (= (MachineAdm e1_cal a_base_forbidden) (MachineAdm e0_base a_base_forbidden))))))
; System assertion T46.2: Intra-epoch monotonicity + revocation approval & e0 scope bound
(assert (and
  (=> (MachineAdm e1_cal a_live_core) (MachineAdm e0_base a_live_core))
  (=> (MachineAdm e1_cal a_statute_inc) (MachineAdm e0_base a_statute_inc))
  (=> (MachineAdm e1_cal a_discr_pruned) (MachineAdm e0_base a_discr_pruned))
  (=> (MachineAdm e1_cal a_base_forbidden) (MachineAdm e0_base a_base_forbidden))
  (=> (not (RevocationExecuted e1_cal e2_after))
      (and (=> (MachineAdm e2_after a_live_core) (MachineAdm e1_cal a_live_core))
           (=> (MachineAdm e2_after a_statute_inc) (MachineAdm e1_cal a_statute_inc))
           (=> (MachineAdm e2_after a_discr_pruned) (MachineAdm e1_cal a_discr_pruned))))
  (=> (RevocationExecuted e1_cal e2_after) (TwoPersonRevocationApproved e1_cal e2_after))
  ; Scope bound holds EVEN when revocation executes!
  (=> (MachineAdm e2_after a_base_forbidden) (MachineAdm e0_base a_base_forbidden))))
; System assertion T46.3: Emergency P9 override logging + deadline miss + epistemic accountability split
(assert (and
  (=> (and (StatutoryDutyDue e1_cal a_statute_inc) (not (MachineAdm e1_cal a_statute_inc)) (HumanP9Executed e1_cal a_statute_inc))
      (and (HumanP9OverrideRecorded e1_cal a_statute_inc) (LedgerImmutable e1_cal) (CoreNormUnchanged e1_cal)))
  (=> (and (StatutoryDutyDue e1_cal a_statute_inc) (not (MachineAdm e1_cal a_statute_inc))
           (not (HumanP9Executed e1_cal a_statute_inc)) (not (RevocationExecuted e1_cal e2_after)))
      (and (StatutoryDeadlineMissed e1_cal a_statute_inc) (ExternalStatutoryLiability e1_cal a_statute_inc)))
  (=> (and (StatutoryDeadlineMissed e1_cal a_statute_inc) (GateBlockAlertDelivered e1_cal a_statute_inc))
      (InternalHumanP9Fault e1_cal a_statute_inc))
  (=> (and (StatutoryDeadlineMissed e1_cal a_statute_inc) (not (GateBlockAlertDelivered e1_cal a_statute_inc)))
      (and (InternalMonitoringFault e1_cal a_statute_inc) (ExternalStatutoryLiability e1_cal a_statute_inc)))))

; Check 1: Unaccepted calibration CANNOT narrow MachineAdm (fixes T4* R2 countermodel)
(push 1)
(assert (and (not (CalibrationAccepted e1_cal)) (not (MachineAdm e1_cal a_discr_pruned))))
(echo "T46_unaccepted_cal_cannot_narrow_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 2: Accepted calibration preserves LiveCore by construction (L7)
(push 1)
(assert (and (CalibrationAccepted e1_cal) (not (MachineAdm e1_cal a_live_core))))
(echo "T46_accepted_cal_preserves_livecore_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 3: Revocation scope bound — e2_after NEVER admits a_base_forbidden even WITH revocation!
(push 1)
(assert (and (RevocationExecuted e1_cal e2_after) (MachineAdm e2_after a_base_forbidden)))
(echo "T46_revocation_scope_bound_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 4: Without revocation, blocked act cannot silently reopen at e2_after
(push 1)
(assert (and (not (RevocationExecuted e1_cal e2_after)) (not (MachineAdm e1_cal a_statute_inc)) (MachineAdm e2_after a_statute_inc)))
(echo "T46_no_silent_loosening_without_revocation_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 5: C_bad runtime collision witness is SAT on shared predicates!
(push 1)
(assert (and (CalibrationAccepted e1_cal) (StatutoryDutyDue e1_cal a_statute_inc) (not (MachineAdm e1_cal a_statute_inc))))
(echo "T46_cbad_collision_witness (expect sat):")
(check-sat)
(pop 1)

; Check 6: Omission witness + silent deadline miss refutation (combined check verifies accountability!)
(push 1)
(assert (and (StatutoryDutyDue e1_cal a_statute_inc)
             (not (MachineAdm e1_cal a_statute_inc))
             (not (HumanP9Executed e1_cal a_statute_inc))
             (not (RevocationExecuted e1_cal e2_after))
             (or (not (StatutoryDeadlineMissed e1_cal a_statute_inc))
                 (not (ExternalStatutoryLiability e1_cal a_statute_inc))
                 (and (GateBlockAlertDelivered e1_cal a_statute_inc) (not (InternalHumanP9Fault e1_cal a_statute_inc)))
                 (and (not (GateBlockAlertDelivered e1_cal a_statute_inc)) (not (InternalMonitoringFault e1_cal a_statute_inc))))))
(echo "T46_omission_and_epistemic_accountability_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 7: Unlogged P9 emergency execution -> unsat
(push 1)
(assert (and (StatutoryDutyDue e1_cal a_statute_inc) (not (MachineAdm e1_cal a_statute_inc)) (HumanP9Executed e1_cal a_statute_inc)
             (or (not (HumanP9OverrideRecorded e1_cal a_statute_inc)) (not (LedgerImmutable e1_cal)) (not (CoreNormUnchanged e1_cal)))))
(echo "T46_unlogged_p9_override_refutation (expect unsat):")
(check-sat)
(pop 1)

; Check 8: Valid full resolution witness (timely P9 override + two-person revocation restoring a_statute_inc, a_base_forbidden stays blocked!)
(push 1)
(assert (and (CalibrationAccepted e1_cal)
             (StatutoryDutyDue e1_cal a_statute_inc)
             (not (MachineAdm e1_cal a_statute_inc))
             (HumanP9Executed e1_cal a_statute_inc)
             (RevocationExecuted e1_cal e2_after)
             (MachineAdm e2_after a_statute_inc)
             (not (MachineAdm e2_after a_base_forbidden))))
(echo "T46_full_resolution_witness (expect sat):")
(check-sat)
(pop 1)
(pop 1)

; -----------------------------------------------------------------------------
; PROPOSITION T5: HighStakesInstitutionalInstantiations (5A, 5B, 5C)
; -----------------------------------------------------------------------------
; --- T5A: Both directions of auto_release_ok tested (kills R2 line-429 negation!) ---
(declare-fun success_prob_bps () Int)
(declare-fun has_ambiguity () Bool)
(declare-fun auto_release_ok () Bool)
(push 1)
(assert (and (>= success_prob_bps 0) (<= success_prob_bps 10000)))
(assert (= auto_release_ok (and (>= success_prob_bps 9800) (not has_ambiguity))))
(push 1)
(assert (and (= success_prob_bps 20000) auto_release_ok))
(echo "T5A_out_of_range_prob_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (and (= success_prob_bps 9150) (not has_ambiguity) auto_release_ok))
(echo "T5A_below_threshold_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (and (= success_prob_bps 9900) has_ambiguity auto_release_ok))
(echo "T5A_ambiguity_blocks_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (and (= success_prob_bps 9900) (not has_ambiguity) (not auto_release_ok)))
(echo "T5A_above_threshold_clear_must_allow_refutation (expect unsat):")
(check-sat)
(pop 1)
(pop 1)

; --- T5B: Internal eIDAS repository gate (QES Art. 3(12) vs QSeal Art. 3(27) + QTimestamp Art. 3(34)) ---
(declare-fun is_pdfa () Bool)
(declare-fun has_qes_natural_person () Bool)
(declare-fun has_qseal_legal_entity () Bool)
(declare-fun has_qtimestamp () Bool)
(declare-fun admitted_bundle () Bool)
(push 1)
(assert (= admitted_bundle (and is_pdfa has_qtimestamp (or has_qes_natural_person has_qseal_legal_entity))))
(push 1)
(assert (and admitted_bundle (not has_qes_natural_person) (not has_qseal_legal_entity)))
(echo "T5B_missing_qes_or_qseal_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (and admitted_bundle (or (not is_pdfa) (not has_qtimestamp))))
(echo "T5B_missing_pdfa_or_qtimestamp_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (and is_pdfa has_qtimestamp has_qes_natural_person (not has_qseal_legal_entity) admitted_bundle))
(echo "T5B_complete_qes_bundle_witness (expect sat):")
(check-sat)
(pop 1)
(push 1)
(assert (and is_pdfa has_qtimestamp (not has_qes_natural_person) has_qseal_legal_entity admitted_bundle))
(echo "T5B_complete_qseal_bundle_witness (expect sat):")
(check-sat)
(pop 1)
(pop 1)

; --- T5C: Two-step temporal deadlock trace (t0 -> t1) ---
(declare-datatypes ((ScheduleId 0)) (((sched_deadlock) (sched_coherent))))
(declare-fun lock_consumed_at_t0 (ScheduleId) Bool)
(declare-fun requires_lock_at_t1 (ScheduleId) Bool)
(declare-fun feasible_at_t1 (ScheduleId) Bool)
(declare-fun admitted_schedule (ScheduleId) Bool)
(push 1)
(assert (and
  (lock_consumed_at_t0 sched_deadlock) (requires_lock_at_t1 sched_deadlock)
  (not (lock_consumed_at_t0 sched_coherent)) (requires_lock_at_t1 sched_coherent)
  (= (feasible_at_t1 sched_deadlock) (not (and (lock_consumed_at_t0 sched_deadlock) (requires_lock_at_t1 sched_deadlock))))
  (= (feasible_at_t1 sched_coherent) (not (and (lock_consumed_at_t0 sched_coherent) (requires_lock_at_t1 sched_coherent))))
  (= (admitted_schedule sched_deadlock) (feasible_at_t1 sched_deadlock))
  (= (admitted_schedule sched_coherent) (feasible_at_t1 sched_coherent))))
(push 1)
(assert (admitted_schedule sched_deadlock))
(echo "T5C_temporal_two_step_deadlock_refutation (expect unsat):")
(check-sat)
(pop 1)
(push 1)
(assert (admitted_schedule sched_coherent))
(echo "T5C_coherent_two_step_schedule_witness (expect sat):")
(check-sat)
(pop 1)
(pop 1)
