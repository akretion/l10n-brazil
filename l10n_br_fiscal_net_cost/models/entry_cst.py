# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields, models

from odoo.addons.l10n_br_fiscal.constants.fiscal import (
    TAX_DOMAIN_CBS,
    TAX_DOMAIN_COFINS,
    TAX_DOMAIN_IBS,
    TAX_DOMAIN_ICMS,
    TAX_DOMAIN_IPI,
    TAX_DOMAIN_PIS,
)

# tax_domain -> the Many2one field holding the counterparty's (entry) CST.
ENTRY_CST_FIELDS = {
    TAX_DOMAIN_ICMS: "entry_icms_cst_id",
    TAX_DOMAIN_IPI: "entry_ipi_cst_id",
    TAX_DOMAIN_PIS: "entry_pis_cst_id",
    TAX_DOMAIN_COFINS: "entry_cofins_cst_id",
    TAX_DOMAIN_IBS: "entry_ibs_cst_id",
    TAX_DOMAIN_CBS: "entry_cbs_cst_id",
}


class DocumentLineMixin(models.AbstractModel):
    """Counterparty's (entry) CST — the reference the creditability resolver reads.

    Creditability is judged by the CST the SUPPLIER declared on the document,
    not the buyer's own operation CST: l10n_br_fiscal recomputes the *_cst_id
    fields from the buyer's fiscal operation line, which can differ from what
    the supplier declared. This module adds the entry_*_cst_id fields and makes
    _get_creditability_cst prefer them.

    The import wiring (_capture_entry_cst, called from l10n_br_nfe /
    l10n_br_fiscal_edi BEFORE the buyer's operation recompute) is the next
    step: this module owns the seam and the resolver preference, not the NF-e
    import itself.

    Note on ordering: this module imports entry_cst AFTER rtc, so this
    override is outer (runs first) for EVERY domain — the entry CST is
    preferred for legacy (icms/ipi/pis/cofins) and RTC (ibs/cbs) alike.
    super() then falls back to the RTC override (ibs/cbs) or the core
    (legacy). The cClassTrib refinement still waits on #5707.
    """

    _inherit = "l10n_br_fiscal.document.line.mixin"

    entry_icms_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry ICMS CST"
    )
    entry_ipi_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry IPI CST"
    )
    entry_pis_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry PIS CST"
    )
    entry_cofins_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry COFINS CST"
    )
    entry_ibs_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry IBS CST"
    )
    entry_cbs_cst_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.cst", string="Entry CBS CST"
    )

    def _get_creditability_cst(self, tax_domain):
        entry_field = ENTRY_CST_FIELDS.get(tax_domain)
        if entry_field and self[entry_field]:
            return self[entry_field]
        return super()._get_creditability_cst(tax_domain)

    def _capture_entry_cst(self):
        """Snapshot the counterparty's CST into entry_*_cst_id.

        Called at import time, before the buyer's operation recompute can
        overwrite the *_cst_id fields. Idempotent: only fills fields that are
        still empty, so a re-import never clobbers an already captured value.
        """
        for line in self:
            values = {}
            for domain, entry_field in ENTRY_CST_FIELDS.items():
                if not line[entry_field]:
                    cst = line[f"{domain}_cst_id"]
                    if cst:
                        values[entry_field] = cst.id
            if values:
                line.write(values)
        return True
