# Legal-grounding review — Brazilian "custo líquido de aquisição" for Odoo

You are a Brazilian tax-law and accounting reviewer. I am building, for the OCA
`l10n-brazil` Odoo localization (v18.0), the "custo líquido de aquisição" (net
acquisition cost) engine: incoming stock must be valued at the invoice total
minus the taxes the buyer recovers, plus the charges that are not a price
reduction (withholdings, ICMS-ST, antecipação). The trigger is the reforma
tributária (LC 214/2025): from 01/01/2027 IBS/CBS become broadly creditable, so
more of the invoice is credit and less is cost.

Please review our design and the exact code below for LEGAL flaws — wrong legal
citations, wrong creditability rules, wrong formula, anything a Brazilian
auditor or the Receita/CGIBS would reject. Be specific and cite the correct
norm (law, article, item) for every correction. Answer in English; keep
Brazilian fiscal terms (CFOP, CST, ICMS, IPI, PIS, COFINS, IBS, CBS, IS,
ICMS-ST, DUIMP) untranslated.

## 1. What we decided (design summary)

Formula (per line, per tax):
  cost_unit = (fiscal_amount_total + amount_tax_withholding − recoverable) / quantity
  recoverable = sum of the per-tax values the resolver marks "credit".

The "creditability" of each tax is decided per line, per tax domain, through
THREE gates that must ALL pass (fail closed — missing data means "no credit"):

  1. Regime gate (who is buying): ICMS → non-Simples; IPI → industry or
     equiparado; PIS/COFINS → non-cumulative regime; IBS/CBS → regular regime
     (Simples only if opted for regular, art. 41 §3 LC 214).
  2. Destination gate (CFOP): legacy ICMS vetoes own-use/fixed-asset
     destinations; IBS/CBS vetoes only the art. 57 personal use/consumption list.
  3. Nature gate (CST): legacy reads the CST's `default_creditable_tax` flag
     (from a data file); RTC reads the IBS/CBS CST + cClassTrib.

Key structural decisions:
- The credit stays in the ledger (a move line on a tax account); NO separate
  "tax credit" entity with pending/available/used states.
- The cost engine does NOT depend on a "credit management" module. The resolver
  ("is this tax recoverable?") is the only shared primitive; credit management
  (account_tax_balance, assisted assessment, MIS) reads it downstream.
- The credit-availability TIMING (LC 214 art. 47: appropriation on extinction
  of the highlighted debt; art. 48: the extinction requirement is waived while
  split payment / payment-by-acquirer is not implemented) is a configuration,
  not a dependency of the valuation.
- Discounts: only the "desconto incondicional" (which reduces the taxable base)
  touches the cost; a "desconto condicional" (payment-based) is financial and
  never reduces the NF-e or the tax base.
- Legacy (ICMS/IPI/PIS/COFINS) and RTC (IBS/CBS) coexist 2027–2033 through
  extension points; corner cases (DIFAL, CIAP, ICMS-ST, import/DUIMP, partial
  PIS/COFINS) hook into separate modules, never into the core.

## 2. The exact code (legal-relevant excerpts)

Resolver (l10n_br_fiscal/models/net_cost.py):

    def _get_tax_creditability_map(self):
        result = {}
        for domain in self.CREDITABLE_TAX_DOMAINS:  # icms, ipi, pis, cofins (+ibs, cbs later)
            result[domain] = "credit" if self._is_tax_creditable(domain) else "cost"
        return result

    def _is_tax_creditable(self, tax_domain):
        return (self._creditable_tax_regime_gate(tax_domain)
                and self._creditable_tax_destination_gate(tax_domain)
                and self._creditable_tax_cst_gate(tax_domain))

    def _creditable_tax_regime_gate(self, tax_domain):
        company = self._get_company()
        if tax_domain == TAX_DOMAIN_ICMS:
            return company.tax_framework not in TAX_FRAMEWORK_SIMPLES_ALL   # LC 123/2006 art. 23
        if tax_domain == TAX_DOMAIN_IPI:
            return company.is_industry   # RIPI arts. 226, 251
        if tax_domain in (TAX_DOMAIN_PIS, TAX_DOMAIN_COFINS):
            return self._is_non_cumulative(company)
        return False

    def _is_non_cumulative(self, company=None):
        company = company or self._get_company()
        return company.profit_calculation == "real"   # TODO: art. 10 Lei 10.833/2003

    def _creditable_tax_destination_gate(self, tax_domain):
        cfop = self.cfop_id
        if not cfop:
            return True
        if tax_domain == TAX_DOMAIN_ICMS and cfop.type_move in ("purchase_asset", "purchase_ownuse"):
            return False    # LC 87/96 art. 33 I
        return True

    def _creditable_tax_cst_gate(self, tax_domain):
        cst = self._get_creditability_cst(tax_domain)
        return bool(cst and cst.default_creditable_tax)

