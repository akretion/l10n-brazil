# Copyright 2026 Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase


class TestNFSeNacionalAutoView(TransactionCase):
    def _extras_page(self, view_xmlid=None):
        model = self.env["l10n_br_fiscal.document"]
        view_id = self.env.ref(view_xmlid).id if view_xmlid else None
        res = model.get_view(view_id=view_id, view_type="form")
        tree = etree.fromstring(res["arch"])
        pages = tree.xpath("//page[@string='NFS-e Nacional Extras']")
        self.assertTrue(pages, "no 'NFS-e Nacional Extras' page in the generated form")
        return pages[0]

    def test_extras_page_is_readonly_and_only_for_nfse(self):
        page = self._extras_page("l10n_br_nfse.nfse_document_form_inherit")
        self.assertEqual(page.get("invisible"), "document_type != 'SE'")
        nodes = {n.get("name"): n for n in page.xpath(".//field[@name]")}
        for name in (
            "nfse10_comExt",
            "nfse10_obra",
            "nfse10_atvEvento",
            "nfse10_infoCompl",
        ):
            self.assertIn(name, nodes)
            self.assertEqual(nodes[name].get("readonly"), "1")
        # the intermediary is the only field the national DPS form misses and
        # the only editable one in the extras page
        self.assertIn("nfse10_interm", nodes)
        self.assertNotEqual(nodes["nfse10_interm"].get("readonly"), "1")
        # identification fields already carried by the fiscal document
        for name in ("nfse10_prest", "nfse10_toma", "nfse10_nDPS"):
            self.assertNotIn(name, nodes)

    def test_model_description_is_preserved(self):
        model = self.env["l10n_br_fiscal.document"]
        self.assertEqual(model._description, "Fiscal Document")
