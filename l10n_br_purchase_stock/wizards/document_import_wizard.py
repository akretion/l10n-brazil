# Copyright 2026 Akretion (Raphaël Valyi <raphael.valyi@akretion.com.br>)
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import models


class DocumentImportWizard(models.TransientModel):
    _inherit = "l10n_br_fiscal.document.import.wizard"

    def _post_import_move_link(self, move):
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
        result = super()._post_import_move_link(move)
        for line in move.invoice_line_ids.filtered(
            lambda line: not line.purchase_line_id and line.product_id
        ):
            purchase_line = self._l10n_br_purchase_line_from_receipts(move, line)
            if purchase_line:
                line.purchase_line_id = purchase_line
        return result

    def _l10n_br_purchase_line_from_receipts(self, move, line):
        """The single order line behind the vendor's receipts for that product."""
        empty = self.env["purchase.order.line"].browse()
        stock_moves = self.env["stock.move"].search(
            [
                ("purchase_line_id", "!=", False),
                ("product_id", "=", line.product_id.id),
                ("company_id", "=", move.company_id.id),
                ("state", "not in", ("cancel",)),
                ("picking_id.partner_id", "=", move.partner_id.id),
            ]
        )
        candidates = stock_moves.purchase_line_id.filtered(
            lambda purchase_line: purchase_line.order_id.state in ("purchase", "done")
            and purchase_line.product_id == line.product_id
            and purchase_line.qty_invoiced < purchase_line.product_uom_qty
        )
        return candidates if len(candidates) == 1 else empty