Net cost (same file):

    @api.depends("fiscal_amount_total", "amount_tax_withholding", "quantity",
                 "icms_value", "ipi_value", "pis_value", "cofins_value", ...)
    def _compute_cost_unit(self):
        for line in self:
            if line.creditability_origin in ("manual", "spreadsheet"):
                continue  # manual/spreadsheet value survives recompute
            recoverable = 0.0
            if line.creditability_origin != "undetermined":
                for domain in line.CREDITABLE_TAX_DOMAINS:
                    if line._is_tax_creditable(domain):
                        recoverable += line["%s_value" % domain]
            quantity = line.quantity or 1.0
            cost = line.fiscal_amount_total + line.amount_tax_withholding - recoverable
            line.cost_unit = cost / quantity

Discount handling (already in l10n_br_fiscal/models/tax.py + document_line_mixin.py,
NOT written by us, we only rely on it):

    # tax.py — _prepare_tax_dict
    tax_dict["remove_from_base"] += sum([discount_value])

    # document_line_mixin.py — _compute_fiscal_amounts
    amount_fiscal = price_gross - discount_value
    fiscal_amount_untaxed = price_gross - discount_value + add_to_amount - rm_to_amount

RTC resolver (l10n_br_fiscal_net_cost/models/rtc.py):

    CREDITABLE_TAX_DOMAINS = ("icms", "ipi", "pis", "cofins", "ibs", "cbs")

    def _creditable_tax_regime_gate(self, tax_domain):
        if tax_domain in ("ibs", "cbs"):
            company = self._get_company()
            return company.tax_framework not in TAX_FRAMEWORK_SIMPLES_ALL  # TODO art. 41 §3
        return super()._creditable_tax_regime_gate(tax_domain)

    def _creditable_tax_destination_gate(self, tax_domain):
        if tax_domain in ("ibs", "cbs"):
            return True  # only art. 57 list vetoes; capital goods credit immediately (art. 108/109)
        return super()._creditable_tax_destination_gate(tax_domain)

    def _get_creditability_cst(self, tax_domain):
        if tax_domain in ("ibs", "cbs"):
            return {"ibs": self.ibs_cst_id, "cbs": self.cbs_cst_id}.get(tax_domain)
        return super()._get_creditability_cst(tax_domain)

## 3. Questions — please answer each precisely

1. Is the net-cost formula legally correct? Specifically: are withholdings
   (retenções) correctly ADDED BACK (not a price reduction), and are the
   recoverable taxes correctly SUBTRACTED from the document total? Cross-check
   against CPC 16 (R1) item 11 (IAS 2 equivalent) and RIR/2018 art. 301 §3 (or
   the correct citation for "taxes that are not part of the acquisition cost").

2. Are the three gates legally correct per tax? For each, confirm or correct the
   citation and the rule:
   - ICMS: Simples Nacional does not credit input ICMS — correct article?
     Is the own-use/fixed-asset veto the right one (and is it still in force, or
     deferred to 2032/2033 under the reform)?
   - IPI: only industry / equiparado credits input IPI — correct RIPI articles?
   - PIS/COFINS: non-cumulative only — correct articles, and is the art. 10 Lei
     10.833/2003 exception (some Lucro Real companies stay cumulative) correctly
     identified as a gap we flagged?

3. IBS/CBS (LC 214/2025): are these correctly stated?
   - art. 41 §3 — a Simples optante computes under the regular regime (the
     gTribSN vs regular groups distinction);
   - art. 47 — appropriation on extinction of the highlighted debt;
   - art. 48 — extinction requirement waived while split payment / acquirer
     payment is not implemented;
   - art. 49 — immune/exempt/zero/deferred/suspended → no credit;
   - art. 57 — only the listed personal use/consumption goods veto;
   - art. 108/109 — capital goods get immediate credit (no CIAP);
   - art. 47 §9 II — buying from a Simples supplier gives the regular buyer a
     credit equal to what the Simples actually owes (read from gTribSN).

4. Is the "credit stays in the ledger, no separate credit book" decision sound?
   Or does Brazilian law (SPED EFD, PER/DCOMP for PIS/COFINS, or the IBS/CBS
   credit ledger under LC 214) require a separate, auditable credit entity that
   we are wrong to omit?

5. Is the dependency inversion sound (cost engine does not read credit
   management; timing is a configuration)? Or does art. 47/48 force the
   valuation to depend on the credit-appropriation state?

6. Discounts: confirm the incondicional/condicional split and that the code's
   treatment (incondicional reduces the taxable base AND the document total;
   condicional does neither) is correct. Cite RIPI/2010 and the ICMS rule for
   the base de cálculo.

7. Any OTHER legal flaw you see in the design or the code above — e.g. a tax
   we are wrongly crediting, a gate that should not exist, a case where the
   formula understates or overstates the cost.

Be terse and specific. For every "wrong", give the correct norm. Do not restate
the design back to me; I need the errors and the corrections.
