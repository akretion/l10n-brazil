# Copyright (C) 2026-Today - Arjun Garg.
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

from odoo.tests import tagged

from .common import CNABTestCommon


@tagged("post_install", "-at_install")
class TestSplitPaymentApportionmentCriterion(CNABTestCommon):
    """Acceptance criterion for the IBS/CBS apportionment between installments.

    The IBS/CBS informed per title (Segmento X-03) is rejected by the
    remittance layer when a share is negative, so the apportionment of a
    fiscal document's totals between the installments of an invoice must
    satisfy, for every schedule, one single criterion - regardless of the
    allocation strategy or tie-breaking chosen by the implementation:

    - every installment's IBS and CBS share is a nonnegative whole-cent
      amount;
    - the shares sum exactly to the document's separate IBS and CBS totals;
    - the combined IBS+CBS of an installment does not exceed its nominal
      amount;
    - every installment is retained (no title is dropped).

    The schedules below are the two maturity orders of the same R$ 22.00
    invoice (document totals IBS R$ 0.02 / CBS R$ 0.20): the smallest
    installment (R$ 0.22) last, which the original implementation turns
    into IBS -0.01 / CBS -0.01 on that installment, and the same smallest
    installment first, which is the control and must pass on any
    implementation. The totals are informed by parameter, as in
    test_payment_line_split_payment_apportionment, so the test does not
    depend on the l10n_br_fiscal module.
    """

    TOTAL_IBS_VALUE = 0.02
    TOTAL_CBS_VALUE = 0.20
    SCHEDULE_SMALLEST_LAST = [7.26, 7.26, 7.26, 0.22]
    SCHEDULE_SMALLEST_FIRST = [0.22, 7.26, 7.26, 7.26]
    # Brazil 03 case A schedule (six equal installments of a R$ 600.00
    # invoice, document totals IBS R$ 0.04 / CBS R$ 0.36)
    CASE_A_AMOUNTS = [100.0, 100.0, 100.0, 100.0, 100.0, 100.0]
    CASE_A_TOTAL_IBS_VALUE = 0.04
    CASE_A_TOTAL_CBS_VALUE = 0.36

    def _make_schedule_invoice(self, ref, amounts):
        """Post an invoice whose receivables follow the given amounts.

        All installments but the last one are fixed amounts of a payment
        term; the last one is the balance, so the maturity order of the
        receivables is exactly the order of ``amounts``.
        """
        term_lines = [
            (0, 0, {"value": "fixed", "value_amount": amount, "days": 31 + 29 * index})
            for index, amount in enumerate(amounts[:-1])
        ]
        term_lines.append(
            (0, 0, {"value": "balance", "days": 31 + 29 * (len(amounts) - 1)})
        )
        payment_term = self.env["account.payment.term"].create(
            {"name": ref, "line_ids": term_lines}
        )
        invoice = self.env["account.move"].create(
            {
                "move_type": "out_invoice",
                "partner_id": self.partner_a.id,
                "invoice_date": "2027-01-15",
                "invoice_payment_term_id": payment_term.id,
                "ref": ref,
                "invoice_line_ids": [
                    (
                        0,
                        0,
                        {
                            "product_id": self.product_a.id,
                            "quantity": 1.0,
                            "price_unit": sum(amounts),
                            "account_id": self.income_products_account.id,
                            "tax_ids": [(6, 0, [])],
                        },
                    )
                ],
            }
        )
        invoice.action_post()
        self.assertEqual(invoice.state, "posted")
        return invoice

    def _installments(self, invoice):
        return invoice.line_ids.filtered(
            lambda line: line.account_id.account_type == "asset_receivable"
        ).sorted("date_maturity")

    def _shares_cents(self, invoice, total_ibs_value, total_cbs_value):
        """(installment, ibs_cents, cbs_cents) per installment, in order."""
        shares = []
        for installment in self._installments(invoice):
            ibs_value, cbs_value = installment._split_payment_apportionment_values(
                total_ibs_value, total_cbs_value
            )
            for tax, value in (("IBS", ibs_value), ("CBS", cbs_value)):
                self.assertAlmostEqual(
                    value * 100,
                    round(value * 100),
                    places=6,
                    msg=f"{invoice.ref}: {tax} share {value} of installment "
                    f"{installment.date_maturity} is not a whole-cent amount",
                )
            shares.append(
                (installment, round(ibs_value * 100), round(cbs_value * 100))
            )
        return shares

    def _assert_tax_criterion(self, ref, amounts, total_value, tax):
        """Nonnegative whole cents summing exactly to the document total."""
        invoice = self._make_schedule_invoice(ref, amounts)
        # The shares are computed once, with both document totals, as the
        # payment line preparation does; only the assertions are per tax.
        shares = self._shares_cents(
            invoice, self.TOTAL_IBS_VALUE, self.TOTAL_CBS_VALUE
        )
        position = 0 if tax == "IBS" else 1
        cents = [share[1 + position] for share in shares]
        for index, value_cents in enumerate(cents):
            self.assertGreaterEqual(
                value_cents,
                0,
                f"{ref}: negative {tax} share of {value_cents} cents on "
                f"installment {index + 1} of {len(cents)} "
                f"(amounts {[s[0].amount_currency for s in shares]}): "
                f"the full {tax} shares are {cents} cents",
            )
        self.assertEqual(
            sum(cents),
            round(total_value * 100),
            f"{ref}: {tax} shares {cents} cents do not sum to the document "
            f"total of {round(total_value * 100)} cents",
        )

    def test_smallest_last_ibs_shares(self):
        """IBS criterion on the smallest-installment-last schedule."""
        self._assert_tax_criterion(
            "B05-L-IBS",
            self.SCHEDULE_SMALLEST_LAST,
            self.TOTAL_IBS_VALUE,
            "IBS",
        )

    def test_smallest_last_cbs_shares(self):
        """CBS criterion on the smallest-installment-last schedule."""
        self._assert_tax_criterion(
            "B05-L-CBS",
            self.SCHEDULE_SMALLEST_LAST,
            self.TOTAL_CBS_VALUE,
            "CBS",
        )

    def test_schedules_retention_and_combined_cap(self):
        """Every title retained; combined IBS+CBS within the nominal amount."""
        for ref, amounts in (
            ("B05-L-CAP", self.SCHEDULE_SMALLEST_LAST),
            ("B05-F-CAP", self.SCHEDULE_SMALLEST_FIRST),
        ):
            invoice = self._make_schedule_invoice(ref, amounts)
            installments = self._installments(invoice)
            self.assertEqual(
                len(installments),
                len(amounts),
                f"{ref}: installments were dropped: expected {len(amounts)} "
                f"titles, found {len(installments)}",
            )
            self.assertEqual(
                installments.mapped("amount_currency"),
                amounts,
                f"{ref}: installment amounts changed: "
                f"{installments.mapped('amount_currency')} != {amounts}",
            )
            shares = self._shares_cents(
                invoice, self.TOTAL_IBS_VALUE, self.TOTAL_CBS_VALUE
            )
            self.assertEqual(len(shares), len(amounts))
            for installment, ibs_cents, cbs_cents in shares:
                self.assertLessEqual(
                    ibs_cents + cbs_cents,
                    round(installment.amount_currency * 100),
                    f"{ref}: combined IBS+CBS of {ibs_cents + cbs_cents} "
                    f"cents exceeds the nominal amount of installment "
                    f"{installment.date_maturity} "
                    f"({installment.amount_currency})",
                )

    def test_smallest_first_control(self):
        """Control: the smallest-installment-first schedule passes in full."""
        invoice = self._make_schedule_invoice(
            "B05-F", self.SCHEDULE_SMALLEST_FIRST
        )
        shares = self._shares_cents(
            invoice, self.TOTAL_IBS_VALUE, self.TOTAL_CBS_VALUE
        )
        self.assertEqual(len(shares), len(self.SCHEDULE_SMALLEST_FIRST))
        for installment, ibs_cents, cbs_cents in shares:
            self.assertGreaterEqual(
                ibs_cents,
                0,
                f"B05-F: negative IBS share of {ibs_cents} cents on "
                f"installment {installment.date_maturity}",
            )
            self.assertGreaterEqual(
                cbs_cents,
                0,
                f"B05-F: negative CBS share of {cbs_cents} cents on "
                f"installment {installment.date_maturity}",
            )
            self.assertLessEqual(
                ibs_cents + cbs_cents,
                round(installment.amount_currency * 100),
            )
        self.assertEqual(
            sum(share[1] for share in shares),
            round(self.TOTAL_IBS_VALUE * 100),
            "B05-F: IBS shares do not sum to the document total",
        )
        self.assertEqual(
            sum(share[2] for share in shares),
            round(self.TOTAL_CBS_VALUE * 100),
            "B05-F: CBS shares do not sum to the document total",
        )

    def test_case_a_six_installments(self):
        """Brazil 03 case A schedule under the same criterion (both taxes)."""
        invoice = self._make_schedule_invoice("B05-A", self.CASE_A_AMOUNTS)
        shares = self._shares_cents(
            invoice, self.CASE_A_TOTAL_IBS_VALUE, self.CASE_A_TOTAL_CBS_VALUE
        )
        self.assertEqual(len(shares), len(self.CASE_A_AMOUNTS))
        for installment, ibs_cents, cbs_cents in shares:
            self.assertGreaterEqual(
                ibs_cents,
                0,
                f"B05-A: negative IBS share of {ibs_cents} cents on "
                f"installment {installment.date_maturity}: the full IBS "
                f"shares are {[s[1] for s in shares]} cents",
            )
            self.assertGreaterEqual(
                cbs_cents,
                0,
                f"B05-A: negative CBS share of {cbs_cents} cents on "
                f"installment {installment.date_maturity}: the full CBS "
                f"shares are {[s[2] for s in shares]} cents",
            )
            self.assertLessEqual(
                ibs_cents + cbs_cents,
                round(installment.amount_currency * 100),
            )
        self.assertEqual(
            sum(share[1] for share in shares),
            round(self.CASE_A_TOTAL_IBS_VALUE * 100),
            "B05-A: IBS shares do not sum to the document total",
        )
        self.assertEqual(
            sum(share[2] for share in shares),
            round(self.CASE_A_TOTAL_CBS_VALUE * 100),
            "B05-A: CBS shares do not sum to the document total",
        )
