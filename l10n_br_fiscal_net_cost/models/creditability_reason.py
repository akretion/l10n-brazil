# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields, models


class CreditabilityReason(models.Model):
    _name = "l10n_br_fiscal.creditability.reason"
    _description = "Creditability Reason"
    _order = "code"

    code = fields.Char(required=True)
    name = fields.Char(required=True)
    legal_basis = fields.Char(string="Legal Basis")
    date_start = fields.Date(string="Valid From")
    date_end = fields.Date(string="Valid Until")
    active = fields.Boolean(default=True)

    _sql_constraints = [
        (
            "creditability_reason_code_uniq",
            "unique (code)",
            "A creditability reason with this code already exists.",
        )
    ]
    def _is_in_force(self, date=None):
        """True when ``date`` falls inside [date_start, date_end] (open ends ok).

        Called by the manual-override write path so an out-of-force reason is
        rejected instead of silently accepted (sadamo's finding on #5764).
        """
        date = date or fields.Date.context_today(self)
        if self.date_start and date < self.date_start:
            return False
        if self.date_end and date > self.date_end:
            return False
        return True
