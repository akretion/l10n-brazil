# Custo Líquido de Aquisição — Architecture (18.0)

Status: design proposal + POC. Author: Hermes Agent, for Raphaël Valyi. Date: 2026-12-12. Grounded in: issue #5535, PRs #5757/#5764/#5768 (Mileo's 16.0 stack ported to 18.0), sadamo's review findings on those PRs, the `brazil-acquisition-cost` and `brazil-rtc-ibs-cbs` skills, and the prior Hermes sessions of 2026-10-28 and 2026-12-12.

---

## 1. What we are deciding

The stock must enter at *custo líquido de aquisição*: the invoice total minus the taxes the company recovers, plus the charges that are not a price reduction (withholdings, ST, antecipação). Today the stock enters at the gross invoice total. The trigger is the reforma tributária: from 01/01/2027 IBS/CBS are broadly creditable, so a larger share of the invoice is credit and not cost, and getting it wrong understates the stock and overstates profit.

We are redesigning the architecture, not reviewing Mileo's PR. We keep his **concept** (three gates, per-line per-tax map, company opt-in) but reject his **placement and volume** (2162 lines in `l10n_br_fiscal`, another 3021 in `l10n_br_stock_account`).

---

## 2. Design principles

1. **The 500-line rule.** A concern goes into `l10n_br_fiscal` (or `l10n_br_stock_account`) only when it adds < ~500 lines to that module's models AND we are sure it will not grow out of control. The moment a concern is expected to grow (manual override reasons, RTC, corner cases, spreadsheet escape hatch, credit management), deflect it in advance to an extra module. Growth is also held at zero inside fiscal by the frozen extension points (§5): new taxes and corner cases plug in by overriding, never by adding lines to the core.
2. **`l10n_br_fiscal` holds the stable core.** The resolver + `cost_unit` + `net_cost_enabled` opt-in (~250 lines) live there because they are small and frozen. A Simples/MEI company that never values stock still carries nothing beyond a dormant flag and a computed field.
3. **`l10n_br_stock_account` consumes, it does not own.** A ~15-line hook in `_get_price_unit()` reads `cost_unit` when the company opted in. No credit logic, no dependency tree.
4. **Cost is computed per buyer, stored on the buyer's line.** Creditability depends on the buyer, which the supplier's document cannot know. The buyer's `cost_unit` is stored with an origin, so a manual or spreadsheet value survives recompute (§7, §9b).
5. **The credit stays in the ledger.** In Odoo the credit is a move line on a tax account; `account_tax_balance` reports the balance. No separate "tax credit" entity to reconcile.
6. **Legacy (ICMS/IPI/PIS/COFINS) and RTC (IBS/CBS/IS) coexist 2027–2033.** The resolver must answer for both through extension points, never by patching the legacy map.
7. **Corner cases hook into extra modules, not into the core.** DIFAL/ antecipação, import/Duimp, CIAP, ICMS-ST, partial PIS/COFINS are each a small module or custom code; they must never dominate the core module's code or PR volume.
8. **Minimal module list for simple companies.** Simples and Lucro Presumido services carry the modules they carry today plus nothing; the engine is an opt-in for the minority that recovers (§4.7).

---

## 3. The two open questions

### 3.1 Should custo líquido depend on a "credit module"?

**No — invert the arrow.** ChatGPT's `l10n_br_tax_credit` model (a `l10n_br.tax.credit` entity with `pending/available/used` states) duplicates the ledger: the credit is already a move line on a tax account, and `account_tax_balance` computes its balance. A second book to reconcile is a treasury need, not a valuation need. Art. 48 waives the "extinction of the supplier's debt" requirement while neither split payment nor payment-by- acquirer is implemented, so in 2027–2028 the credit is available the moment the NF-e is posted with correct amounts — a state machine is premature.

**Why the cost engine does not depend on credit management (the legal split).** The two concerns are separated by the word *apropriação*. LC 214 art. 47 caput + §2 I say the credit is *appropriated* when the highlighted debt is *extinguished*; art. 48 waives that extinction requirement while neither split payment (arts. 31-32) nor payment-by-acquirer (art. 36) is implemented. What ChatGPT calls "the complex credit management rules" — arts. 51-54 (annulation on immunity/exemption, credit kept on zero-rate, the compensation order, the 5-year expiry), estorno (art. 47 §6-§7), ressarcimento (art. 39/53 §1) — all govern the **use and fate of an already-appropriated credit**, never whether a tax is **recoverable** in the first place.

The cost question (`cost = total − recoverable taxes`) is answered by the *right to credit*, which is a fiscal property of the acquisition — buyer regime, CFOP destination, CST/cClassTrib — knowable at acquisition, independent of balances, debts or derogations. The extinction requirement is a *timing* condition on appropriation: under split payment the buyer's own payment is the extinction, so it synchronizes with the buyer's cash, not with the supplier's behaviour or any credit-balance state. That timing belongs in the ledger (when the move line is created, and whether a provision is needed before extinction), not in the stock valuation.

So: the only shared primitive is the resolver ("does this acquisition generate a creditable tax"), which lives with the cost engine. Credit management reads it downstream; the cost engine never reads credit management. The one thing to confirm with CGIBS/RFB is the art. 48 timing (is art. 36 already "implemented" enough to kill the waiver?) — that is a *configuration*, not a dependency (§11.4).

What the two concerns actually share is a **single primitive**: the per-line-per-tax answer "does this acquisition generate a creditable tax?" That is a *fiscal* concern (regime + CFOP + CST/cClassTrib), so it lives with the cost engine. Credit *management* — balances, Fisco reconciliation, KPI — lives downstream and *reads* that primitive; it does not provide it.

Dependency shape (correct):

    l10n_br_fiscal                 (resolver + net cost + opt-in, < 500 lines)
        ├─ l10n_br_stock_account    (reads cost_unit in _get_price_unit)
        ├─ l10n_br_account          (bill posting splits credit vs cost)
        ├─ l10n_br_fiscal_net_cost  (manual override + RTC resolver + entry CST + spreadsheet hatch)
        └─ (credit management, no dep back)
              account_tax_balance / l10n_br_assisted_assessment / mis_builder

