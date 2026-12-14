# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields, models
from odoo.exceptions import ValidationError


class DocumentLineMixin(models.AbstractModel):
    """Manual creditability override with a legal basis.

    Lives here (not in l10n_br_fiscal) because the reason model, its
    validation, its UI and the spreadsheet escape hatch are expected to grow;
    the core resolver/cost_unit stay small and stable in l10n_br_fiscal.
    """

    _inherit = "l10n_br_fiscal.document.line.mixin"

    creditability_reason_id = fields.Many2one(
        comodel_name="l10n_br_fiscal.creditability.reason",
        string="Creditability Reason",
    )

    def _set_manual_cost(self, cost_unit, reason=None):
        """Manual override with provenance: survives recompute, in-force reason.

        Shared by the form and by the spreadsheet escape hatch (which stamps
        origin "spreadsheet" instead of "manual").
        """
        self.ensure_one()
        if reason and not reason._is_in_force():
            raise ValidationError(
                self.env._(
                    "The creditability reason %(r)s is not in force.",
                    r=reason.code,
                )
            )
        self.write(
            {
                "cost_unit": cost_unit,
                "creditability_origin": "manual",
                "creditability_reason_id": reason.id if reason else False,
            }
        )
