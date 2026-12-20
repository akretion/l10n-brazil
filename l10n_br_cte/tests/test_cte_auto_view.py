# Copyright 2026 Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase


class TestCTeAutoView(TransactionCase):
    def _extras_page(self, view_xmlid=None):
        model = self.env["l10n_br_fiscal.document"]
        view_id = self.env.ref(view_xmlid).id if view_xmlid else None
        res = model.get_view(view_id=view_id, view_type="form")
        tree = etree.fromstring(res["arch"])
        pages = tree.xpath("//page[@string='CT-e Extras']")
        self.assertTrue(pages, "no 'CT-e Extras' page in the generated form")
        return pages[0]

    def test_extras_page_is_generated_only_for_cte(self):
        page = self._extras_page("l10n_br_cte.cte_document_form_view")
        self.assertEqual(page.get("invisible"), "document_type != '57'")
        names = set(page.xpath(".//field/@name"))
        # exotic leiaute fields the hand written form does not show
        for name in ("cte40_infAdFisco", "cte40_IBSCBS"):
            self.assertIn(name, names)
        # fields already carried by the fiscal document or by the hand form
        for name in ("cte40_dhEmi", "cte40_CFOP", "cte40_cDV"):
            self.assertNotIn(name, names)
        # non-stored computed fields are not exposed (computed for their type only)
        self.assertNotIn("cte40_xObs", names)

    def test_model_description_is_preserved(self):
        model = self.env["l10n_br_fiscal.document"]
        self.assertEqual(model._description, "Fiscal Document")
