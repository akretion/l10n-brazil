# Copyright 2026 - TODAY, Akretion
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.en.html).

from datetime import date, datetime
from unittest import mock

from odoo.tests import common


class FakeDeclaration:
    """Declaração mínima: _odoo_domain só lê estes atributos."""

    debug = False
    DT_INI = date(2024, 1, 1)
    DT_FIN = date(2024, 12, 31)

    def __init__(self, company):
        self.company_id = company


class SpedEcdBlocoITest(common.TransactionCase):
    """Regressões do bloco I (lançamentos contábeis) do ECD.

    O bloco I saía vazio no 16.0 porque o domínio do I200 filtrava por
    `state = "open"` (state inexistente em account.move: draft/posted/cancel) e
    o do I250 por `display_type = False` (nenhuma linha real tem esse valor).
    """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.declaration = FakeDeclaration(cls.env.company)

    def test_i200_domain_posted_and_inclusive_period(self):
        domain = self.env["l10n_br_sped.ecd.i200"]._odoo_domain(
            None, self.declaration
        )
        self.assertEqual(
            domain,
            [
                ("company_id", "=", self.env.company.id),
                ("state", "=", "posted"),
                ("date", ">=", self.declaration.DT_INI),
                ("date", "<=", self.declaration.DT_FIN),
            ],
        )
        # 'open' não existe em account.move no 16.0
        self.assertNotIn("open", [value for _field, _op, value in domain])
        # as bordas do período precisam ser incluídas
        operators = {field: op for field, op, _value in domain}
        self.assertEqual(operators["date"], ">=")

    def test_i250_domain_excludes_sections_and_notes(self):
        move = self.env["account.move"].new({})
        domain = self.env["l10n_br_sped.ecd.i250"]._odoo_domain(
            move, self.declaration
        )
        self.assertIn(
            ("display_type", "not in", ("line_section", "line_note")), domain
        )
        self.assertNotIn(("display_type", "=", False), domain)

    def test_i200_map_uses_entry_date_and_debit_total(self):
        move = mock.MagicMock()
        move.name = "2024/00001"
        move.date = date(2024, 3, 10)
        move.create_date = datetime(2024, 3, 11, 9, 30)
        # movimento sem documento fiscal (folha, depreciação, fechamento)
        move.fiscal_amount_total = 0.0
        move.line_ids.mapped.return_value = [150.0, 50.0]
        values = self.env["l10n_br_sped.ecd.i200"]._map_from_odoo(
            move, None, self.declaration
        )
        self.assertEqual(values["DT_LCTO"], date(2024, 3, 10))
        self.assertEqual(values["VL_LCTO"], 200.0)
        self.assertEqual(values["VL_LCTO_MF"], 200.0)

    def test_i250_map_uses_book_amount_and_blank_partner(self):
        line = mock.MagicMock()
        line.account_id.code = "3.1.1.01"
        line.debit = 0.0
        line.credit = 75.5
        # conta em BRL: amount_currency fica zerado
        line.amount_currency = 0.0
        line.partner_id.id = False
        line.name = "Venda NF 123"
        values = self.env["l10n_br_sped.ecd.i250"]._map_from_odoo(
            line, None, self.declaration
        )
        self.assertEqual(values["VL_DC"], 75.5)
        self.assertEqual(values["VL_DC_MF"], 75.5)
        self.assertEqual(values["IND_DC"], "C")
        self.assertEqual(values["COD_PART"], "")
        # o PVA recusa a partida sem histórico
        self.assertEqual(values["HIST"], "Venda NF 123")
