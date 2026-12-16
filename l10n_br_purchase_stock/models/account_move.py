# Copyright 2026 Akretion (Raphaël Valyi <raphael.valyi@akretion.com.br>)
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import models


class AccountMove(models.Model):
    _inherit = "account.move"

    def _post_import_move_link(self, fiscal_document):
        """Fall back to the receptions when the document carries no reference.

        Most Brazilian suppliers leave xPed/nItemPed empty, so the imported
        lines carry no order reference and the explicit link done by
        ``l10n_br_purchase`` finds nothing to work with. The reception is the
        other trace of the order: every stock move created from a purchase
        order carries its ``purchase_line_id``, and the open (or just
        received) receipts of the vendor are exactly the candidates the bill
        matching works with.

        A line is linked when its product sits on the receipts of that vendor
        under a SINGLE order line that still has something to invoice — two
        orders for the same product is a real situation (a second order placed
        while the first was in transit) and guessing there would corrupt the
        invoiced quantity and the billing status of the wrong order. The
        operator keeps the last word: matching the receipt by hand in the
        Bill Matching view then tells which order it was.
        """
        res = super()._post_import_move_link(fiscal_document)
        for move in self.filtered(
            lambda move: move.move_type in ("in_invoice", "in_refund")
        ):
            move._link_imported_purchase_lines_from_receipts()
        return res

    def _link_imported_purchase_lines_from_receipts(self):
        """Link the imported bill lines still without an order line."""
        self.ensure_one()
        used = self.invoice_line_ids.mapped("purchase_line_id")
        for line in self.invoice_line_ids.filtered(
            lambda line: line.display_type == "product"
            and not line.purchase_line_id
            and line.product_id
        ):
            purchase_line = self._l10n_br_purchase_line_from_receipts(line)
            if purchase_line and purchase_line not in used:
                line.purchase_line_id = purchase_line
                used |= purchase_line

    def _l10n_br_purchase_line_from_receipts(self, line):
        """The single order line behind the vendor's receipts for that product."""
        self.ensure_one()
        empty = self.env["purchase.order.line"].browse()
        stock_moves = self.env["stock.move"].search(
            [
                ("purchase_line_id", "!=", False),
                ("product_id", "=", line.product_id.id),
                ("company_id", "=", self.company_id.id),
                ("state", "not in", ("cancel",)),
                ("picking_id.partner_id", "=", self.partner_id.id),
            ]
        )
        candidates = stock_moves.purchase_line_id.filtered(
            lambda purchase_line: purchase_line.order_id.state in ("purchase", "done")
            and purchase_line.product_id == line.product_id
            and purchase_line.qty_invoiced < purchase_line.product_qty
        )
        return candidates if len(candidates) == 1 else empty
