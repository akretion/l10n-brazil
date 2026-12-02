# Copyright (C) 2026  Raphaël Valyi - Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

import unittest

from odoo import Command
from odoo.tests import TransactionCase


class FakeXmlLine:
    """The hints a document prints on one of its items.

    The engine reads them through attribute access, so any document layout can
    be passed; this is the minimal shape it needs.
    """

    def __init__(self, xped="", nitemped="", cprod="", ean="", quantity=None):
        self.xPed = xped
        self.nItemPed = nitemped
        self.cProd = cprod
        self.cEANTrib = ean
        self.qCom = quantity


class ImportMatchTest(TransactionCase):
    """Rules of the match service, without any document layout involved."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        if cls.env.get("purchase.order.line") is None:
            raise unittest.SkipTest("purchase is not installed")
        cls.company = cls.env.company
        cls.vendor = cls.env["res.partner"].create({"name": "Supplier"})
        cls.product_a = cls.env["product.product"].create(
            {"name": "Product A", "detailed_type": "product", "default_code": "AAA"}
        )
        cls.product_b = cls.env["product.product"].create(
            {"name": "Product B", "detailed_type": "product", "default_code": "BBB"}
        )
        cls.service = cls.env["l10n_br_fiscal.document.import.match"]

    def _create_order(self, partner_ref, products, section=False):
        lines = []
        if section:
            lines.append(
                Command.create({"display_type": "line_section", "name": "Section"})
            )
        for product in products:
            lines.append(
                Command.create(
                    {
                        "product_id": product.id,
                        "product_qty": 10.0,
                        "price_unit": 5.0,
                    }
                )
            )
        order = self.env["purchase.order"].create(
            {
                "partner_id": self.vendor.id,
                "partner_ref": partner_ref,
                "order_line": lines,
            }
        )
        order.button_confirm()
        return order

    def _items(self, order):
        return order.order_line.filtered(lambda line: not line.display_type)

    def test_reference_is_read_on_its_digits(self):
        """The supplier prints the reference its own way, we match the digits."""
        order = self._create_order("ACME/OC/26/40795", self.product_a)
        xml_line = FakeXmlLine(xped="26/40795")
        po_line = self.service.match_po_line(self.company, self.vendor, xml_line)
        self.assertEqual(po_line, self._items(order))

    def test_nitemped_is_a_position_among_the_items(self):
        """A section does not consume a position, so nItemPed 2 is product B."""
        order = self._create_order(
            "ACME/OC/26/40800", self.product_a | self.product_b, section=True
        )
        xml_line = FakeXmlLine(xped="ACME/OC/26/40800", nitemped="2")
        po_line = self.service.match_po_line(self.company, self.vendor, xml_line)
        self.assertEqual(po_line.product_id, self.product_b)
        self.assertEqual(self._items(order)[1], po_line)

    def test_ambiguous_reference_leaves_no_match(self):
        """Two orders with the same reference: the operator decides."""
        self._create_order("ACME/OC/26/40801", self.product_a)
        self._create_order("ACME/OC/26/40801", self.product_a)
        xml_line = FakeXmlLine(xped="ACME/OC/26/40801")
        po_line = self.service.match_po_line(self.company, self.vendor, xml_line)
        self.assertFalse(po_line)

    def test_a_single_candidate_is_preselected(self):
        order = self._create_order("ACME/OC/26/40802", self.product_a)
        candidate = self.service.match_candidate(
            self.company, self.vendor, FakeXmlLine(), self.product_a
        )
        self.assertEqual(len(candidate), 1)
        self.assertEqual(candidate.po_ref, order.name)
        self.assertEqual(candidate.po_line_id, self._items(order).id)

    def test_two_open_lines_are_not_preselected(self):
        """Ambiguity is not guessed: two open lines, no preselection."""
        self._create_order("ACME/OC/26/40803", self.product_a)
        self._create_order("ACME/OC/26/40804", self.product_a)
        candidate = self.service.match_candidate(
            self.company, self.vendor, FakeXmlLine(), self.product_a
        )
        self.assertFalse(candidate)

    def test_a_fully_invoiced_line_stops_competing(self):
        order = self._create_order("ACME/OC/26/40805", self.product_a)
        item = self._items(order)
        item.qty_invoiced = item.product_qty
        candidate = self.service.match_candidate(
            self.company, self.vendor, FakeXmlLine(), self.product_a
        )
        self.assertFalse(candidate)
