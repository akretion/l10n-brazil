# Copyright 2026 Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from lxml import etree

from odoo.tests import TransactionCase


class TestNFeAutoView(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.doc = cls.env["l10n_br_fiscal.document"]
        cls.line = cls.env["l10n_br_fiscal.document.line"]

    def _form_view(self, model, view_xmlid=None, user=None):
        if user:
            model = model.with_user(user)
        view_id = self.env.ref(view_xmlid).id if view_xmlid else None
        res = model.get_view(view_id=view_id, view_type="form")
        return res, etree.fromstring(res["arch"])

    def _extras_page(self, tree):
        pages = tree.xpath("//page[@string='NF-e Extras']")
        self.assertTrue(pages, "no 'NF-e Extras' page in the generated form")
        return pages[0]

    def test_occasional_groups_are_not_stacked(self):
        # dedicated modules own the occasional groups (fuel, medicines,
        # vehicles, sugar cane, agricultural...); the core module does not
        # stack them on the fiscal document.
        for name in ("nfe40_cProdANP", "nfe40_chassi", "nfe40_cProdANVISA"):
            self.assertNotIn(name, self.line._fields)
        for name in ("nfe40_safra", "nfe40_defensivo", "nfe40_nGuia"):
            self.assertNotIn(name, self.doc._fields)

    DOC_FORM = "l10n_br_nfe.nfe_document_form_inherit"

    def test_extras_page_is_generated_on_document_and_line(self):
        for model, view_xmlid in ((self.doc, self.DOC_FORM), (self.line, None)):
            res, tree = self._form_view(model, view_xmlid)
            page = self._extras_page(tree)
            self.assertTrue(page.xpath(".//field"))
            # the get_view field map carries every field used by the arch
            known = set()
            for model_fields in res["models"].values():
                known.update(model_fields)
            missing = set(tree.xpath("//field/@name")) - known
            self.assertFalse(
                missing, f"fields absent from the get_view field map: {missing}"
            )

    def test_generic_fiscal_document_form_is_untouched(self):
        """The NF-e form is a primary view (#6011); the generic form has no
        NF-e extras page."""
        _res, tree = self._form_view(self.doc)
        self.assertFalse(tree.xpath("//page[@string='NF-e Extras']"))

    def test_extras_page_only_shows_the_missing_fields(self):
        _res, tree = self._form_view(self.line)
        page = self._extras_page(tree)
        names = set(page.xpath(".//field/@name"))
        # nfe40_DI is already in the hand written line form
        self.assertNotIn("nfe40_DI", names)
        # technical back reference to the document
        self.assertNotIn("nfe40_det_infNFe_id", names)
        # occasional groups handled by dedicated modules
        for name in ("nfe40_comb", "nfe40_veicProd", "nfe40_med", "nfe40_arma"):
            self.assertNotIn(name, names)
        # a leiaute field the other tabs do not show
        self.assertIn("nfe40_cBarraTrib", names)

        _res, doc_tree = self._form_view(self.doc, self.DOC_FORM)
        doc_names = set(self._extras_page(doc_tree).xpath(".//field/@name"))
        for name in ("nfe40_cana", "nfe40_agropecuario"):
            self.assertNotIn(name, doc_names)
        self.assertIn("nfe40_infSolicNFF", doc_names)

    def test_line_list_view_is_left_untouched(self):
        """The extras page is a form (popup) feature, not a list column source."""
        res = self.line.get_view(view_type="list")
        self.assertNotIn("NF-e Extras", res["arch"])
        names = set(etree.fromstring(res["arch"]).xpath("//field/@name"))
        for name in ("nfe40_cBarraTrib", "nfe40_gCred", "nfe40_rastro"):
            self.assertNotIn(name, names)

    def test_model_descriptions_are_preserved(self):
        self.assertEqual(self.doc._description, "Fiscal Document")
        self.assertEqual(self.line._description, "Fiscal Document Line")
