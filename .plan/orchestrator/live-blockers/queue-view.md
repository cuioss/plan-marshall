<!-- GENERATED FILE — never hand-edit. Rendered from this epic's ledger (status.json, resume_anchor.md, queue/*.json) by `orchestrator regenerate-view --slug live-blockers`. On a merge conflict in this file, do not merge it by hand: merge the source files, run `orchestrator regenerate-view --slug live-blockers`, and `git add` the result. -->

# Queue view: Live Blockers

## START HERE

**Resume anchor**: PLAN-LB-175, 176 and 177 are landed and shipped. Two plans are started: PLAN-LB-179 (review quota wait budget) and PLAN-LB-182 (fix for the 176 re-stamp blocker). NEXT: the operator launches the emitted PLAN-LB-178, then PLAN-LB-181 after 179 lands (181 shares automatic-review/SKILL.md with 179); each is recorded running with a queue transition. PLAN-LB-180 is held behind 179. OPEN, awaiting the operator: (a) cleanup proposed one settled-narrative relocation, the PLAN-LB-172-landing Open Defects block of epic.md (about lines 3608-3616, fixed by PLAN-LB-174), not moved until confirmed; (b) the 177 layer-3 majors are not staged, only the bot-only red run matters on GitHub. OWED: /apply-changes (registry pins 0.1.2189, executor is 0.1.2183; --build-verdict-override is a new flag).
**Phase**: orchestrating
**Running**:
- PLAN-LB-179 (WS-05)
- PLAN-LB-182 (WS-01)
**Queue** (staged, in order):
1. PLAN-LB-178 (WS-01)
2. PLAN-LB-180 (WS-05)
3. PLAN-LB-181 (WS-05)
- PLAN-LB-14 (WS-03) — plan=lb-14-launch-gate-scope — PR 1715 — landing=landings/PLAN-LB-14.md — status: shipped
- PLAN-LB-01 (WS-01) — status: superseded
- PLAN-LB-04 (WS-01) — status: superseded
- PLAN-LB-07 (WS-01) — status: superseded
- PLAN-LB-03 (WS-01) — status: superseded
- PLAN-LB-02 (WS-01) — status: superseded
- PLAN-LB-08 (WS-01) — status: superseded
- PLAN-LB-06 (WS-01) — status: superseded
- PLAN-LB-05 (WS-01) — status: superseded
- PLAN-LB-09 (WS-01) — status: superseded
- PLAN-LB-10 (WS-01) — status: superseded
- PLAN-LB-11 (WS-01) — status: superseded
- PLAN-LB-12 (WS-02) — status: superseded
- PLAN-LB-13 (WS-02) — status: superseded
- PLAN-LB-15 (WS-04) — status: superseded
- PLAN-LB-17 (WS-04) — status: superseded
- PLAN-LB-16 (WS-04) — status: superseded
- PLAN-LB-18 (WS-05) — status: superseded
- PLAN-LB-19 (WS-05) — status: superseded
- PLAN-LB-21 (WS-05) — status: superseded
- PLAN-LB-20 (WS-05) — status: superseded
- PLAN-LB-22 (WS-01) — plan=lb-22-finalize-loop-control — PR 1718 — landing=landings/PLAN-LB-22.md — status: shipped
- PLAN-LB-23 (WS-02) — plan=lb-23-verify-builds — PR 1729 — landing=landings/PLAN-LB-23.md — status: shipped
- PLAN-LB-24 (WS-05) — plan=lb-24-review-step — PR 1742 — landing=landings/PLAN-LB-24.md — status: shipped
- PLAN-LB-25 (WS-01) — plan=lb-25-phase-and-merge-gates — PR 1751 — landing=landings/PLAN-LB-25.md — status: shipped
- PLAN-LB-26 (WS-01) — plan=lb-26-execute-loop-triage — PR 1769 — landing=landings/PLAN-LB-26.md — status: shipped
- PLAN-LB-27 (WS-01) — status: retired
- PLAN-LB-28 (WS-02) — plan=lb-28-java-consumer-repos — PR 1750 — landing=landings/PLAN-LB-28.md — status: shipped
- PLAN-LB-29 (WS-04) — plan=plan-lb-29-harness-sync — PR 1724 — landing=landings/PLAN-LB-29.md — status: shipped
- PLAN-LB-30 (WS-04) — plan=plan-lb-30-org-ci-release — PR 1722 — landing=landings/PLAN-LB-30.md — status: shipped
- PLAN-LB-31 (WS-05) — plan=plan-lb-31-in-house-reviewer — PR 1771 — landing=landings/PLAN-LB-31.md — status: shipped
- PLAN-LB-32 (WS-01) — plan=lb-32-head-dependent-step-refire — PR 1741 — landing=landings/PLAN-LB-32.md — status: shipped
- PLAN-LB-33 (WS-02) — plan=lb-33-leaf-test-scope-and-executor — PR 1745 — landing=landings/PLAN-LB-33.md — status: shipped
- PLAN-LB-34 (WS-01) — status: superseded
- PLAN-LB-35 (WS-01) — status: superseded
- PLAN-LB-36 (WS-01) — status: superseded
- PLAN-LB-37 (WS-01) — plan=lb-37-functional-review — PR 1759 — landing=landings/PLAN-LB-37.md — status: shipped
- PLAN-LB-38 (WS-05) — plan=plan-lb-38-review-gate-and-empty-scope — PR 1752 — landing=landings/PLAN-LB-38.md — status: shipped
- PLAN-LB-39 (WS-04) — plan=antigravity-execution-fidelity — PR 1768 — landing=landings/PLAN-LB-39.md — status: shipped
- PLAN-LB-40 (WS-04) — plan=steward-upgrade-integrity — PR 1774 — landing=landings/PLAN-LB-40.md — status: shipped
- PLAN-LB-41 (WS-05) — status: superseded
- PLAN-LB-42 (WS-01) — plan=plan-lb-42-outline-qgate-integrity — PR 1773 — landing=landings/PLAN-LB-42.md — status: shipped
- PLAN-LB-43 (WS-04) — plan=lb-43-consumer-leaf-workflow-resolution — PR 1851 — landing=landings/PLAN-LB-43.md — status: shipped
- PLAN-LB-44 (WS-01) — plan=lb-44-red-ci-triage-route — PR 1848 — landing=landings/PLAN-LB-44.md — status: shipped
- PLAN-LB-45 (WS-04) — plan=oc-lb-45-runtime-stamp — PR 1802 — landing=landings/PLAN-LB-45.md — status: shipped
- PLAN-LB-46 (WS-05) — status: superseded
- PLAN-LB-47 (WS-01) — plan=lb-26-regression-fixes — PR 1778 — landing=landings/PLAN-LB-47.md — status: shipped
- PLAN-LB-48 (WS-04) — plan=lb-48-opencode-2-compat — PR 1830 — landing=landings/PLAN-LB-48.md — status: shipped
- PLAN-LB-49 (WS-04) — plan=lb-49-opencode-measurement — PR 1833 — landing=landings/PLAN-LB-49.md — status: shipped
- PLAN-LB-50 (WS-04) — plan=implement-plan-lb-50-lb-39-regression-fixes — PR 1777 — landing=landings/PLAN-LB-50.md — status: shipped
- PLAN-LB-51 (WS-04) — status: superseded
- PLAN-LB-52 (WS-01) — plan=oc-lb-52-criteria-and-gate-integrity — PR 1806 — landing=landings/PLAN-LB-52.md — status: shipped
- PLAN-LB-53 (WS-01) — plan=lb-53-halt-conflict-and-phase-time — PR 1857 — landing=landings/PLAN-LB-53.md — status: shipped
- PLAN-LB-54 (WS-01) — plan=oc-lb-54-lb-42-completion — PR 1788 — landing=landings/PLAN-LB-54.md — status: shipped
- PLAN-LB-55 (WS-01) — plan=lb-55-gate-head-truth — PR 1856 — landing=landings/PLAN-LB-55.md — status: shipped
- PLAN-LB-56 (WS-04) — plan=implement-plan-lb-56-session-boundary-enforcement — PR 1781 — landing=landings/PLAN-LB-56.md — status: shipped
- PLAN-LB-57 (WS-05) — status: retired
- PLAN-LB-58 (WS-01) — plan=rb-lb-58-verification-truth — PR 1866 — landing=landings/PLAN-LB-58.md — status: shipped
- PLAN-LB-59 (WS-01) — plan=lb-59-skill-and-adr-resolution — PR 1821 — landing=landings/PLAN-LB-59.md — status: shipped
- PLAN-LB-60 (WS-04) — plan=implement-plan-lb-60-lb-40-regression-fixes — PR 1782 — landing=landings/PLAN-LB-60.md — status: shipped
- PLAN-LB-61 (WS-01) — plan=oc-lb-61-lb-47-hotfix — PR 1787 — landing=landings/PLAN-LB-61.md — status: shipped
- PLAN-LB-62 (WS-04) — plan=oc-lb-62-lb-56-completion — PR 1790 — landing=landings/PLAN-LB-62.md — status: shipped
- PLAN-LB-63 (WS-04) — plan=oc-lb-63-lb-60-completion — PR 1795 — landing=landings/PLAN-LB-63.md — status: shipped
- PLAN-LB-64 (WS-04) — plan=oc-lb-64-lb-50-completion — PR 1794 — landing=landings/PLAN-LB-64.md — status: shipped
- PLAN-LB-65 (WS-04) — plan=oc-lb-65-lb-62-completion — PR 1800 — landing=landings/PLAN-LB-65.md — status: shipped
- PLAN-LB-66 (WS-04) — plan=oc-lb-66-runbook-lane-skill — PR 1808 — landing=landings/PLAN-LB-66.md — status: shipped
- PLAN-LB-67 (WS-04) — plan=lb-67-standing-review-authorization — PR 1813 — landing=landings/PLAN-LB-67.md — status: shipped
- PLAN-LB-68 (WS-04) — plan=lb-68-lb-65-completion — PR 1814 — landing=landings/PLAN-LB-68.md — status: shipped
- PLAN-LB-69 (WS-04) — status: superseded
- PLAN-LB-70 (WS-03) — plan=lb-70-lb-52-completion — PR 1815 — landing=landings/PLAN-LB-70.md — status: shipped
- PLAN-LB-71 (WS-04) — plan=lb-71-lb-67-completion — PR 1817 — landing=landings/PLAN-LB-71.md — status: shipped
- PLAN-LB-72 (WS-04) — plan=lb-72-lb-71-completion — PR 1819 — landing=landings/PLAN-LB-72.md — status: shipped
- PLAN-LB-73 (WS-04) — plan=lb-73-lb-72-completion — PR 1843 — landing=landings/PLAN-LB-73.md — status: shipped
- PLAN-LB-74 (WS-03) — plan=lb-74-lb-70-integrity-fixes — PR 1822 — landing=landings/PLAN-LB-74.md — status: shipped
- PLAN-LB-75 (WS-03) — status: superseded
- PLAN-LB-76 (WS-01) — plan=lb-76-lb-59-completion — PR 1824 — landing=landings/PLAN-LB-76.md — status: shipped
- PLAN-LB-77 (WS-03) — plan=lb-77-lb-74-completion — PR 1826 — landing=landings/PLAN-LB-77.md — status: shipped
- PLAN-LB-78 (WS-04) — plan=lb-78-runbook-lane-build-resolution — PR 1834 — landing=landings/PLAN-LB-78.md — status: shipped
- PLAN-LB-79 (WS-04) — plan=lb-79-lb-68-completion — PR 1835 — landing=landings/PLAN-LB-79.md — status: shipped
- PLAN-LB-80 (WS-01) — plan=lb-80-lb-76-completion — PR 1854 — landing=landings/PLAN-LB-80.md — status: shipped
- PLAN-LB-81 (WS-04) — plan=lb-81-lb-45-completion — PR 1832 — landing=landings/PLAN-LB-81.md — status: shipped
- PLAN-LB-82 (WS-03) — plan=rb-lb-82-lb-77-completion — PR 1864 — landing=landings/PLAN-LB-82.md — status: shipped
- PLAN-LB-83 (WS-04) — status: superseded
- PLAN-LB-84 (WS-04) — status: superseded
- PLAN-LB-85 (WS-04) — plan=lb-85-lane-sonar-issues — PR 1839 — landing=landings/PLAN-LB-85.md — status: shipped
- PLAN-LB-86 (WS-04) — plan=lb-86-lb-49-completion — PR 1841 — landing=landings/PLAN-LB-86.md — status: shipped
- PLAN-LB-87 (WS-04) — status: retired
- PLAN-LB-88 (WS-04) — plan=lb-88-lb-79-completion — PR 1840 — landing=landings/PLAN-LB-88.md — status: shipped
- PLAN-LB-89 (WS-04) — status: superseded
- PLAN-LB-90 (WS-04) — plan=lb-90-lane-reads-ledger-spec — PR 1859 — landing=landings/PLAN-LB-90.md — status: shipped
- PLAN-LB-91 (WS-01) — plan=lb-91-change-ledger-rewrite — PR 1847 — landing=landings/PLAN-LB-91.md — status: shipped
- PLAN-LB-92 (WS-04) — plan=lb-92-lane-worktree-executor — PR 1850 — landing=landings/PLAN-LB-92.md — status: shipped
- PLAN-LB-93 (WS-04) — plan=rb-lb-93-flat-install-generator-bootstrap — PR 1874 — landing=landings/PLAN-LB-93.md — status: shipped
- PLAN-LB-94 (WS-04) — plan=rb-lb-94-one-executor-all-harnesses — PR 1861 — landing=landings/PLAN-LB-94.md — status: shipped
- PLAN-LB-95 (WS-04) — plan=rb-lb-95-executor-pythonpath-own-version — PR 1865 — landing=landings/PLAN-LB-95.md — status: shipped
- PLAN-LB-96 (WS-04) — plan=rb-lb-96-flat-install-bundles-root — PR 1868 — landing=landings/PLAN-LB-96.md — status: shipped
- PLAN-LB-97 (WS-04) — plan=rb-lb-97-flat-install-skill-resolution — PR 1872 — landing=landings/PLAN-LB-97.md — status: shipped
- PLAN-LB-98 (WS-04) — plan=rb-lb-98-flat-install-executor-skew — PR 1876 — landing=landings/PLAN-LB-98.md — status: shipped
- PLAN-LB-99 (WS-04) — plan=rb-lb-99-source-checkout-executor-skew — PR 1878 — landing=landings/PLAN-LB-99.md — status: shipped
- PLAN-LB-100 (WS-01) — plan=rb-lb-100-merge-path-truth — PR 1883 — landing=landings/PLAN-LB-100.md — status: shipped
- PLAN-LB-101 (WS-01) — plan=rb-lb-101-review-policy-barrier — PR 1890 — landing=landings/PLAN-LB-101.md — status: shipped
- PLAN-LB-102 (WS-04) — plan=rb-lb-102-ledger-first-spec-read — PR 1882 — landing=landings/PLAN-LB-102.md — status: shipped
- PLAN-LB-103 (WS-04) — plan=rb-lb-103-tests-use-fixtures-not-live-config — PR 1894 — landing=landings/PLAN-LB-103.md — status: shipped
- PLAN-LB-104 (WS-04) — plan=rb-lb-104-routed-build-project-dir — PR 1893 — landing=landings/PLAN-LB-104.md — status: shipped
- PLAN-LB-106 (WS-05) — plan=lb-106-review-bot-evidence-truth — PR 1912 — landing=landings/PLAN-LB-106.md — status: shipped
- PLAN-LB-105 (WS-03) — plan=lb-105-review-gate-grading-truth — PR 1913 — landing=landings/PLAN-LB-105.md — status: shipped
- PLAN-LB-107 (WS-01) — plan=lb-107-finalize-gate-waiver-and-step-truth — PR 1920 — landing=landings/PLAN-LB-107.md — status: shipped
- PLAN-LB-108 (WS-04) — plan=lb-108-build-daemon-worktree-serialisation — PR 1922 — landing=landings/PLAN-LB-108.md — status: shipped
- PLAN-LB-109 (WS-01) — plan=lb-109-execute-prescribed-yield-not-error — PR 1911 — landing=landings/PLAN-LB-109.md — status: shipped
- PLAN-LB-110 (WS-02) — plan=lb-110-maven-consumer-test-truth — PR 1921 — landing=landings/PLAN-LB-110.md — status: shipped
- PLAN-LB-111 (WS-03) — plan=lb-111-three-layer-landing-analysis — PR 1908 — landing=landings/PLAN-LB-111.md — status: shipped
- PLAN-LB-112 (WS-04) — plan=lb-112-routed-build-worktree-fault-truth — PR 1910 — landing=landings/PLAN-LB-112.md — status: shipped
- PLAN-LB-113 (WS-02) — plan=lb-113-domain-content-gaps — PR 1909 — landing=landings/PLAN-LB-113.md — status: shipped
- PLAN-LB-114 (WS-03) — plan=lb-114-landing-and-link-checker-corrections — PR 1915 — landing=landings/PLAN-LB-114.md — status: shipped
- PLAN-LB-115 (WS-04) — plan=rb-lb-115-routed-build-carry-and-fault-corrections — PR 1932 — landing=landings/PLAN-LB-115.md — status: shipped
- PLAN-LB-116 (WS-04) — plan=rb-lb-116-runbook-lane-review-and-sonar-gates — PR 1940 — landing=landings/PLAN-LB-116.md — status: shipped
- PLAN-LB-117 (WS-01) — plan=lb-117-execute-handback-fix — PR 1918 — landing=landings/PLAN-LB-117.md — status: shipped
- PLAN-LB-118 (WS-03) — plan=lb-118-review-gate-grading-fix — PR 1919 — landing=landings/PLAN-LB-118.md — status: shipped
- PLAN-LB-119 (WS-03) — plan=lb-119-review-gate-truth-fixes — PR 1925 — landing=landings/PLAN-LB-119.md — status: shipped
- PLAN-LB-120 (WS-01) — plan=lb-120-merge-and-push-gate-truth-fixes — PR 1923 — landing=landings/PLAN-LB-120.md — status: shipped
- PLAN-LB-121 (WS-02) — plan=lb-121-maven-consumer-gate-truth-fixes — PR 1929 — landing=landings/PLAN-LB-121.md — status: shipped
- PLAN-LB-122 (WS-03) — plan=lb-122-landing-analysis-and-link-checker-gaps — PR 1931 — landing=landings/PLAN-LB-122.md — status: shipped
- PLAN-LB-123 (WS-01) — plan=lb-123-execute-handback-and-manifest-gaps — PR 1933 — landing=landings/PLAN-LB-123.md — status: shipped
- PLAN-LB-127 (WS-03) — plan=rb-lb-127-coderabbit-registry-summary-concerns-and-file-limit — PR 1941 — landing=landings/PLAN-LB-127.md — status: shipped
- PLAN-LB-125 (WS-03) — plan=rb-lb-125-review-gate-jvm-acceptance-and-triage-exemption — PR 1939 — landing=landings/PLAN-LB-125.md — status: shipped
- PLAN-LB-126 (WS-01) — plan=rb-lb-126-finalize-commit-rows-and-foreign-branch — PR 1942 — landing=landings/PLAN-LB-126.md — status: shipped
- PLAN-LB-124 (WS-01) — plan=rb-lb-124-push-gate-and-maven-guard-truth-fixes — PR 1938 — landing=landings/PLAN-LB-124.md — status: shipped
- PLAN-LB-128 (WS-03) — plan=rb-lb-128-coderabbit-roster-save-and-summary-concern — PR 1946 — landing=landings/PLAN-LB-128.md — status: shipped
- PLAN-LB-129 (WS-04) — plan=rb-lb-129-review-gate-thread-and-count-truth — PR 1947 — landing=landings/PLAN-LB-129.md — status: shipped
- PLAN-LB-130 (WS-01) — plan=rb-lb-130-freshness-gate-scope-by-notation — PR 1949 — landing=landings/PLAN-LB-130.md — status: shipped
- PLAN-LB-131 (WS-01) — plan=rb-lb-131-foreign-gate-default-branch — PR 1948 — landing=landings/PLAN-LB-131.md — status: shipped
- PLAN-LB-133 (WS-03) — plan=rb-lb-133-criteria-gate-reach — PR 1953 — landing=landings/PLAN-LB-133.md — status: shipped
- PLAN-LB-134 (WS-04) — plan=rb-lb-134-opencode-permission-writer — PR 1954 — landing=landings/PLAN-LB-134.md — status: shipped
- PLAN-LB-135 (WS-04) — plan=rb-lb-135-opencode-bridge-and-sweep — PR 1972 — landing=landings/PLAN-LB-135.md — status: shipped
- PLAN-LB-136 (WS-04) — plan=rb-lb-136-antigravity-standing-rules-and-task-gate — PR 1984 — landing=landings/PLAN-LB-136.md — status: shipped
- PLAN-LB-138 (WS-04) — plan=rb-lb-138-orchestrator-staging-and-landing-read-hygiene — PR 1957 — landing=landings/PLAN-LB-138.md — status: shipped
- PLAN-LB-139 (WS-05) — plan=rb-lb-139-review-contract-scanners — PR 1962 — landing=landings/PLAN-LB-139.md — status: shipped
- PLAN-LB-140 (WS-04) — plan=rb-lb-140-antigravity-native-dispatch — PR 1968 — landing=landings/PLAN-LB-140.md — status: shipped
- PLAN-LB-132 (WS-05) — plan=rb-lb-132-refusal-escalation-and-pr-scoped-staleness — PR 1952 — landing=landings/PLAN-LB-132.md — status: shipped
- PLAN-LB-137 (WS-04) — plan=rb-lb-137-base-sha-recipe-and-bootstrap-isolation — PR 1963 — landing=landings/PLAN-LB-137.md — status: shipped
- PLAN-LB-141 (WS-04) — plan=rb-lb-141-tempdir-teardown-in-test-harnesses — PR 1951 — landing=landings/PLAN-LB-141.md — status: shipped
- PLAN-LB-142 (WS-05) — plan=rb-lb-142-coderabbit-review-done-after-handling — PR 1959 — landing=landings/PLAN-LB-142.md — status: shipped
- PLAN-LB-143 (WS-04) — plan=rb-lb-143-opencode-permission-writer-completion — PR 1964 — landing=landings/PLAN-LB-143.md — status: shipped
- PLAN-LB-144 (WS-03) — plan=rb-lb-144-gate-integrity-closing-states-and-scope — PR 1965 — landing=landings/PLAN-LB-144.md — status: shipped
- PLAN-LB-145 (WS-01) — plan=rb-lb-145-merge-mutex-proof-and-stuck-waiter — PR 1970 — landing=landings/PLAN-LB-145.md — status: shipped
- PLAN-LB-146 (WS-02) — plan=rb-lb-146-build-result-names-the-tree-built — PR 1971 — landing=landings/PLAN-LB-146.md — status: shipped
- PLAN-LB-147 (WS-05) — plan=rb-lb-147-qualifying-review-one-reader — PR 1973 — landing=landings/PLAN-LB-147.md — status: shipped
- PLAN-LB-148 (WS-05) — plan=rb-lb-148-required-review-check-truth — PR 1983 — landing=landings/PLAN-LB-148.md — status: shipped
- PLAN-LB-149 (WS-02) — plan=rb-lb-149-build-row-writers-and-freshness-truth — PR 1977 — landing=landings/PLAN-LB-149.md — status: shipped
- PLAN-LB-150 (WS-04) — plan=rb-lb-150-apply-changes-skill — PR 1986 — landing=landings/PLAN-LB-150.md — status: shipped
- PLAN-LB-151 (WS-03) — plan=rb-lb-151-handle-open-verb — PR 1987 — landing=landings/PLAN-LB-151.md — status: shipped
- PLAN-LB-152 (WS-05) — plan=rb-lb-152-review-gate-single-read-cleanup — PR 1992 — landing=landings/PLAN-LB-152.md — status: shipped
- PLAN-LB-153 (WS-01) — plan=rb-lb-153-phase5-handback-commit-rows — PR 1999 — landing=landings/PLAN-LB-153.md — status: shipped
- PLAN-LB-154 (WS-01) — plan=rb-lb-154-conflicting-baseline-drift-recovery — PR 2001 — landing=landings/PLAN-LB-154.md — status: shipped
- PLAN-LB-155 (WS-04) — plan=rb-lb-155-subagent-dispatch-versioned-agent-lookup — PR 2006 — landing=landings/PLAN-LB-155.md — status: shipped
- PLAN-LB-156 (WS-02) — plan=rb-lb-156-maven-root-aggregator-test-artifact-ladder — PR 1998 — landing=landings/PLAN-LB-156.md — status: shipped
- PLAN-LB-157 (WS-01) — plan=rb-lb-157-pre-merge-refuses-unrecorded-earlier-steps — PR 2004 — landing=landings/PLAN-LB-157.md — status: shipped
- PLAN-LB-158 (WS-01) — plan=rb-lb-158-follow-ups-ledger-docs-package-guard-root-diagnostic — PR 2009 — landing=landings/PLAN-LB-158.md — status: shipped
- PLAN-LB-159 (WS-01) — plan=rb-lb-159-follow-ups-sweep-hold-bound-probe-wording-agent-diagnostic — PR 2008 — landing=landings/PLAN-LB-159.md — status: shipped
- PLAN-LB-160 (WS-01) — plan=rb-lb-160-follow-ups-change-ledger-paths-finalize-record-npm-canonical-docs — PR 2012 — landing=landings/PLAN-LB-160.md — status: shipped
- PLAN-LB-161 (WS-04) — plan=rb-lb-161-zod-fixture-dependabot-alert — PR 2014 — landing=landings/PLAN-LB-161.md — status: shipped
- PLAN-LB-162 (WS-05) — plan=rb-lb-162-review-gate-unknown-sections-caution-block-later-heads — PR 2019 — landing=landings/PLAN-LB-162.md — status: shipped
- PLAN-LB-163 (WS-01) — plan=rb-lb-163-functional-review-retired-verdict — PR 2020 — landing=landings/PLAN-LB-163.md — status: shipped
- PLAN-LB-164 (WS-02) — plan=rb-lb-164-build-daemon-job-log-in-project-tree — PR 2023 — landing=landings/PLAN-LB-164.md — status: shipped
- PLAN-LB-165 (WS-03) — plan=rb-lb-165-project-hygiene-orchestrator-config-documents-apply-changes — PR 2025 — landing=landings/PLAN-LB-165.md — status: shipped
- PLAN-LB-166 (WS-01) — plan=rb-lb-166-manifest-no-push-always-wins — PR 2018 — landing=landings/PLAN-LB-166.md — status: shipped
- PLAN-LB-167 (WS-04) — plan=rb-lb-167-sonar-read-on-a-head-ci-never-analyses — PR 2028 — landing=landings/PLAN-LB-167.md — status: shipped
- PLAN-LB-168 (WS-05) — plan=rb-lb-168-review-body-parser-never-under-counts — PR 2030 — landing=landings/PLAN-LB-168.md — status: shipped
- PLAN-LB-169 (WS-01) — plan=rb-lb-169-retired-verdict-needs-its-own-operator-decision — PR 2029 — landing=landings/PLAN-LB-169.md — status: shipped
- PLAN-LB-170 (WS-03) — plan=rb-lb-170-lb-165-completion-document-rules-and-missing-tests — PR 2031 — landing=landings/PLAN-LB-170.md — status: shipped
- PLAN-LB-171 (WS-04) — plan=lb-171-lb-167-completion-delegating-checkout-gate-binding-body-slot — PR 2033 — landing=landings/PLAN-LB-171.md — status: shipped
- PLAN-LB-172 (WS-04) — plan=rb-lb-172-consolidated-leftover-fixes — PR 2036 — landing=landings/PLAN-LB-172.md — status: shipped
- PLAN-LB-173 (WS-04) — status: superseded
- PLAN-LB-174 (WS-04) — plan=rb-lb-174-lb172-landing-defects — PR 2042 — landing=landings/PLAN-LB-174.md — status: shipped
- PLAN-LB-175 (WS-01) — plan=rb-lb-175-finalize-inline-fix-commit-sanction — PR 2051 — landing=landings/PLAN-LB-175.md — status: shipped
- PLAN-LB-176 (WS-01) — plan=rb-lb-176-mark-step-done-build-verdict — PR 2054 — landing=landings/PLAN-LB-176.md — status: shipped
- PLAN-LB-177 (WS-01) — plan=rb-lb-177-ci-verify-truthful-green — PR 2053 — landing=landings/PLAN-LB-177.md — status: shipped

