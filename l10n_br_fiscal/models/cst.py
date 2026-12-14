# Copyright (C) 2018  Renato Lima - Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields, models

from ..constants.fiscal import FISCAL_IN_OUT_ALL


class CST(models.Model):
    _name = "l10n_br_fiscal.cst"
    _inherit = "l10n_br_fiscal.data.abstract"
    _order = "tax_domain, code"
    _description = "CST"

    code = fields.Char(size=4)

    cst_type = fields.Selection(
        selection=FISCAL_IN_OUT_ALL, string="Type", required=True
    )

    tax_group_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.tax.group",
        string="Fiscal Tax Group",
        required=True,
    )

    tax_domain = fields.Selection(
        related="tax_group_id.tax_domain",
        string="Tax Domain",
        store=True,
    )

    # Net acquisition cost: whether this CST, by nature, presumes the buyer
    # may take the tax as a credit. Residuals (e.g. ICMS 90, PIS/COFINS 98)
    # stay False: fail closed. The mapping lives in a separate data file
    # keyed by (code, tax_group), never rewritten into the CST CSV.
    default_creditable_tax = fields.Boolean(
        string="Creditable by Nature",
        default=False,
    )

    _sql_constraints = [
        (
            "l10n_br_fiscal_cst_code_tax_group_id_uniq",
            "unique (code, tax_group_id)",
            "CST already exists with this code!",
        )
    ]
