# Copyright 2026 Akretion (Raphaël Valyi <raphael.valyi@akretion.com.br>)
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import models

# Size of the fiscal field carrying the order reference (xPed).
PARTNER_ORDER_SIZE = 32


def line_at_position(order_lines, position):
    """The order line sitting at the 1-based ``position`` of the order.

    ``nItemPed`` is the position of an item inside the supplier document, and
    the fiscal import carries it (or the position of the order line the
    operator picked as match source) in ``partner_order_line``. Positions
    follow ``(sequence, id)``, not the raw insertion order, and skip the
    section and note lines: those are not items of a document, counting them
    would shift every position after them. Same rule as the SQL expression of
    ``l10n_br_purchase_stock`` and the match candidate view of
    ``l10n_br_fiscal_edi_import_match``.

    Returns None when the position is out of range.
    """
    items = [line for line in order_lines if not line.display_type]
    items.sort(key=lambda line: (line.sequence, line.id))
    if 1 <= position <= len(items):
        return items[position - 1]
    return None


class DocumentImportWizard(models.TransientModel):
    _inherit = "l10n_br_fiscal.document.import.wizard"

    def _post_import_move_link(self, move):
        """Link the imported bill lines to the order lines they answer.

        Core ``purchase`` resolves ``order.invoice_ids`` — and with it the
        billing status of the order, the quantity invoiced of each line and
        the "Bills" smart button — from ``account.move.line.purchase_line_id``.
        A bill converted from the order inherits that link from the
        conversion, but the bill created from the supplier XML arrives with
        none: the order then shows no bill at all, and importing the document
        over a converted draft leaves the order waiting for a bill that it
        already has.

        The reference to rebuild it is already on the imported lines: the
        canonical ``(partner_order, partner_order_line)`` the fiscal import
        writes from the document xPed/nItemPed or from the match source the
        operator picked, i.e. the order name and the 1-based position of its
        line. Only unambiguous matches are linked — one confirmable order for
        that vendor under that name, a line at that position, and the same
        product on both sides: guessing would corrupt the quantity invoiced
        of the order.
        """
        for line in move.invoice_line_ids.filtered(
            lambda line: not line.purchase_line_id and line.product_id
        ):
            purchase_line = self._l10n_br_purchase_line_for_bill_line(move, line)
            if purchase_line:
                line.purchase_line_id = purchase_line
        return super()._post_import_move_link(move)

    def _l10n_br_purchase_line_for_bill_line(self, move, line):
        """The order line an imported bill line was bought on, if unambiguous."""
        empty = self.env["purchase.order.line"].browse()
        reference = (line.partner_order or "").strip()[:PARTNER_ORDER_SIZE]
        position = (line.partner_order_line or "").strip()
        if not reference or not position.isdigit():
            return empty
        order = self.env["purchase.order"].search(
            [
                ("name", "=", reference),
                ("partner_id", "=", move.partner_id.id),
                ("company_id", "=", move.company_id.id),
                ("state", "in", ("purchase", "done")),
            ]
        )
        if len(order) != 1:
            return empty
        purchase_line = line_at_position(order.order_line, int(position))
        if not purchase_line or purchase_line.product_id != line.product_id:
            return empty
        return purchase_line
