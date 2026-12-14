# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import models


class AccountMoveLine(models.Model):
    """Bill posting under creditability (custo líquido de aquisição).

    When a company books by creditability (``net_cost_enabled``), a supplier
    line is posted so that:

    - the stock/cost account carries the NET acquisition cost (gross + the
      taxes the resolver says are NOT creditable), and
    - each creditable tax posts to its own credit account (a receivable
      against the Fisco).

    No bridge account, and the credit counterpart is never a revenue-deduction
    account — the two defects of Mileo's #5769. The wiring point is the
    posting / ``_compute_all_tax``: non-creditable tax amounts are folded into
    the product line's balance and their tax lines carry zero; creditable ones
    keep their lines on the credit account. This helper is the single source
    of truth for that split, so the posting and any report read it from one
    place.
    """

    _inherit = "account.move.line"

    def _creditability_map(self):
        """The per-tax-per-line answer, from the fiscal line's resolver."""
        self.ensure_one()
        fiscal_line = self.fiscal_document_line_id
        if not fiscal_line:
            return {}
        return fiscal_line._get_tax_creditability_map()

    def _net_cost_split(self):
        """Return ``(cost, {tax_domain: credit_amount})`` for this line.

        ``cost`` is the line's TOTAL net acquisition cost (gross +
        non-creditable taxes + withholdings); the credits are the taxes the
        company recovers. The caller debits ``cost`` to the stock/cost account
        and each credit to the tax's credit account; ``cost + sum(credits)``
        equals the line's document total + withholdings.

        When the move has no fiscal line, or the company does not book by
        creditability, returns ``(self.balance, {})`` — behaviour unchanged.
        """
        self.ensure_one()
        fiscal_line = self.fiscal_document_line_id
        if not fiscal_line:
            return self.balance, {}
        company = self.move_id.company_id or self.company_id
        if not company._books_entry_by_creditability():
            return self.balance, {}
        if fiscal_line.creditability_origin in ("manual", "spreadsheet"):
            # Manual/spreadsheet net cost is authoritative (it survives the
            # recompute, see _compute_cost_unit): the recoverable part is folded
            # into the manual decision and is not attributed per tax.
            return fiscal_line.cost_unit * (fiscal_line.quantity or 1.0), {}
        if fiscal_line.creditability_origin == "undetermined":
            # Valuate gross, never understating the cost (same fail-safe as
            # _compute_cost_unit): no subtraction, no credits.
            return (
                fiscal_line.fiscal_amount_total + fiscal_line.amount_tax_withholding,
                {},
            )
        creditability = fiscal_line._get_tax_creditability_map()
        recoverable = 0.0
        credits = {}
        for domain, disposition in creditability.items():
            value = fiscal_line["%s_value" % domain] or 0.0
            if disposition == "credit":
                credits[domain] = value
                recoverable += value
        cost = (
            fiscal_line.fiscal_amount_total
            + fiscal_line.amount_tax_withholding
            - recoverable
        )
        return cost, credits