## Ordered Queue

| # | Plan | Workstream | Status | Surface (expected) | Lane |
|---|------|------------|--------|--------------------|------|
| 1 | PLAN-LB-178 | WS-01 | staged | marketplace/bundles/plan-marshall/skills/phase-4-plan/SKILL.md; test/plan-marshall/manage-findings/ | runbook |
| 2 | PLAN-LB-179 | WS-05 | running | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_loop_back.py; marketplace/bundles/plan-marshall/skills/workflow-integration-github/scripts/github_re_review.py | runbook |
| 3 | PLAN-LB-180 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md | runbook |
| 4 | PLAN-LB-181 | WS-05 | staged | marketplace/bundles/plan-marshall/skills/automatic-review/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/branch-cleanup-rereview.md | runbook |
| 5 | PLAN-LB-182 | WS-01 | running | marketplace/bundles/plan-marshall/skills/manage-status/SKILL.md; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_cmd_mark_step.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/_ledger_core.py; marketplace/bundles/plan-marshall/skills/manage-status/scripts/manage-status.py; marketplace/bundles/plan-marshall/skills/phase-6-finalize/SKILL.md; marketplace/bundles/plan-marshall/skills/phase-6-finalize/standards/pre-push-quality-gate.md; test/plan-marshall/manage-status/test_mark_step_done_build_verdict.py | runbook |
