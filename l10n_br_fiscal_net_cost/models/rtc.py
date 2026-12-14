# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import models

from odoo.addons.l10n_br_fiscal.constants.fiscal import (
    TAX_DOMAIN_CBS,
    TAX_DOMAIN_IBS,
    TAX_FRAMEWORK_SIMPLES_ALL,
)


class DocumentLineMixin(models.AbstractModel):
    """RTC (IBS/CBS) creditability, loose-coupled to l10n_br_fiscal_rtc (#5707).

    The creditability reference for RTC is the IBS/CBS CST + cClassTrib read
    from the document, not the legacy CST. This lives in
    l10n_br_fiscal_net_cost and does NOT hard-depend on l10n_br_fiscal_rtc: it
    reads the CST fields that already exist on the mixin, and the
    cClassTrib/rtc_status refinement only activates when #5707's fields are
    present (fail closed otherwise).

    IS (Imposto Seletivo) is deliberately out of scope here: the mixin has no
    ``is_value``/``is_cst_id`` fields yet; add them before appending "is".
    """

    _inherit = "l10n_br_fiscal.document.line.mixin"

    # Appends RTC to the legacy set owned by l10n_br_fiscal. The list is
    # duplicated here on purpose: this module is the one that owns the RTC
    # extension, and _compute_cost_unit iterates whatever this resolves to.
    CREDITABLE_TAX_DOMAINS = (
        "icms", "ipi", "pis", "cofins",  # legacy (l10n_br_fiscal)
        "ibs", "cbs",  # RTC (this module)
    )

    def _creditable_tax_regime_gate(self, tax_domain):
        if tax_domain in (TAX_DOMAIN_IBS, TAX_DOMAIN_CBS):
            company = self._get_company()
            # Regular regime credits IBS/CBS; Simples only if it opted for the
            # regular regime (art. 41 §3 LC 214). TODO: read the company's
            # simples_ibs_cbs_regime instead of lumping all Simples together.
            return company.tax_framework not in TAX_FRAMEWORK_SIMPLES_ALL
        return super()._creditable_tax_regime_gate(tax_domain)

    def _creditable_tax_destination_gate(self, tax_domain):
        if tax_domain in (TAX_DOMAIN_IBS, TAX_DOMAIN_CBS):
            # Only the art. 57 "uso ou consumo pessoal" list vetoes; the legacy
            # "uso e consumo" veto does NOT carry over, and capital goods credit
            # immediately (art. 108/109). TODO: art. 57 data mapping.
            return True
        return super()._creditable_tax_destination_gate(tax_domain)

    def _get_creditability_cst(self, tax_domain):
        if tax_domain in (TAX_DOMAIN_IBS, TAX_DOMAIN_CBS):
            # Reference is the IBS/CBS CST. #5707 refines by cClassTrib + the
            # rtc_status when its fields are present (loose coupling, TODO).
            return {
                TAX_DOMAIN_IBS: self.ibs_cst_id,
                TAX_DOMAIN_CBS: self.cbs_cst_id,
            }.get(tax_domain)
        return super()._get_creditability_cst(tax_domain)
