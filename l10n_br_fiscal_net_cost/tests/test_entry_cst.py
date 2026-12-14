# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import TransactionCase, tagged

from odoo.addons.l10n_br_fiscal.constants.fiscal import TAX_DOMAIN_ICMS


@tagged("post_install", "-at_install", "net_cost")
class TestEntryCst(TransactionCase):
    """The counterparty's (entry) CST is what the resolver reads, not the
    buyer's own operation CST."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.ref("l10n_br_base.empresa_lucro_presumido")
        cls.cfop = cls.env.ref("l10n_br_fiscal.cfop_1102")
        cls.creditable = cls.env.ref("l10n_br_fiscal.cst_icms_00")
        cls.non_creditable = cls.env.ref("l10n_br_fiscal.cst_icms_40")

    def _line(self, **values):
        values.setdefault("company_id", self.company.id)
        values.setdefault("cfop_id", self.cfop.id)
        return self.env["l10n_br_fiscal.document.line"].new(values)

    def test_entry_cst_preferred(self):
        line = self._line(entry_icms_cst_id=self.non_creditable.id)
        self.assertEqual(
            line._get_creditability_cst(TAX_DOMAIN_ICMS), self.non_creditable
        )
        # The entry CST (supplier's), not the buyer's operation CST, decides.
        self.assertFalse(line._creditable_tax_cst_gate(TAX_DOMAIN_ICMS))

    def test_entry_cst_creditable(self):
        line = self._line(entry_icms_cst_id=self.creditable.id)
        self.assertTrue(line._creditable_tax_cst_gate(TAX_DOMAIN_ICMS))

    def test_no_entry_falls_back(self):
        # Without an entry CST the resolver consults the operation CST (empty
        # on a new record -> fail closed).
        line = self._line()
        self.assertFalse(bool(line._get_creditability_cst(TAX_DOMAIN_ICMS)))
