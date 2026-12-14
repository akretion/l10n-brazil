# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import api, fields, models

from ..constants.fiscal import (
    TAX_DOMAIN_COFINS,
    TAX_DOMAIN_ICMS,
    TAX_DOMAIN_IPI,
    TAX_DOMAIN_PIS,
    TAX_FRAMEWORK_SIMPLES_ALL,
)

PROFIT_CALCULATION_REAL = "real"


class DocumentLineMixin(models.AbstractModel):
    """Net acquisition cost and per-tax creditability resolver.

    Kept deliberately small and stable (< 500 lines): the three gates are
    overridable methods, CREDITABLE_TAX_DOMAINS and _get_creditability_cst are
    frozen extension points. Anything that grows (manual override reasons,
    RTC, corner cases, spreadsheet escape hatch) lives in
    l10n_br_fiscal_net_cost or a dedicated module and plugs into those points.
    """

    _inherit = "l10n_br_fiscal.document.line.mixin"

    # Frozen extension point: the RTC module appends ("ibs", "cbs", "is").
    CREDITABLE_TAX_DOMAINS = (
        TAX_DOMAIN_ICMS,
        TAX_DOMAIN_IPI,
        TAX_DOMAIN_PIS,
        TAX_DOMAIN_COFINS,
    )

    creditability_origin = fields.Selection(
        selection=[
            ("derived", "Derived from rules"),
            ("manual", "Manual (with reason)"),
            ("document", "From document"),
            ("spreadsheet", "From spreadsheet"),
            ("undetermined", "Undetermined"),
        ],
        string="Creditability Origin",
        default="derived",
        required=True,
    )

    cost_unit = fields.Monetary(
        currency_field="currency_id",
        string="Net Cost",
        compute="_compute_cost_unit",
        store=True,
        readonly=False,
        help="Acquisition cost after subtracting the taxes the company "
        "recovers and adding back non-deductible charges.",
    )

    # ------------------------------------------------------------------
    # Public API: the map the ledger, the stock bridge and the account
    # layer all read, so they answer from one place.
    # ------------------------------------------------------------------
    def _get_tax_creditability_map(self):
        """Return ``{tax_domain: "credit" | "cost"}`` per line, through the three gates.

        ``"credit"`` means the company recovers the tax (post it to the credit
        account); ``"cost"`` means it is not recoverable (it stays in the stock
        / cost value). Fail closed: a tax that is not answered is ``"cost"``.
        Built with an explicit loop, not a comprehension: Odoo recordsets inside
        a dict comprehension silently return wrong values (see probe_rtc4).
        """
        self.ensure_one()
        result = {}
        for domain in self.CREDITABLE_TAX_DOMAINS:
            result[domain] = (
                "credit" if self._is_tax_creditable(domain) else "cost"
            )
        return result

    def _is_tax_creditable(self, tax_domain):
        self.ensure_one()
        return (
            self._creditable_tax_regime_gate(tax_domain)
            and self._creditable_tax_destination_gate(tax_domain)
            and self._creditable_tax_cst_gate(tax_domain)
        )

    # ------------------------------------------------------------------
    # The three gates. Each is an overridable method so a corner case
    # adds a gate by inheritance, not by patching the core.
    # ------------------------------------------------------------------
    def _creditable_tax_regime_gate(self, tax_domain):
        """Gate 1 — the buyer's regime (who may take the credit)."""
        company = self._get_company()
        if tax_domain == TAX_DOMAIN_ICMS:
            # Simples buyer does not credit ICMS (LC 123/2006 art. 23).
            return company.tax_framework not in TAX_FRAMEWORK_SIMPLES_ALL
        if tax_domain == TAX_DOMAIN_IPI:
            # Only industry or equiparado credits IPI (RIPI arts. 226, 251);
            # a trader keeps it in the cost.
            return company.is_industry
        if tax_domain in (TAX_DOMAIN_PIS, TAX_DOMAIN_COFINS):
            # Non-cumulative regime only.
            return self._is_non_cumulative(company)
        return False

    def _is_non_cumulative(self, company=None):
        """Single criterion shared with the entry-CST computation (design §3.2).

        TODO (follow-up): when res.company.piscofins_id carries a
        cumulative/non-cumulative flag, prefer it over profit_calculation — a
        Lucro Real company listed in art. 10 of Lei 10.833/2003 stays
        cumulative. Until then, Lucro Real == non-cumulative.
        """
        company = company or self._get_company()
        return company.profit_calculation == PROFIT_CALCULATION_REAL

    def _creditable_tax_destination_gate(self, tax_domain):
        """Gate 2 — destination of the goods (CFOP)."""
        cfop = self.cfop_id
        if not cfop:
            # No CFOP: nothing to veto on destination (regime/CST still gate).
            return True
        # Legacy ICMS veto on own use / consumption only (LC 87/96 art. 33 I:
        # "uso ou consumo" credits only from 01/01/2033 — and that date is the
        # one LC 214/2025 art. 543 III revokes LC 87/96, so it never bites).
        # Fixed assets (ativo permanente) are NOT vetoed: they credit via CIAP
        # at 1/48 (art. 20 §5, art. 33 III), and that 1/48 nuance belongs to a
        # CIAP corner-case module, not this gate. RTC overrides this gate: only
        # the art. 57 personal use/consumption list vetoes, and capital goods
        # credit immediately (art. 108/109).
        if tax_domain == TAX_DOMAIN_ICMS and cfop.type_move == "purchase_ownuse":
            return False
        return True

    def _creditable_tax_cst_gate(self, tax_domain):
        """Gate 3 — the nature of the operation (CST / cClassTrib)."""
        cst = self._get_creditability_cst(tax_domain)
        return bool(cst and cst.default_creditable_tax)

    def _get_creditability_cst(self, tax_domain):
        """Delegation point: RTC resolves by IBS/CBS CST + cClassTrib."""
        return {
            TAX_DOMAIN_ICMS: self.icms_cst_id,
            TAX_DOMAIN_IPI: self.ipi_cst_id,
            TAX_DOMAIN_PIS: self.pis_cst_id,
            TAX_DOMAIN_COFINS: self.cofins_cst_id,
        }.get(tax_domain)

    # ------------------------------------------------------------------
    # Net cost = document total − recoverable taxes (+ non-deductible
    # charges already inside the total). See architecture §6.
    # ------------------------------------------------------------------
    @api.depends(
        "fiscal_amount_total",
        "amount_tax_withholding",
        "quantity",
        "icms_value",
        "ipi_value",
        "pis_value",
        "cofins_value",
        "icms_cst_id",
        "ipi_cst_id",
        "pis_cst_id",
        "cofins_cst_id",
        "cfop_id",
        "company_id",
        "company_id.tax_framework",
        "company_id.is_industry",
        "company_id.profit_calculation",
        "creditability_origin",
    )
    def _compute_cost_unit(self):
        for line in self:
            if line.creditability_origin in ("manual", "spreadsheet"):
                # A manual / spreadsheet decision must survive a recompute
                # (architecture §7 and §9b). The stored value is authoritative.
                continue
            recoverable = 0.0
            if line.creditability_origin != "undetermined":
                # "undetermined" values the line gross (no subtraction), never
                # understating the cost when the rules cannot decide.
                for domain in line.CREDITABLE_TAX_DOMAINS:
                    if line._is_tax_creditable(domain):
                        recoverable += line["%s_value" % domain]
            # Withholdings are an obligation to the Fisco, not a reduction of
            # what the goods cost, so they are added back (fiscal_amount_total
            # already excludes them). Per unit, not the line total.
            quantity = line.quantity or 1.0
            cost = line.fiscal_amount_total + line.amount_tax_withholding - recoverable
            line.cost_unit = cost / quantity
