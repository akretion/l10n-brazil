# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import Command
from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "net_cost")
class TestNetCostManual(TransactionCase):
    """The manual override writes cost_unit with provenance and rejects an
    out-of-force reason (sadamo's finding on Mileo's #5764)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.ref("l10n_br_base.empresa_lucro_presumido")
        cls.reason = cls.env["l10n_br_fiscal.creditability.reason"].create(
            {
                "code": "POC",
                "name": "POC reason",
                "legal_basis": "POC",
            }
        )
        cls.line = cls.env["l10n_br_fiscal.document.line"].new(
            {
                "company_id": cls.company.id,
                "fiscal_amount_total": 1000.0,
            }
        )

    def test_manual_cost_stamps_origin_and_reason(self):
        self.line._set_manual_cost(123.45, self.reason)
        self.assertEqual(self.line.cost_unit, 123.45)
        self.assertEqual(self.line.creditability_origin, "manual")
        self.assertEqual(self.line.creditability_reason_id, self.reason)

    def test_out_of_force_reason_is_rejected(self):
        self.reason.date_start = "2030-01-01"
        with self.assertRaises(ValidationError):
            self.line._set_manual_cost(123.45, self.reason)

    def test_manual_cost_without_reason(self):
        self.line._set_manual_cost(123.45)
        self.assertEqual(self.line.cost_unit, 123.45)
        self.assertEqual(self.line.creditability_origin, "manual")
        self.assertFalse(self.line.creditability_reason_id)
