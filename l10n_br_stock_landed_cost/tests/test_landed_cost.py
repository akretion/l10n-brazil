# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.exceptions import ValidationError
from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "net_cost")
class TestStockLandedCost(TransactionCase):
    """The ADD side never carries a recoverable tax: those are credits the net
    cost engine already subtracted, and adding them again would double-count."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.ii_product = cls.env["product.product"].create(
            {"name": "Imposto de Importação (II)", "type": "service"}
        )
        cls.cost = cls.env["stock.landed.cost"].new({})

    def test_non_recoverable_charge_prepared(self):
        vals = self.cost._prepare_import_landed_cost_line_vals(
            [
                {
                    "name": "Imposto de Importação",
                    "product_id": self.ii_product.id,
                    "price_unit": 1200.0,
                    "split_method": "equal",
                    "tax_domain": None,
                }
            ]
        )
        self.assertEqual(len(vals), 1)
        self.assertEqual(vals[0]["product_id"], self.ii_product.id)
        self.assertEqual(vals[0]["price_unit"], 1200.0)
        self.assertEqual(vals[0]["split_method"], "equal")

    def test_recoverable_tax_charge_refused(self):
        with self.assertRaises(ValidationError):
            self.cost._prepare_import_landed_cost_line_vals(
                [
                    {
                        "name": "ICMS",
                        "product_id": self.ii_product.id,
                        "price_unit": 100.0,
                        "tax_domain": "icms",
                    }
                ]
            )
