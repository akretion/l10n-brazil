# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import tagged

from .common import AccountMoveBRCommon


@tagged("post_install", "-at_install", "net_cost")
class TestNetCostReconciliation(AccountMoveBRCommon):
    """Architecture §16.2: the bill's cost split equals the valuation net cost.

    The valuation layer (via ``stock.move._get_price_unit`` → ``cost_unit``)
    and the bill posting (``_net_cost_split``) must agree on the net cost,
    otherwise the Stock Input (received-not-billed) interim account never
    clears under Anglo-Saxon accounting.
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data["company"]
        cls.company.write(
            {
                "tax_framework": "3",
                "profit_calculation": "real",
                "is_industry": True,
                "net_cost_enabled": True,
            }
        )
        cls.operation = cls.env.ref("l10n_br_fiscal.fo_compras")
        cls.operation.deductible_taxes = True
        # The CST creditability data file is a placeholder (architecture §11.2):
        # mark every CST creditable so the resolver's CST gate is not vacuous.
        cls.env["l10n_br_fiscal.cst"].sudo().search([]).write(
            {"default_creditable_tax": True}
        )

    def _purchase_line(self):
        move = self.init_invoice(
            "in_invoice",
            products=[self.product_a],
            document_type=self.env.ref("l10n_br_fiscal.document_55"),
            fiscal_operation=self.operation,
            fiscal_operation_lines=[
                self.env.ref("l10n_br_fiscal.fo_compras_compras_comercializacao")
            ],
            document_serie="1",
            document_number="4242",
        )
        line = move.invoice_line_ids.filtered(lambda l: l.product_id)[:1]
        self.assertTrue(line, "the purchase move has a product line")
        self.assertTrue(
            line.fiscal_document_line_id, "the product line has a fiscal line"
        )
        return line

    def test_split_matches_cost_unit_and_totals(self):
        line = self._purchase_line()
        fiscal_line = line.fiscal_document_line_id
        creditability = fiscal_line._get_tax_creditability_map()
        cost, credits = line._net_cost_split()
        total = fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding
        # the test must exercise a real subtraction, not be vacuous
        self.assertIn(
            "credit",
            creditability.values(),
            "expected at least one recoverable tax, got %s" % creditability,
        )
        self.assertGreater(sum(credits.values()), 0.0, "a recoverable amount exists")
        # bill-posted cost == valuation net cost (per unit x quantity)
        self.assertAlmostEqual(
            cost, fiscal_line.cost_unit * (fiscal_line.quantity or 1.0), places=2
        )
        # cost + credits == document total + withholdings (balance identity)
        self.assertAlmostEqual(cost + sum(credits.values()), total, places=2)

    def test_manual_override_flows_through_to_the_split(self):
        line = self._purchase_line()
        fiscal_line = line.fiscal_document_line_id
        fiscal_line.write({"creditability_origin": "manual", "cost_unit": 123.45})
        cost, credits = line._net_cost_split()
        self.assertAlmostEqual(
            cost, 123.45 * (fiscal_line.quantity or 1.0), places=2
        )
        self.assertFalse(credits, "a manual override is not attributed per tax")

    def test_undetermined_values_gross(self):
        line = self._purchase_line()
        fiscal_line = line.fiscal_document_line_id
        fiscal_line.write({"creditability_origin": "undetermined"})
        cost, credits = line._net_cost_split()
        total = fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding
        self.assertAlmostEqual(cost, total, places=2)
        self.assertFalse(credits, "undetermined subtracts nothing")

    def test_unconditional_discount_reduces_net_cost_and_credit(self):
        """desconto incondicional shrinks the taxable base, so both the document
        total and the recoverable credit drop. The total drops by MORE than the
        raw discount, because the tax on the discount is removed too — that is
        what "incondicional" means fiscally (a condicional discount would leave
        the taxes untouched). The §16.2 invariant still holds with the discount.
        """
        line = self._purchase_line()
        fiscal_line = line.fiscal_document_line_id
        gross_total = fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding
        gross_cost, gross_credits = line._net_cost_split()
        gross_recoverable = sum(gross_credits.values())

        fiscal_line.discount_value = 100.0

        total = fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding
        cost, credits = line._net_cost_split()
        recoverable = sum(credits.values())

        self.assertLess(total, gross_total, "discount lowers the document total")
        self.assertGreater(
            gross_total - total,
            100.0,
            "the tax on the discounted base is also removed",
        )
        self.assertLess(
            recoverable, gross_recoverable, "the recoverable credit shrinks"
        )
        self.assertAlmostEqual(
            cost, fiscal_line.cost_unit * (fiscal_line.quantity or 1.0), places=2
        )
        self.assertAlmostEqual(cost + recoverable, total, places=2)
        self.assertLess(cost, gross_cost, "the net cost drops")

    def test_discount_is_not_double_subtracted_as_a_credit(self):
        """The discount is already inside fiscal_amount_total as a base
        reduction; the resolver must not subtract it a second time as if it
        were a recoverable tax."""
        line = self._purchase_line()
        fiscal_line = line.fiscal_document_line_id
        fiscal_line.discount_value = 100.0
        total = fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding
        cost, credits = line._net_cost_split()
        self.assertNotIn("discount", credits, "the discount is not a tax credit")
        self.assertAlmostEqual(cost + sum(credits.values()), total, places=2)
