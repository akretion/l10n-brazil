# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

from odoo.tests import TransactionCase, tagged

from odoo.addons.l10n_br_fiscal.constants.fiscal import (
    TAX_DOMAIN_CBS,
    TAX_DOMAIN_IBS,
)


@tagged("post_install", "-at_install", "net_cost")
class TestNetCostRtc(TransactionCase):
    """The RTC extension: ibs/cbs are appended to CREDITABLE_TAX_DOMAINS and
    resolve through the RTC gates, loose-coupled to l10n_br_fiscal_rtc (which
    is NOT installed here)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tracking_disable=True))
        cls.company = cls.env.ref("l10n_br_base.empresa_lucro_presumido")
        cls.cfop = cls.env.ref("l10n_br_fiscal.cfop_1102")

    def _line(self):
        return self.env["l10n_br_fiscal.document.line"].new(
            {"company_id": self.company.id, "cfop_id": self.cfop.id}
        )

    def test_rtc_domains_appended(self):
        self.assertIn(TAX_DOMAIN_IBS, self.env["l10n_br_fiscal.document.line"].CREDITABLE_TAX_DOMAINS)
        self.assertIn(TAX_DOMAIN_CBS, self.env["l10n_br_fiscal.document.line"].CREDITABLE_TAX_DOMAINS)

    def test_rtc_regular_regime_credits(self):
        self.company.write({"tax_framework": "3"})
        line = self._line()
        self.assertTrue(line._creditable_tax_regime_gate(TAX_DOMAIN_IBS))
        self.assertTrue(line._creditable_tax_regime_gate(TAX_DOMAIN_CBS))

    def test_rtc_simples_does_not_credit(self):
        self.company.write({"tax_framework": "1"})
        line = self._line()
        self.assertFalse(line._creditable_tax_regime_gate(TAX_DOMAIN_IBS))
        self.assertFalse(line._creditable_tax_regime_gate(TAX_DOMAIN_CBS))

    def test_rtc_destination_no_legacy_veto(self):
        # A purchase-for-resale CFOP does not veto IBS/CBS (unlike the legacy
        # "uso e consumo" veto). The art. 57 list is the only RTC veto.
        self.assertTrue(self._line()._creditable_tax_destination_gate(TAX_DOMAIN_IBS))
        self.assertTrue(self._line()._creditable_tax_destination_gate(TAX_DOMAIN_CBS))
