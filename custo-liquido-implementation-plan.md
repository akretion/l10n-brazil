# Custo líquido de aquisição — phased implementation plan

Goal: ship the net-cost architecture in small, reviewable PRs, low-hanging fruit
first, so Grings and Jung (16.0) and Niled (18.0) stop adjusting acquisition costs
manually, while the correct overall architecture lands.

Everything below follows the architecture doc (`custo-liquido-architecture.md`):
`l10n_br_fiscal` stays lean (resolver + `cost_unit` + opt-in), anything that grows
goes to an extra module, opt-in (`net_cost_enabled`) so nothing changes unless a
company turns it on, and corner cases (DUIMP, DIFAL, ST, CIAP) are extra modules —
never core.

## Phase 0 — done (this session, uncommitted POC)

- `l10n_br_fiscal/models/net_cost.py` — resolver (three gates) + `cost_unit` +
  `net_cost_enabled`.
- `l10n_br_account/models/net_cost.py` — `_net_cost_split()` + the §16.2
  reconciliation test (`tests/test_net_cost.py`, 3 tests, non-vacuous).
- `l10n_br_stock_account/models/stock_move.py` — the `_get_price_unit` hook.
- `l10n_br_fiscal_net_cost/` — manual override + reason + RTC resolver (loose
  to #5707) + entry CST (`entry_*_cst_id` + `_capture_entry_cst`).
- `l10n_br_stock_landed_cost/` — the ADD side (II/SISCOMEX/AFRMM).
- `custo-liquido-architecture.md`, `custo-liquido-presentation.html`, and the
  customer production-usage files.

## Phase 1 — core net cost, pre-2027 taxes (ICMS/IPI/PIS/COFINS)

Low-hanging fruit: opt-in, small, and immediately fixes the manual cost adjustment
for the taxes all three customers recover today (all are Lucro Real).

- **PR 1.1 — l10n_br_fiscal**: resolver + `cost_unit` + `net_cost_enabled` +
  the `cst.creditability` data file + `test_net_cost.py`. Ships WITH the CST
  creditability data (Renato's task), otherwise the resolver is vacuous in
  production.
- **PR 1.2 — l10n_br_account**: `_net_cost_split()` + the reconciliation test.
- **PR 1.3 — l10n_br_stock_account**: the `_get_price_unit` hook.

Value: Jung/Grings/Niled stop carrying recoverable ICMS/IPI/PIS/COFINS in stock cost.

## Phase 2 — manual override + RTC + entry-CST seam

- **PR 2.1 — l10n_br_fiscal_net_cost**: `_set_manual_cost` + `creditability.reason`
  + the RTC resolver (reads `ibs`/`cbs` CST, no hard dep on #5707) + the
  counterparty entry CST (`entry_*_cst_id` + `_capture_entry_cst()`).

Value: the manual override is the sanctioned replacement for the Excel/manual
adjustments Grings and Niled do today (with provenance that survives recompute).

## Phase 3 — import / landed cost (Niled's DUIMP pain)

- **PR 3.1 — l10n_br_stock_landed_cost**: the ADD side seam
  (`_prepare_import_landed_cost_line_vals` + the recoverable-tax guard).

Value: Niled's import net cost. The DI reader is customer-specific
(`niled_account_br.import.declaration` → `_prepare_import_landed_cost_line_vals`),
so it ships in the Niled repo, not OCA.

## Phase 4 — RTC (2027)

- **PR 4.1** (blocks on #5707): wire the IBS/CBS creditability into the resolver
  once the RTC calculator lands. Do NOT duplicate the calculator.

## Phase 5 — backport to 16.0 (Jung, Grings)

Backport **Phase 1 + 2 only** to 16.0 (pre-2027 net cost). No RTC (that is 2027,
and both migrate to 18/20 first), no DUIMP (Grings imports no goods; Jung's import
is ~44 lines). Backport only after 1 + 2 are merged in 18.0, to avoid porting churn.

## Phase 6 — Niled January go-live testing

Niled tests Phase 1–3 on `nd18_mig` in January (Renato + Magno onsite, full month).
The DUIMP/DI reader is the customer-specific piece; the OCA landed-cost seam +
entry-CST are what it hooks.

## Customer value map

| capability | Jung (16.0) | Grings (16.0) | Niled (18.0) |
|---|---|---|---|
| net cost ICMS/IPI/PIS/COFINS | Phase 1–2 backported | Phase 1–2 backported | Phase 1–2 |
| manual override (replaces Excel) | Phase 2 | Phase 2 | Phase 2 |
| import / DUIMP + landed cost | minimal | n/a (no goods import) | Phase 3 + Niled DI |
| IBS/CBS (2027) | after 18/20 migration | after 18/20 migration | Phase 4 (#5707) |

## Blockers and dependencies

- **CST creditability data file** (Renato) — must ship with PR 1.1, or the resolver
  is vacuous in production (the mechanism is proven; the mapping is not).
- **#5707** (RTC calculator) — blocks Phase 4 only; Phases 1–3 are pre-2027.
- **DUIMP #5541 / #5980** — a separate heavy module; our landed-cost seam is what
  Niled's DI feeds, not a dependency of the core.
- **Split payment #5545** — payment layer, decoupled from the cost engine (§15);
  not a blocker for any phase.

## Governance guardrails (from the architecture doc §10)

- One gate, one overridable method: a corner case adds a module, never an `if` in
  the core.
- `CREDITABLE_TAX_DOMAINS` and `_get_creditability_cst` are frozen extension points.
- Data in separate files keyed by code — never rewrite the CST CSV.
- No god module: credit management (account_tax_balance, assisted assessment #5245,
  mis_builder) reads the resolver downstream and never feeds it.
