# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install", "net_cost")
class TestNetCost(TransactionCase):
    """The creditability resolver's two substantive gates — regime and
    destination — tested per buyer regime. The CST gate (a plain
    ``default_creditable_tax`` lookup) and the full map/cost are covered on
    real documents in integration; the cst_id fields are ``compute`` fields
    that cannot hold values on ``new()`` records."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.ref("l10n_br_base.empresa_lucro_presumido")
        # tax_framework is normal (3) for the presumed company, not industry,
        # presumed profit. The tests flip those flags.
        cls.cfop = cls.env.ref("l10n_br_fiscal.cfop_1102")  # compra p/ comercialização
        cls.cfop_asset = cls.env.ref("l10n_br_fiscal.cfop_1551")  # compra ativo imobilizado
        cls.cfop_ownuse = cls.env.ref("l10n_br_fiscal.cfop_1556")  # compra p/ uso ou consumo

    def _line(self, cfop=None):
        return self.env["l10n_br_fiscal.document.line"].new(
            {
                "company_id": self.company.id,
                "cfop_id": (cfop or self.cfop).id,
            }
        )

    def test_normal_regime_credits_icms(self):
        self.company.write({"tax_framework": "3"})
        self.assertTrue(self._line()._creditable_tax_regime_gate("icms"))

    def test_simples_does_not_credit_icms(self):
        self.company.write({"tax_framework": "1"})
        self.assertFalse(self._line()._creditable_tax_regime_gate("icms"))

    def test_trader_keeps_ipi_in_cost(self):
        self.company.write({"is_industry": False})
        self.assertFalse(self._line()._creditable_tax_regime_gate("ipi"))

    def test_industry_credits_ipi(self):
        self.company.write({"is_industry": True})
        self.assertTrue(self._line()._creditable_tax_regime_gate("ipi"))

    def test_presumed_keeps_pis_cofins_in_cost(self):
        self.company.write({"profit_calculation": "presumed"})
        line = self._line()
        self.assertFalse(line._creditable_tax_regime_gate("pis"))
        self.assertFalse(line._creditable_tax_regime_gate("cofins"))

    def test_real_credits_pis_cofins(self):
        self.company.write({"profit_calculation": "real"})
        line = self._line()
        self.assertTrue(line._creditable_tax_regime_gate("pis"))
        self.assertTrue(line._creditable_tax_regime_gate("cofins"))

    def test_asset_cfop_does_not_veto_icms(self):
        # Fixed assets (ativo imobilizado) DO credit ICMS — via CIAP at 1/48
        # (LC 87/96 art. 20 §5, art. 33 III). This gate must not veto them;
        # the 1/48 nuance is a CIAP corner-case module's job.
        self.company.write({"tax_framework": "3"})
        line = self._line(cfop=self.cfop_asset)
        self.assertTrue(line._creditable_tax_destination_gate("icms"))

    def test_ownuse_cfop_vetoes_icms(self):
        # "uso ou consumo" credits only from 01/01/2033 (art. 33 I) — a date
        # the reform itself kills (LC 214/2025 art. 543 III revokes LC 87/96),
        # so in practice it never vests. Veto it.
        self.company.write({"tax_framework": "3"})
        line = self._line(cfop=self.cfop_ownuse)
        self.assertFalse(line._creditable_tax_destination_gate("icms"))

    def test_commerce_cfop_does_not_veto_icms(self):
        self.company.write({"tax_framework": "3"})
        self.assertTrue(self._line()._creditable_tax_destination_gate("icms"))
