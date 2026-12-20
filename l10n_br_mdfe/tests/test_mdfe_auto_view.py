# Copyright 2026 Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase


class TestMDFeAutoView(TransactionCase):
    def _extras_page(self, view_xmlid=None):
        model = self.env["l10n_br_fiscal.document"]
        view_id = self.env.ref(view_xmlid).id if view_xmlid else None
        res = model.get_view(view_id=view_id, view_type="form")
        tree = etree.fromstring(res["arch"])
        pages = tree.xpath("//page[@string='MDF-e Extras']")
        self.assertTrue(pages, "no 'MDF-e Extras' page in the generated form")
        return pages[0]

    def test_extras_page_is_generated_only_for_mdfe(self):
        page = self._extras_page("l10n_br_mdfe.mdfe_document_form_view")
        self.assertEqual(page.get("invisible"), "document_type != '58'")
        names = set(page.xpath(".//field/@name"))
        # totals (commented out in the hand written form) and exotic groups
        for name in ("mdfe30_qCTe", "mdfe30_vCarga", "mdfe30_lacres", "mdfe30_autXML"):
            self.assertIn(name, names)
        # duplicates of the fiscal document or handled through helpers
        for name in ("mdfe30_dhEmi", "mdfe30_infAdFisco", "mdfe30_infMunCarrega"):
            self.assertNotIn(name, names)

    def test_model_description_is_preserved(self):
        model = self.env["l10n_br_fiscal.document"]
        self.assertEqual(model._description, "Fiscal Document")
