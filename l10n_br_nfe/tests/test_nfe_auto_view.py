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

    def _form_view(self, model, user=None):
        if user:
            model = model.with_user(user)
        res = model.get_view(view_type="form")
        return res, etree.fromstring(res["arch"])

    def _extras_page(self, tree):
        pages = tree.xpath("//page[@string='NF-e Extras']")
        self.assertTrue(pages, "no 'NF-e Extras' page in the generated form")
        return pages[0]

    def test_occasional_group_fields_are_stacked(self):
        for name in (
            "nfe40_cProdANP",
            "nfe40_chassi",
            "nfe40_cProdANVISA",
            # don't be evil:
            # "nfe40_arma",
        ):
            self.assertIn(name, self.line._fields)
        for name in ("nfe40_safra", "nfe40_defensivo", "nfe40_nGuia"):
            self.assertIn(name, self.doc._fields)

    def test_extras_page_is_generated_on_document_and_line(self):
        for model in (self.doc, self.line):
            res, tree = self._form_view(model)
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

    def test_extras_page_only_shows_the_missing_fields(self):
        _res, tree = self._form_view(self.line)
        page = self._extras_page(tree)
        names = set(page.xpath(".//field/@name"))
        # nfe40_DI is already in the hand written line form
        self.assertNotIn("nfe40_DI", names)
        # technical back reference to the document
        self.assertNotIn("nfe40_det_infNFe_id", names)
        # don't be evil: the arms group is not supported and stays out of the view
        self.assertNotIn("nfe40_arma", names)
        # a leiaute field the other tabs do not show
        self.assertIn("nfe40_infAdProd", names)

    def test_exotic_groups_are_hidden_without_the_group(self):
        _res, doc_tree = self._form_view(self.doc)
        doc_names = set(doc_tree.xpath("//field/@name"))
        self.assertNotIn("nfe40_safra", doc_names)
        _res, line_tree = self._form_view(self.line)
        line_names = set(line_tree.xpath("//field/@name"))
        self.assertNotIn("nfe40_cProdANP", line_names)
        self.assertNotIn("nfe40_chassi", line_names)
        self.assertNotIn("nfe40_arma", line_names)

    def test_exotic_groups_appear_with_the_group(self):
        group_user = self.env.ref("l10n_br_fiscal.group_user")
        internal_user = self.env.ref("base.group_user")
        comb_group = self.env.ref("l10n_br_nfe.group_nfe_comb")
        cana_group = self.env.ref("l10n_br_nfe.group_nfe_cana")
        partner = self.env["res.partner"].create(
            {"name": "NFe Fuel User", "ind_ie_dest": "9"}
        )
        user = (
            self.env["res.users"]
            .with_context(no_reset_password=True)
            .create(
                {
                    "name": "NFe Fuel User",
                    "login": "nfe_fuel_user",
                    "partner_id": partner.id,
                    "groups_id": [
                        (
                            6,
                            0,
                            [
                                internal_user.id,
                                group_user.id,
                                comb_group.id,
                                cana_group.id,
                            ],
                        )
                    ],
                }
            )
        )
        _res, line_tree = self._form_view(self.line, user)
        line_names = set(line_tree.xpath("//field/@name"))
        self.assertIn("nfe40_cProdANP", line_names)
        # the veicProd group was not granted to this user
        self.assertNotIn("nfe40_chassi", line_names)
        # the arms group is not supported at all
        self.assertNotIn("nfe40_arma", line_names)

        _res, doc_tree = self._form_view(self.doc, user)
        doc_page = self._extras_page(doc_tree)
        doc_names = set(doc_page.xpath(".//field/@name"))
        self.assertIn("nfe40_safra", doc_names)
        # the agropecuario group was not granted to this user
        self.assertNotIn("nfe40_nGuia", doc_names)

    def test_line_list_view_is_left_untouched(self):
        """The extras page is a form (popup) feature, not a list column source."""
        res = self.line.get_view(view_type="list")
        self.assertNotIn("NF-e Extras", res["arch"])
        names = set(etree.fromstring(res["arch"]).xpath("//field/@name"))
        for name in ("nfe40_cProdANP", "nfe40_chassi", "nfe40_infAdProd"):
            self.assertNotIn(name, names)

    def test_model_descriptions_are_preserved(self):
        self.assertEqual(self.doc._description, "Fiscal Document")
        self.assertEqual(self.line._description, "Fiscal Document Line")
