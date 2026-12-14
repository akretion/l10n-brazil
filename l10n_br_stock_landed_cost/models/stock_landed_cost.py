# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo import fields, models
from odoo.exceptions import ValidationError


class StockLandedCost(models.Model):
    """Brazilian import landed costs: the ADD side of custo líquido.

    The net cost engine (``l10n_br_fiscal/models/net_cost.py``) owns the
    SUBTRACT side at receipt::

        cost_unit = (fiscal_amount_total + withholding - recoverable) / qty

    ``fiscal_amount_total`` already contains the supplier NF-e's freight,
    insurance and other charges (``_add_fields_to_amount``), so those are
    already inside ``cost_unit`` — the net cost engine must NOT be asked to
    re-handle them.

    This module handles the charges that are NOT on the supplier NF-e: import
    duty (II), SISCOMEX and despachante fees, which arrive on the DI / Duimp.
    It feeds them as landed-cost lines, which core ``stock_landed_costs``
    distributes onto the valuation layers AFTER receipt — so they stack on top
    of the net cost instead of fighting it.

    The one invariant that keeps the two sides from double-counting: a
    recoverable tax (ICMS/IPI/PIS/COFINS/IBS/CBS) is a CREDIT the net cost
    engine already subtracted, never a landed cost. ``_prepare_import_landed_cost_line_vals``
    refuses it.
    """

    _inherit = "stock.landed.cost"

    # Composition invariant, kept in sync with the net cost engine's
    # CREDITABLE_TAX_DOMAINS (l10n_br_fiscal.models.net_cost). The RTC
    # extension (l10n_br_fiscal_net_cost/models/rtc.py) appends ibs/cbs there;
    # this list mirrors it so the guard covers both. Extend it here if a new
    # recoverable tax is ever added.
    RECOVERABLE_TAX_DOMAINS = ("icms", "ipi", "pis", "cofins", "ibs", "cbs")

    fiscal_document_id = fields.Many2one(
        "l10n_br_fiscal.document",
        string="Fiscal Document",
        help="The import NF-e this landed cost completes. Its freight/"
        "insurance/other are already inside the goods' value (and the net "
        "cost); only the charges NOT on it (II, SISCOMEX, despachante) are "
        "added here.",
    )

    def _prepare_import_landed_cost_line_vals(self, charges):
        """Build ``stock.landed.cost.lines`` values from the import charges.

        ``charges`` is an iterable of dicts::

            {"name": "Imposto de Importação", "product_id": <id>,
             "price_unit": 1200.0, "split_method": "equal",
             "tax_domain": None}

        ``tax_domain`` is None for a real landed charge; it is set only to flag
        a charge that is actually a recoverable tax, which the net cost engine
        already subtracted at receipt and which must never be re-added here.

        The caller is the DI/Duimp module (e.g. Niled's
        ``niled_account_br.import.declaration``): it owns reading II/SISCOMEX/
        despachante from the declaration; this method owns the guard and the
        line shape. The loose coupling is deliberate — the DI model is
        customer-specific and does not belong in OCA l10n-brazil.
        """
        self.ensure_one()
        line_vals = []
        for charge in charges:
            tax_domain = charge.get("tax_domain")
            if tax_domain in self.RECOVERABLE_TAX_DOMAINS:
                raise ValidationError(
                    self.env._(
                        "%(tax)s is a recoverable tax: the net cost engine "
                        "already subtracts it at receipt, so it must not be "
                        "added again as a landed cost. Landed costs only carry "
                        "non-recoverable charges (II, SISCOMEX, freight).",
                        tax=tax_domain,
                    )
                )
            line_vals.append(
                {
                    "name": charge["name"],
                    "product_id": charge["product_id"],
                    "price_unit": charge["price_unit"],
                    "split_method": charge.get("split_method", "equal"),
                }
            )
        return line_vals