The "credit module" is therefore not a module at all in our design — it is the combination of `account_tax_balance` + `l10n_br_assisted_assessment` (#5245) + `l10n_br_mis_report`. They are installed by companies that manage credits, and they never sit between the cost engine and the stock layer.

### 3.2 What is reusable from Mileo?

Reusable as **design**, not as code:

- the three gates (buyer regime / CFOP destination / CST nature);
- the per-line-per-tax map `_get_tax_creditability_map()`;
- the company opt-in flag;
- the entry CST concept (#5757): capture the supplier's *entry* CST/CFOP/ cBenef on the imported line without erasing the supplier's declared values.

Not reusable wholesale — each needs >50% amendment, so we do not cherry-pick:

- **#5764 (creditability, 2162 lines in `l10n_br_fiscal`).** We cut the `creditability.reason` model + `stock.price.mixin` out of the core and into the service module, and drop the `default_creditable_tax` column rewritten into the 160-row CST CSV in favour of a separate data file (§4.1).
- **#5768 (stock valuation, 3021 lines in `l10n_br_stock_account`).** We move the engine out of `l10n_br_stock_account`; only a ~15-line hook stays there.
- **#5757 (entry CST, 653 lines).** The concept is right but sadamo's review found two defects we must not inherit: (a) the entry-CST compute is a stored compute depending only on `company_id.profit_calculation`, so a regime change rewrites already-confirmed imported lines; (b) it decides PIS/COFINS regime by `profit_calculation != real` while #5764 uses `_is_non_cumulative()` (where `piscofins_id` prevails — the art. 10 Lei 10.833/2003 case). One criterion for the whole engine: `_is_non_cumulative()`.

Two of his decisions we keep, corrected:
- **CST on a purchase should be the emitter's.** Confirmed as the right long-term fix, tracked separately from the cost engine.
- **`res.company._books_entry_by_creditability()`** is the single switch that turns booking-by-map on, true only for a company valuing stock at net cost. We keep the idea but fix the stored-compute freeze (§7).

---

## 4. Module architecture (18.0)

### 4.1 `l10n_br_fiscal` — the stable core (< 500 lines, no growth expected)

The whole creditability resolver + net cost lives here, because it is small (~250 lines) and its growth is held at zero by the frozen extension points (§5): new taxes and corner cases plug in by overriding, never by adding lines to this file. Contents:

- `l10n_br_fiscal.cst.default_creditable_tax` Boolean ("this CST, by nature, presumes a credit") + a **separate** data file `l10n_br_fiscal.cst.creditability.xml` keyed by the CST xml id — never a rewrite of the 160-row `l10n_br_fiscal.cst.csv`. Residuals (ICMS 90, PIS/COFINS 98) stay False (fail closed) by absence.
- `l10n_br_fiscal.document.line.mixin` (new file `models/net_cost.py`): `CREDITABLE_TAX_DOMAINS`, `_get_tax_creditability_map()`, the three gates, `_get_creditability_cst`, `creditability_origin` (incl. `spreadsheet`, `undetermined`), `cost_unit` + `_compute_cost_unit`.
- `res.company`: `net_cost_enabled` Boolean (default False) + `_books_entry_by_creditability()`.

### 4.2 `l10n_br_fiscal_net_cost` — manual override (the part that grows)

`depends: ["l10n_br_fiscal"]`. Everything that is expected to grow lives here instead of in fiscal: the manual override with a legal basis, and (later) the spreadsheet escape hatch.

- `l10n_br_fiscal.creditability.reason` model (code, name, legal_basis, date_start/date_end, active) + access + menu.
- `creditability_reason_id` m2o + `_set_manual_cost(cost_unit, reason)`, which stamps `creditability_origin = "manual"` and validates the reason is in force.

### 4.3 `l10n_br_stock_account` — the ~15-line hook (no bridge module)

The hook lives directly in `l10n_br_stock_account/models/stock_move.py` `_get_price_unit()`: on an "in" move with a fiscal operation, when `self.company_id.net_cost_enabled`, return `self.cost_unit` instead of the gross price. No bridge module, no `hasattr` guard needed — `cost_unit` is a real field on the mixin and `l10n_br_stock_account` depends on `l10n_br_fiscal`.

### 4.4 `l10n_br_account` — bill posting (credit vs cost)

Consumes `_get_tax_creditability_map()` to post non-creditable taxes to the cost (stock) and creditable taxes to their credit accounts. The POC ships the single source of truth for that split — `AccountMoveLine._net_cost_split()` in `l10n_br_account/models/net_cost.py` — which returns `(cost, {tax_domain: credit})`: `cost` is the net acquisition cost (gross + non-creditable taxes), the credits are the recovered taxes, and `cost + sum(credits)` equals the line total. The actual wiring into `_compute_all_tax`/posting is the next step. This is where the two known defects of Mileo's #5769 are fixed: (a) the credit counterpart of a purchase must not land on a revenue-deduction account; (b) the stock input bridge account must net to zero.

### 4.5 RTC layer — counts on #5707 (Akretion's own draft), not on new code

The RTC **calculation** engine already exists as PR #5707 (`l10n_br_fiscal_rtc` + `l10n_br_nfe_rtc`): the 43 official treatments with formulas persisted in the DB and evaluated by a restricted AST interpreter, the `l10n_br_fiscal.rtc.rate` nominal-rate input (tributo × UF × município × vigência), the NCM/NBS annexes with longest-prefix matching, the Simples Nacional calculator, and the IBS UF/Município split. It hooks exactly the two extension points we want (`_prepare_fields_ibs` / `_prepare_fields_cbs`), never touches the fiscal core, and exposes a status field (`rtc_status`: calculated / calculated_sn / legacy fallback) plus the computed `rtc_ibs_*`/`rtc_cbs_*`/`rtc_sn_*` values on the line.

We count on #5707 being merged and do **not** duplicate its engine. The cost engine composes with it purely through the line fields:

- the creditability **resolver for RTC** is folded into `l10n_br_fiscal_net_cost` (`models/rtc.py`), loose-coupled to `l10n_br_fiscal_rtc`: it appends `("ibs", "cbs")` to `CREDITABLE_TAX_DOMAINS` and overrides `_get_creditability_cst` to resolve by the IBS/CBS CST (the cClassTrib + `rtc_status` refinement activates only when #5707's fields are present, fail closed otherwise). No hard dependency on #5707;
- the net cost subtracts the `ibs_value`/`cbs_value` that #5707 already computed, gated by the resolver — no second calculation.

The two modules meet only through mixin fields; neither hard-depends on the other's internals. A company that runs #5707 without the cost engine (or vice versa) is unaffected.

### 4.6 Corner cases (each its own module or custom code)

`l10n_br_fiscal_net_cost_difal` (antecipação/DIFAL as a payment document, never in the engine), `l10n_br_stock_landed_cost` (the ADD side: II/SISCOMEX/despachante as landed costs — POC built, §12), CIAP for ICMS fixed assets, ICMS-ST stock transition (LC 227/2026 arts. 142–144), partial PIS/COFINS credit (CST 53–56/60–67). Each hooks a gate; none adds code to the core.

**`l10n_br_duimp` is the import DATA SOURCE, not a net-cost module.** PR #5541 (16.0 ADD, CristianoMafraJunior) and its 18.0 migration #5980 (lmkmee) pull the DUIMP declaration from Portal Único Siscomex: `l10n_br_duimp.declaration` (header) + `duimp_item` + `duimp_item_tax` (II/IPI/PIS/COFINS base/rate/value) + `duimp_addition_deduction` (AFRMM, Siscomex fees, capatazia) + `duimp_payment` (DARF). It then generates the NF-e de entrada and the vendor bill, and allocates costs proportionally to the customs value. In our architecture it composes exactly where the two sides meet: the generated NF-e feeds the net cost engine (subtract side — it carries the recoverable IPI/PIS/COFINS/ICMS), while `ii_value` and the addition/deduction charges (II, AFRMM, Siscomex, capatazia — all non-recoverable) are what `l10n_br_stock_landed_cost` distributes (add side). It is a ~2 900-line module, which is precisely why it is an extra module for importers and not a line inside `l10n_br_fiscal`.

Note on `stock_landed_costs` (core WMS, same in 18.0 and 20.0): it *adds* post-receipt costs — freight, import duty II, insurance — by distributing valuation adjustments onto the received moves (`stock.valuation.layer` / `stock.valuation.adjustment.lines`). It is the complement of, not a substitute for, `net_cost` (which *subtracts* recoverable taxes at receipt time). They compose cleanly: net_cost sets the net unit cost in `_get_price_unit()` at receipt, then landed costs add the non-recoverable charges afterwards. The composition invariant (the POC's whole point): the supplier NF-e's freight/insurance/other are ALREADY inside `fiscal_amount_total` (via `_add_fields_to_amount`), so `cost_unit` already contains them — the landed cost only adds what is NOT on the NF-e (II, SISCOMEX, despachante). KMEE did not reuse `stock_landed_costs` — #5768 hooks `_get_price_unit` directly, which is the right seam for the subtraction side; landed costs belong on the add side.

### 4.7 MVP — minimal module list by company profile

The design must not impose a fixed complexity: the module list scales with what the company actually recovers. Two profiles must stay minimal:

**Simples Nacional (no credit management).** ICMS/IPI/PIS/COFINS are not recoverable for a Simples buyer (and PIS/COFINS are cumulative); from 2027 the only credit is the `gTribSN` IBS/CBS, and only if the company opts for the regular regime (art. 41 §3). So their custo líquido ≈ the gross invoice total and the default stock valuation is already right. Minimal set:

    l10n_br_fiscal + l10n_br_nfe + (l10n_br_stock_account) + l10n_br_account

No `l10n_br_fiscal_net_cost`, no credit management, no RTC engine.

**Lucro Presumido services (external accounting).** Services carry ISS and cumulative PIS/COFINS (no credit); no ICMS/IPI on purchases. Same conclusion: nothing recoverable, so the gross valuation is already correct. Minimal set is identical to the Simples one.

**When a company grows into recoverable taxes** (Lucro Presumido commerce/ industry → ICMS+IPI; Lucro Real → everything; 2027 RTC) it adds the service `l10n_br_fiscal_net_cost`, later `l10n_br_fiscal_net_cost_rtc`, and credit management (account_tax_balance + assisted assessment) only when it manages credits. Each increment is additive; none changes the earlier footprint.

This is the "scalable in complexity" property: the two MVP profiles carry the same modules they carry today, plus nothing. The engine is an opt-in for the minority that recovers.

---

## 5. The resolver (core)

Per line, per tax domain, the answer is a Boolean through three gates, each able to close the credit. All three are overridable so a corner-case module adds a gate without patching the core.

    def _get_tax_creditability_map(self):
        result = dict.fromkeys(self.CREDITABLE_TAX_DOMAINS, False)   # fail closed
        for domain in self.CREDITABLE_TAX_DOMAINS:
            result[domain] = (
                self._creditable_tax_regime_gate(domain)
                and self._creditable_tax_destination_gate(domain)   # CFOP
                and self._creditable_tax_cst_gate(domain)           # CST / cClassTrib
            )
        return result

- **Regime gate** (buyer): ICMS → not Simples; IPI → industry or equiparado (RIPI arts. 226/251); PIS/COFINS → `_is_non_cumulative()` (reads `piscofins_id`, not `profit_calculation`). IBS/CBS → the buyer's RTC regime and, for a Simples optante, art. 41 §3 (compute under the regular regime).
- **Destination gate** (CFOP): own use / consumption vetoes ICMS (LC 87/96 art. 33 I — deferred to 01/01/2033, a date the reform itself kills via LC 214/2025 art. 543 III); fixed assets do **not** veto — they credit via CIAP at 1/48 (art. 20 §5, art. 33 III). For IBS/CBS only the art. 57 "uso ou consumo pessoal" list — the old "uso e consumo" veto does NOT carry over.
- **CST/nature gate**: for legacy taxes, `default_creditable_tax` on the (entry) CST; for RTC, the IBS/CBS CST + `cClassTrib` read from the document.

Two extension points that must exist from day one (they are the difference between "RTC fits in" and "we rewrite it all"):

1. `CREDITABLE_TAX_DOMAINS` is a **class attribute**, not a module-level tuple passed to `dict.fromkeys()`.
2. `_get_creditability_cst(tax_domain)` is a **delegation hook**, so IBS/CBS resolve by `cClassTrib` without touching the legacy CST map.

Fail closed: missing information means "no credit". Over-crediting understates stock and overstates profit, and is hard to detect later.

---

## 6. The net cost

    cost = document total − recoverable taxes + non-deductible charges

- Read amounts per item from the supplier's document groups, never from the totals, and never recompute a rate the emitter already applied (`vICMS/vIPI/vPIS/vCOFINS`; `gIBSUF/gIBSMun/gCBS`; Simples supplier → `gTribSN/gIBSSN/gCBSSN`).
- Add back what is not a price reduction: withholdings (retenções) and non-creditable charges (ST, antecipação). A retention is an obligation to the Fisco, not a reduction of the goods' cost.
- The buyer never recomputes a rate per origin/destination pair: the amounts are highlighted in the document. The interstate rate table is a seller-side concern that already exists in the fiscal engine.

---

## 7. The opt-in flag and the stored-compute pitfall

Mileo's `valuation_via_stock_price` is a stored compute depending only on `company_id`, so flipping the flag later does not re-propagate to existing lines. Our design sidesteps the freeze: the opt-in is **not** a stored flag on the line — it is read from `res.company.net_cost_enabled` at valuation time, by the consumer (§4.3). A change of the flag is therefore honoured on every subsequent valuation without a recompute pass. The only thing that must survive a recompute is a *manual/spreadsheet* `cost_unit` decision, and that is guarded by `creditability_origin` (the compute skips rows whose origin is not `derived`) — the exact pattern the `brazil-acquisition-cost` skill prescribes.

---

## 8. RTC specifics (2027–2033)

- Reference for creditability is **not** the legacy CST: it is the IBS/CBS CST + `cClassTrib` read from the document (nfelib already carries both).
- `emit/tpRegimeIBSCBS` is per document; it tells whether a Simples emitter opted for the regular regime (then the regular groups appear and `gTribSN` does not). Gate on it, never on CRT alone.
- Art. 49: immune/exempt/zero-rate/deferred/suspended → no credit; `gDif` (the deferred part) is not a credit.
- Art. 57: only the listed personal use/consumption goods veto.
- Art. 108/109: capital goods get full immediate credit; a joint act may move them to suspension → zero after incorporation. Model immediate / suspended / zero, not a blanket "asset = no credit".
- Art. 47 §9 II: an acquisition from a Simples supplier gives a regular buyer credit equal to what the Simples actually owes (read from `gTribSN`).
- 2029–2032 ICMS taper and the 2032 credit/ST-stock transition (LC 227/2026) are a separate inventory/transition process; keep the valuation-layer history and do not model it in the cost engine.

From 2027 the legacy PIS/COFINS gates go dormant (PIS/COFINS extinguished for new facts) but must not raise; the resolver's `CREDITABLE_TAX_DOMAINS` and the PIS/COFINS data simply stop being exercised.

---

## 9. Credit management (separate, not a dependency)

- `account_tax_balance` (OCA) — balances of the credit accounts.
- `l10n_br_assisted_assessment` (#5245) — Fisco reconciliation of IBS/CBS credits and debits (already designed to sit beside the fiscal engine, tax- agnostic core + CBS transport).
- `l10n_br_mis_report` (mis_builder) — debit/credit KPIs.

These read the map the cost engine publishes; they never feed it.

---

## 9b. The spreadsheet escape hatch (pseudocode, not built yet)

For the peculiar corner cases the engine deliberately does not cover — a state with an unusual antecipação rule, a custom credit split, an import landed-cost nuance, anything an accountant currently settles in Excel at Niled/Grings — the architecture has an escape hatch: an Odoo spreadsheet that computes the custo líquido and **writes `cost_unit` back** with `creditability_origin = "spreadsheet"`. It is a pressure-release valve, not a second engine: the resolver keeps `cost_unit` authoritative, and a spreadsheet only overrides the derived value with provenance, exactly like a manual decision with a reason.

Why this is the right shape, and not a "complex credit module":

- It reuses the same seam (`cost_unit` + `creditability_origin`) already in the core; a spreadsheet is one more writer, not a new registry.
- It mirrors what those customers already do today (Excel), so it is an adoption bridge, not a training cliff.
- It keeps the core module small: a corner case graduates into a *gate override* (a small module) only when it recurs often enough to justify it; until then it is a spreadsheet, not a PR against the core.

Two invariants the escape hatch must keep (same as the manual override):

1. A spreadsheet value survives recompute: the `cost_unit` compute skips rows whose `creditability_origin` is `manual` or `spreadsheet`.
2. A spreadsheet value is always *the* cost for valuation once written: the stock bridge reads `cost_unit` regardless of origin.

Pseudocode (a third module `l10n_br_fiscal_net_cost_spreadsheet`, depends on `l10n_br_fiscal_net_cost` + `spreadsheet`):

    # Export seam: what the spreadsheet reads.
    def _spreadsheet_export(self, lines):
        """One row per line: everything the accountant needs, nothing more."""
        return [{
            "id": line.id,
            "product": line.product_id.display_name,
            "qty": line.quantity,
            "price_unit": line.price_unit,
            "gross": line.fiscal_amount_total,          # total incl. taxes
            "icms": line.icms_value, "ipi": line.ipi_value,
            "pis": line.pis_value, "cofins": line.cofins_value,
            "cst_icms": line.icms_cst_id.code,
            "cfop": line.cfop_id.code,
            "creditable_map": line._get_tax_creditability_map(),
            "cost_unit": line.cost_unit,                # current (derived) value
        } for line in lines]

    # Import seam: what the spreadsheet writes back.
    def _spreadsheet_import(self, rows):
        """Apply spreadsheet cost_unit with provenance. Never touch other fields."""
        for row in rows:
            line = self.browse(row["id"])
            line.write({
                "cost_unit": row["cost_unit"],
                "creditability_origin": "spreadsheet",
                # optional: creditability_reason_id -> a reason "spreadsheet"
            })

    # The spreadsheet itself is a pivot/list over _spreadsheet_export()'s model
    # with a formula column for the accountant's own cost, and a button/action
    # bound to _spreadsheet_import(). Odoo 18's spreadsheet engine reads the
    # same fields; the write-back is a list-row action, not a wizard.

This is intentionally not built now — only the seam is frozen (origin value + skip-on-non-derived + the two methods above). It costs the core nothing and gives every future peculiar case a home that is not a PR against `l10n_br_fiscal`.

---

## 10. Governance — surviving the corner-case avalanche

The risk is not the first module; it is the second and third year, when each DIFAL/CIAP/import nuance arrives as a PR. Rules to keep the core from being overwhelmed:

1. **One gate, one overridable method.** A corner case adds a module that overrides `_creditable_tax_*_gate`, never an `if` inside the core.
2. **The core module's code and PR volume stay small.** If a contribution touches more than a gate, it is a new module or custom code.
3. **`CREDITABLE_TAX_DOMAINS` and `_get_creditability_cst` are frozen extension points.** Anything that needs a new tax or a new resolution rule plugs there; nothing rewrites `_get_tax_creditability_map`.
4. **Data stays in separate files keyed by code.** No rewriting the CST CSV.
5. **No god module.** The credit-management rabbit hole is explicitly out of scope here; it has its own modules (account_tax_balance, assisted assessment) that already exist or are in review.

---

## 11. Remaining open decisions

1. **Art. 48 timing.** "No split payment yet" does not guarantee the waiver (art. 36 is already regulated — CGIBS 6/2026, Decreto 12.955/2026). Confirm with CGIBS/RFB before freezing the credit-availability behaviour; until then treat it as configurable, not hardcoded. See §15 for the full split-payment interaction.
2. **CST creditability taxonomy.** The illustrative data file `l10n_br_fiscal.cst.creditability.xml` is a placeholder: the full list of CSTs that presume credit is a data task for fiscal review (Renato). The mechanism is proven; the mapping is not.

3. **IPI gate must add "equiparado a industrial" + the input's nature.** The regime gate is `is_industry` only; RIPI art. 226 credits both industriais AND equiparados (art. 9), and only on matéria-prima / produto intermediário / material de embalagem acquired for industrialization of *taxed* products — and art. 226 I explicitly excludes *bens do ativo permanente* (IPI fixed assets do NOT credit, unlike ICMS CIAP). A bare `is_industry` over-credits (e.g. an industrial buyer's office furniture). Add an equiparado flag and gate the credit on the input classification. (Art. 251 is bookkeeping, not the equiparado definition.)

4. **PIS/COFINS credit ≠ the supplier's highlighted amount.** The credit is computed on the buyer's qualifying inputs (art. 3 Lei 10.637/2002 and Lei 10.833/2003), which is not always equal to the highlighted PIS/COFINS; the corner cases (partial-credit CST 53–56/60–67, presumed credits, special sectors) need a separate calculator, not the highlighted value.

5. **Richer resolver output than `credit`/`cost`.** Distinguish "creditable" (a right exists) from "appropriable" (art. 47–48 extinction of the supplier's debt) so credit management can track the lifecycle (appropriated / used / reversed / expired — art. 47 §6–§7, art. 54). The cost engine keeps subtracting "creditable" per CPC 16 item 11; the resolver should expose `credit_type` / `requires_extinction` / `legal_basis` for the downstream modules.

6. **Withholding explicitness.** `fiscal_amount_total + amount_tax_withholding` is correct only because l10n-brazil's `fiscal_amount_total` is *net* of withholding; document this gross/net split explicitly (gross_document_amount vs net_supplier_payable) so the add-back is never applied to a gross amount.

7. **Missing CFOP should fail closed.** The destination gate returns `True` when `cfop_id` is absent ("nothing to veto"). For ICMS the destination is a *positive* requirement (art. 20 credit only for comercialização/industrialização), so an absent CFOP ought to fail closed, not pass. In practice a real NF-e always carries a CFOP, so this is a low-severity edge case — settle it deliberately rather than leave the fail-open default.

Settled: the resolver + `cost_unit` + `net_cost_enabled` opt-in live in `l10n_br_fiscal` (~250 lines, frozen); the manual override lives in `l10n_br_fiscal_net_cost`; the stock hook is directly in `l10n_br_stock_account`; field name `cost_unit`, module name `l10n_br_fiscal_net_cost`.

---

## 12. What the POC contains

- `l10n_br_fiscal/` — `default_creditable_tax` on `cst` + the separate data file; `models/net_cost.py` (resolver, `cost_unit`, `creditability_origin`); `res.company.net_cost_enabled` + `_books_entry_by_creditability()`; `tests/test_net_cost.py` (golden rule, 5 tests).
- `l10n_br_stock_account/` — the ~15-line `_get_price_unit` hook (in-move net cost when opted in).
- `l10n_br_account/` — `models/net_cost.py`: `_net_cost_split()` (the bill posting split, credit vs cost).
- `l10n_br_fiscal_net_cost/` — `creditability.reason` model + `_set_manual_cost` + views + security; `models/rtc.py` (RTC resolver, loose-coupled to l10n_br_fiscal_rtc); `models/entry_cst.py` (`entry_*_cst_id` fields + `_capture_entry_cst()` + the `_get_creditability_cst` override); `tests/test_net_cost_manual.py` + `tests/test_net_cost_rtc.py` + `tests/test_entry_cst.py`.
- `l10n_br_stock_landed_cost/` — the ADD side (import II/SISCOMEX/despachante): `fiscal_document_id` link + `_prepare_import_landed_cost_line_vals()` with the recoverable-tax guard; `tests/test_landed_cost.py` (a recoverable tax is refused, a real charge is prepared).
- `l10n_br_fiscal_net_cost_spreadsheet` — pseudocode only (§9b), not built.
- Tests reproduce the resolver gates per regime (Simples / Presumido / Real / industry / asset CFOP): the net cost differs from the gross by exactly the credits each regime allows (not merely "differs").

---

## 13. Gap analysis vs Mileo's #5768 (why our POC is ~10x smaller)

Mileo's #5768 is 3021 lines. The breakdown: ~600 lines of core model code, ~1350 lines of tests, ~400 lines of views/security/demo, ~160 lines of CSV rewrite, ~465 lines for the entry-CST feature (code + tests). Our POC is ~600 lines of code + ~280 of tests. The gap is not missing features — it is (a) tests, (b) avoided CSV churn, (c) views/security bulk, and (d) leaner core. Point by point:

**Same approach, we did it leaner**
- Resolver (three gates + map): his `tax_creditability_mixin.py` (141 lines) returns `"credit"/"cost"` strings; ours now does too (adopted — self-documenting for the account layer), ~80 lines inside `l10n_br_fiscal/models/net_cost.py`. Same three gates.
- `default_creditable_tax` on CST: he rewrites the 160-row `cst.csv`; we ship a separate data file (no future conflict).
- `creditability.reason` + `creditability_origin`: moved to `l10n_br_fiscal_net_cost` (the module that grows).
- Company opt-in: his stored `valuation_via_stock_price` + `_books_entry_by_creditability()`; we read `net_cost_enabled` at valuation time — same intent, but we fix the stored-compute freeze he has.
- `stock.move._get_price_unit` hook: same, but directly in `l10n_br_stock_account` (no bridge module).

**He has, we do it leaner (a separate module, not dropped)**
- **Entry CST**: he bundles ~465 lines (`document_entry_cst.py` + the recompute action + `_apply_entry_cfop_safeguard` + `partner_icms_tax_benefit_code`/cBenef). We ship the core seam lean inside `l10n_br_fiscal_net_cost` (`models/entry_cst.py`, ~110 lines): `entry_*_cst_id` fields + `_capture_entry_cst()` + the `_get_creditability_cst` override that makes the resolver read the counterparty's CST. Deliberately left out: the recompute UI action (a button on an already-captured document), the CFOP safeguard and the cBenef/C197 preservation (that is Raphaël's SPED C197 concern, a separate PR).
- `_is_simples_supplier_without_credit` (CSOSN 101/201 via `icmssn_credit_value`): a supplier-credit nuance that stays relevant through 2032 — ICMS is only phased out in 2033, and during 2027–2032 a regular buyer still reads the Simples supplier's `vCredICMSSN` (LC 123/2006 art. 23 §§1–4), not the ordinary `vICMS`.
- `issqn`/`irpj`/`icmsst` manual creditable flags: no general input credit for these taxes; niche + pre-2027.
- `freight/insurance/other_value_to_stock` opt-out flags: those charges already enter the cost through `_add_fields_to_amount`; Mileo's flags only let you exclude them. Default is right.

**He has, we genuinely missed (now fixed in the POC)**
- `cost_unit` was a line TOTAL, not per-unit, and did not add back withholdings. Correct formula (now in `_compute_cost_unit`): `(fiscal_amount_total + amount_tax_withholding − recoverable) / quantity`. `_net_cost_split` likewise now returns the line total with withholdings.
- `_is_non_cumulative` should read `piscofins_id` (art. 10 Lei 10.833/2003) — we left it a TODO; low priority because PIS/COFINS dies 2027.
- `_creditable_tax_destination_gates` vetoes all domains for own-use/asset, we only veto ICMS — partly pre-2027 (RTC replaces it with the art. 57 list).

**He has, we don't (design choice)**
- Per-tax stored booleans `*_tax_is_creditable`: he persists editable per-line-per-tax flags; we compute the map on demand and put the manual override at the `cost_unit` level via `creditability_origin`. Leaner; less granular but fewer fields.

**Tests**: ~1350 lines vs ~250. His `test_stock_valuation` (344) proves the full `_action_done` → quant flow; ours stops at the resolver gates. The full stock-valuation and bill-posting integration tests are the next step, not missing feature code.

---

## 14. Typical acquisition process and realistic customer examples

### 14.1 The flow, once, for every company

A manufacturer buying a component walks the same six steps; only the source of
the recoverable taxes and the landed-cost charges differs by case.

1. The fiscal document arrives — supplier NF-e (domestic) or DUIMP/DI (import).
2. `l10n_br_fiscal` resolves, per line, which of ICMS/IPI/PIS/COFINS (2027: IBS/CBS)
   is a **credit** vs a **cost**, from: company regime (tax_framework / profit
   calculation / `piscofins_id`), the CFOP destination gate, the CST (entry CST
   preferred), and the non-cumulative PIS/COFINS flag.
3. `cost_unit = (fiscal_amount_total + amount_tax_withholding − recoverable) / quantity`,
   stored with its `creditability_origin`.
4. The stock receipt values the move at `cost_unit` (`_get_price_unit` hook).
5. If import, the DUIMP/DI's non-recoverable charges (II, AFRMM, Siscomex,
   capatazia) are distributed by `stock_landed_costs` onto the received moves
   (`l10n_br_stock_landed_cost` — the ADD side). `ii_value` is NOT inside
   `fiscal_amount_total` for a normal import (it is only folded in on the
   export-return corner), so II belongs on this add side.
6. The bill posts through `_net_cost_split`: recoverable taxes land on the
   recoverable-tax account, the rest on the cost/stock account.

### 14.2 Jung — domestic component (job-shop industrializer)

Measured profile: CFOP 1101 (compra p/ industrialização, 50 k lines), ICMS CST 00,
IPI CST 01, PIS/COFINS CST 50 (non-cumulative — Lucro Real). Buys a steel coil:

| line | base | rate | value | credit? |
|---|---|---|---|---|
| goods | — | — | R$ 10 000,00 | — |
| ICMS (00) | 10 000 | 12 % | 1 200,00 | credit |
| IPI (01) | 10 000 | 5 % | 500,00 | credit |
| PIS (50) | 10 000 | 1,65 % | 165,00 | credit |
| COFINS (50) | 10 000 | 7,6 % | 760,00 | credit |

Invoice total ≈ R$ 12 625,00; recoverable = R$ 2 625,00; **net cost = R$ 10 000,00**
(× qty 100 → `cost_unit` = R$ 100,00). The job-shop variant (outsourced
industrialization) is the same engine on CFOP 1124/1901/1902: the ICMS on the
industrialization service is creditable, the returned goods keep their original
net cost.

### 14.3 Grings — ICMS-ST component (producer/distributor, heavy ST)

Measured profile: 5401/6401 (venda ST substituto, 101 k lines) on sale;
CST 60 (ST) + 10/70 (reduced base) on purchase. Two distinct purchase cases:

- **Normal raw material** (CFOP 1101, ICMS 00, IPI 01, PIS/COFINS 01/50): same
  shape as Jung — credits ICMS + IPI + PIS/COFINS.
- **ST purchase** (CFOP 1101, ICMS CST 60): the ICMS is already substituted at
  the supplier; there is **no ICMS credit**, and the ST amount stays in the cost.
  The resolver's destination/regime gate already yields `cost` for CST 60 — no
  special code, the CST data file just does not mark 60 as creditable. This is the
  dominant Grings purchase pattern and the reason their net cost is close to the
  gross on ST goods but meaningfully lower on non-ST goods.

### 14.4 Niled — imported component (Lucro Real importer-industrial)

Measured profile: CFOP 3101 (import p/ industrialização, 3 231 lines) dominates
purchase; ICMS 00/51/90, IPI 00/49, PIS/COFINS 50. The DUIMP declaration carries
everything, so the flow is the two sides composing:

| charge | source | recoverable? | lands in |
|---|---|---|---|
| CIF (valor aduaneiro) | DUIMP item | — | NF-e goods → net cost |
| II 10 % | DUIMP item tax | **no** | `ii_value` → landed cost |
| IPI / PIS / COFINS import | DUIMP item tax | **yes** | NF-e taxes → net cost (subtract) |
| ICMS import | NF-e | **yes** | NF-e taxes → net cost (subtract) |
| AFRMM + Siscomex + capatazia | DUIMP addition/deduction | **no** | landed cost |

Numbers: CIF R$ 100 000 · II R$ 10 000 · recoverable taxes (IPI/PIS/COFINS/ICMS
import) ≈ R$ 34 250 · other non-recoverable charges (AFRMM + Siscomex +
capatazia) ≈ R$ 8 000. The generated NF-e de entrada totals ≈ CIF + recoverable
= R$ 134 250; the net cost engine subtracts the recoverable taxes → **net cost =
CIF = R$ 100 000**. The landed-cost module then adds the non-recoverable charges
not on the NF-e (II + AFRMM + Siscomex + capatazia = R$ 18 000) → **final cost to
stock = R$ 118 000** = CIF + II + AFRMM + Siscomex + capatazia. The recoverable
taxes are paid at customs and then credited, so they cancel. Niled's
`niled_account_br.import.declaration` (their DI) feeds
`_prepare_import_landed_cost_line_vals`; a future OCA `l10n_br_duimp` would feed it
identically, so the loose-coupling seam holds for both.

**Jung/Grings import**: Jung has ~44 import lines (3101), Grings imports only
fixed assets (1551/2551, no goods). For them the import path is the same engine
but low-volume; DUIMP + landed cost are optional, not load-bearing.

---

## 15. Relation to split payment (arts. 27, 31–36, 47–48 LC 214/2025)

### 15.1 The one-sentence version

The net cost engine and split payment answer the same question — "how much of
this invoice is really my cost versus a recoverable IBS/CBS?" — at two different
layers. The engine answers it at **valuation** (exclude the recoverable tax from
`cost_unit`); split payment answers it at **payment** (segregate the tax and remit
it to CGIBS/RFB, so it never reaches the supplier). They must agree on the
**amount** (same resolver) but never overlap: split payment does not change the
net cost, it only changes *when and where* the credit is realized.

### 15.2 The legal mechanics

- **Art. 27** lists how an IBS/CBS debt is extinguished, and the buyer's credit is
  tied to that extinction: compensation (I), payment by the contributor (II),
  **split payment — segregation on financial settlement (III, arts. 31–35)**,
  payment by the acquirer (IV, art. 36), responsible third party (V).
- **Arts. 31–32**: on settlement the payment-service provider segregates the
  IBS/CBS and remits it directly to CGIBS/RFB — the supplier receives only the net.
  The standard procedure (art. 32) reads the tax highlighted on the NF-e; the
  simplified procedure (art. 33) is a flat percentage.
- **Art. 34 II**: on installment purchases the segregation is proportional to each
  settlement, and per art. 47 the buyer's credit appropriation follows the same
  proportionality.
- **Art. 47 caput**: the regular-regime buyer appropriates the credit when the
  debt is extinguished by any art. 27 modality.
- **Art. 48**: the extinction requirement is waived **only while neither split
  payment (31–32) nor acquirer-payment (36) is implemented**, and the electronic
  fiscal document must highlight the correct IBS/CBS. There is **no calendar-based
  waiver**: it lasts exactly as long as neither mechanism is implemented — a
  status to confirm with CGIBS/RFB, never to infer from the year. While waived,
  the credit is available on the document highlight; once a mechanism is live,
  it is conditioned on that extinction.

### 15.3 What this means for the net cost engine

1. **The amount is unchanged, the timing moves.** The recoverable IBS/CBS on an
   acquisition is the same number whether or not split payment is live — it is the
   tax highlighted on the NF-e, resolved by the same creditability map. So
   `cost_unit = fiscal_amount_total + withholding − recoverable` does **not**
   change when split payment switches on: the recoverable IBS/CBS is excluded from
   cost in both worlds.
2. **Split payment realizes the credit the engine already excluded.** Without split
   payment the buyer pays the supplier the full invoice and later appropriates the
   credit (a cash-flow lag the engine must still model as a credit, not a cost).
   With split payment the buyer remits only the net and the credit is appropriated
   at settlement — the net cost the engine computes becomes what the buyer literally
   pays. The engine's job (exclude the credit) is taken over by the payment's job
   (segregate the tax); both read the same resolver.
3. **Always subtract the document highlight, never the segregated amount.** The
   simplified procedure (art. 33) segregates a flat percentage that art. 33 §7 II
   says "não guardará relação" with the actual tax and **does not confer credit**.
   The buyer's credit is the NF-e highlight, so the engine must keep subtracting
   the document-highlighted recoverable value even when the split-payment amount
   differs — otherwise a simplified-procedure buyer would overstate their cost.
4. **The interaction is a configuration, not a dependency (§11.1).** The only thing
   split payment changes for the cost engine is *when* the credit becomes available
   (appropriation timing) — a credit-management/accounting concern, exactly the
   concern the engine is decoupled from (§3). The engine computes the same
   `cost_unit`; the payment/credit layer books the credit at settlement instead of
   at document highlight.

### 15.4 Architectural consequence (where it hooks)

- The **resolver is the single shared primitive**: split-payment modules (and the
  credit-management modules) read `_get_tax_creditability_map()` and the RTC
  `ibs`/`cbs` highlights to know *what* to segregate; they never feed the engine.
- The **credit-availability timing** (art. 48 → art. 47, once split payment is
  live) belongs in the credit-management / payment layer, not in `cost_unit` —
  `cost_unit` is a valuation fact at acquisition, independent of whether the debt
  was yet extinguished.
- The first concrete split-payment attempt is PR #5545 (mbcosta, 16.0, closed):
  it reads the fiscal document's IBS/CBS via `fiscal_document_id` on the payment
  line and posts the segregation at settlement — exactly this hook, and it does
  not touch the cost engine (§15.6).

### 15.5 The open question to settle before freezing

Art. 48's waiver ("no split payment yet") is the only reason 2027–2028 credit is
available on the document highlight. The instant split payment (31–32) or
acquirer-payment (36) is deemed "implemented", appropriation flips to
extinction-conditioned (art. 47). That flip is the §11.1 configuration — CGIBS/RFB
must confirm whether art. 36 (already regulated by Decreto 12.955/2026) counts as
"implemented" and kills the waiver. It does not change the net cost amount; it
changes when the credit is booked.

### 15.6 The concrete attempt — PR #5545 (mbcosta), and what the review says

Magno's PR #5545 (16.0, **closed, not merged**) implements split payment at the
CNAB payment layer: `l10n_br_account_payment_order` (outbound payment orders) +
`l10n_br_account_payment_brcobranca` (boleto collection) emit the optional CNAB
240 segments X-03/X-04 (fiscal-document key + IBS/CBS values) on the remittance and
read them back on the return, apportioned across installments
(`_split_payment_apportionment_values` / `_split_payment_installments`), reconciled
into `ibs_account_id` / `cbs_account_id` entries. The Febraban CNAB 240 layout that
defines those segments is still a preliminary draft (11/09/2026), and it depends on
akretion/boleto_cnab_api#49 + kivanio/brcobranca#294 — which is why it was left
unmerged.

Why it fits §15 and where it is not our side: it is the **payment layer**, not the
valuation layer. It reads the IBS/CBS from the fiscal document (`fiscal_document_id`
on `account.move.line` — the same source our resolver reads) and posts the
segregation when the payment settles; it never writes `cost_unit`. So it is the
concrete instance of the §15.4 hook, and it confirms the decoupling: the net cost
engine is unaffected by whether split payment is implemented in CNAB, just as §15.3
predicted.

Mileo's review confirms the loose-coupling rule from the payment side: he proposed
extracting the apportionment/prep into `l10n_br_account` (where `fiscal_document_id`
is born) so CNAB and the API flow (brbank, `payment.transaction`) share it without
duplicating — then agreed not to block 16.0 on it, with a future small PR doing the
move, no behaviour change. That is the same "shared primitive lives where the
fiscal link is born; payment modules only consume it" rule we apply to the resolver.
The open reconciliation caveats — use the bank's *segregated/corrected* value rather
than the *informed* one (they diverge on partial/corrected payments), require
`ibs_account_id`/`cbs_account_id` when the option is on, and the `valor_recebido`
sum only closing when the credit arrives liquid — are payment-layer bookkeeping and
do not change the net cost amount.

---

## 16. Integration with Odoo's native IAS 2 / Anglo-Saxon support

Odoo already implements IAS 2 ("inventory at cost, net of recoverable taxes,
including non-recoverable taxes and landed costs") through native mechanisms, and
our engine slots into the ONE seam that is too naive for Brazil. The rest we
deliberately leave untouched.

### 16.1 What Odoo already does (and where we hook it)

1. **Valuation seam — `stock.move._get_price_unit()`** (stock_account): returns
   the unit cost stored on the valuation layer. Natively it just returns
   `price_unit` (or `standard_price`); "net of recoverable tax" happens UPSTREAM,
   where `purchase`/`sale` set `price_unit` net of a SINGLE tax via
   `account.tax.price_include`. Brazil has five taxes with regime/CFOP/CST rules a
   boolean `price_include` cannot express, so `l10n_br_stock_account` overrides
   `_get_price_unit` to substitute `cost_unit` on opted-in in-moves. The override
   composes `super()` first (return-move lot dict, `standard_price` fallback) and
   only swaps the value — the correct way to hook the seam, not a parallel mechanism.

2. **Capitalize non-recoverable charges — `stock_landed_costs`** (core WMS):
   distributes landed costs onto the valuation layers. `l10n_br_stock_landed_cost`
   extends it (II/SISCOMEX/AFRMM from the DUIMP); non-recoverable taxes already stay
   inside `cost_unit`, so IAS 2 capitalization is native.

3. **COGS at sale — `_stock_account_prepare_anglo_saxon_out_lines_vals`**
   (stock_account/models/account_move.py): when `anglo_saxon_accounting` is on,
   validating a customer invoice posts two `display_type='cogs'` lines (Stock Output
   credit + COGS debit) whose `price_unit`/`balance` come from
   `_stock_account_get_anglo_saxon_price_unit()`, which reads the valuation layer.
   Because we fed `cost_unit` into that layer, the COGS net cost is correct with no
   further override.

### 16.2 The one non-native piece: the vendor-bill split

Odoo natively splits a single VAT at bill posting (tax lines). Brazil must split
ICMS/IPI/PIS/COFINS/IBS/CBS. `l10n_br_account`'s `_net_cost_split()` returns
`(cost, {tax_domain: credit})`. The integration invariant: its `cost` must equal
`_get_price_unit() × quantity` for the same line, otherwise in Anglo-Saxon mode the
Stock Input (received-not-billed) interim account never reconciles to zero. That is
the reconciliation test §13 flagged as the next step.

### 16.3 What we deliberately do NOT do (avoid double-mechanisms)

- **No new `net_cost` field on `account.move.line`.** Odoo already stores the net
  cost: on the `display_type='cogs'` lines' `balance`/`price_unit`, and in
  `stock.valuation.layer.value`. Our `cost_unit` lives on the fiscal line and is the
  SOURCE; duplicating it on the accounting line would only drift.
- **No override of the COGS / anglo-saxon postings** — they consume the layer we fed.
- **No reliance on `account.tax.price_include` for Brazil** (a single-tax
  include/exclude flag; ICMS/PIS/COFINS are "por dentro", IPI "por fora"). The
  resolver is the single source of truth; just ensure l10n_br_fiscal does not also
  apply Odoo's price_include logic on top.

### 16.4 Anglo-Saxon vs Continental is orthogonal to our work

IAS 2 (what we built) answers "what is the unit cost" — the valuation, identical in
both modes. Anglo-Saxon vs Continental answers "when does that cost hit the P&L"
(vendor bill vs customer invoice) — Odoo's `res.company.anglo_saxon_accounting`
setting. Jung/Grings/Niled may use either for reporting; the net cost the engine
computes is the same, only the timing of COGS recognition changes. Do not let the
"Anglo-Saxon = net cost, Continental = no net cost" framing mislead: Continental
also excludes recoverable VAT — it just does not carry a real-time unit cost onto
the sale line.
