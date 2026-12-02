# Copyright 2026 Akretion (Raphaël Valyi <raphael.valyi@akretion.com.br>)
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import TransactionCase

from ..wizards.document_import_wizard import line_at_position


class FakeOrderLine:
    """Just enough of a purchase.order.line for the position helper."""

    def __init__(self, line_id, sequence=10, display_type=False):
        self.id = line_id
        self.sequence = sequence
        self.display_type = display_type


class TestLineAtPosition(TransactionCase):
    """The nItemPed position of an order line inside its order."""

    def test_position_is_one_based(self):
        lines = [FakeOrderLine(1), FakeOrderLine(2), FakeOrderLine(3)]
        self.assertIs(line_at_position(lines, 1), lines[0])
        self.assertIs(line_at_position(lines, 3), lines[2])

    def test_sections_and_notes_are_not_items(self):
        lines = [
            FakeOrderLine(1),
            FakeOrderLine(2, display_type="line_section"),
            FakeOrderLine(3),
            FakeOrderLine(4, display_type="line_note"),
            FakeOrderLine(5),
        ]
        self.assertIs(line_at_position(lines, 2), lines[2])
        self.assertIs(line_at_position(lines, 3), lines[4])

    def test_position_follows_sequence_then_id(self):
        # insertion order ids are 1, 2, 3 but the operator moved the last
        # line to the top: positions follow (sequence, id), like the SQL
        # expression the bill matching uses.
        lines = [FakeOrderLine(1, sequence=20), FakeOrderLine(2, sequence=10)]
        lines.append(FakeOrderLine(3, sequence=10))
        self.assertIs(line_at_position(lines, 1), lines[1])
        self.assertIs(line_at_position(lines, 2), lines[2])
        self.assertIs(line_at_position(lines, 3), lines[0])

    def test_out_of_range_returns_none(self):
        lines = [FakeOrderLine(1)]
        self.assertIsNone(line_at_position(lines, 0))
        self.assertIsNone(line_at_position(lines, 2))
        self.assertIsNone(line_at_position([], 1))
