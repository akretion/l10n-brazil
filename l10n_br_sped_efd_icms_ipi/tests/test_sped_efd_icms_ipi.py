# Copyright 2023 - TODAY, Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0.en.html).

from datetime import date
from os import path

from odoo.tests import common
from odoo.tools.misc import format_date

from odoo.addons import l10n_br_sped_efd_icms_ipi
from odoo.addons.l10n_br_sped_base.models.sped_mixin import SPED_ENCODING
from odoo.addons.l10n_br_sped_efd_icms_ipi.models.sped_efd_icms_ipi import (
    fiscal_obs_code,
)


class SpedTest(common.TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.demo_path = path.join(l10n_br_sped_efd_icms_ipi.__path__[0], "demo")

    def test_import_efd_icms_ipi(self):
        self.env["l10n_br_sped.mixin"]._flush_registers("efd_icms_ipi")
        file_path = path.join(self.demo_path, "demo_efd_icms_ipi.txt")
        sped_mixin = self.env["l10n_br_sped.mixin"]
        declaration = sped_mixin._import_file(file_path, "efd_icms_ipi")
        sped = declaration._generate_sped_text()
        with open(file_path, encoding=SPED_ENCODING) as f:
            target_content = f.read()
            # print(sped)
            self.assertEqual(sped.strip(), target_content.strip())

    def _create_inventory(self, dt_inv):
        self.env["l10n_br_sped.mixin"]._flush_registers("efd_icms_ipi")
        file_path = path.join(self.demo_path, "demo_efd_icms_ipi.txt")
        declaration = self.env["l10n_br_sped.mixin"]._import_file(
            file_path, "efd_icms_ipi"
        )
        return self.env["l10n_br_sped.efd_icms_ipi.h005"].create(
            {"declaration_id": declaration.id, "DT_INV": dt_inv, "MOT_INV": "01"}
        )

    def test_h005_name_is_the_inventory_date(self):
        h005 = self._create_inventory(date(2023, 1, 31))
        name = h005.name_get()[0][1]
        self.assertNotIn("l10n_br_sped.efd_icms_ipi.h005", name)
        self.assertIn(format_date(self.env, date(2023, 1, 31)), name)

    def test_h005_name_search_by_the_inventory_date(self):
        h005 = self._create_inventory(date(2023, 1, 31))
        other = h005.copy({"DT_INV": date(2022, 12, 31)})
        H005 = self.env["l10n_br_sped.efd_icms_ipi.h005"]
        domain = [("id", "in", (h005 | other).ids)]

        found = H005.name_search(format_date(self.env, date(2023, 1, 31)), args=domain)
        self.assertEqual([r[0] for r in found], h005.ids)

        self.assertFalse(H005.name_search("31/12/1999", args=domain))

    def _populate_with_relief(self, relief):
        """Declaration of a document with a fiscal observation (C195, backed
        by 0460) and one line with an ICMS relief (candidate C197). C197 is a
        child of C195, so the document needs the observation for its
        adjustments to be declared at all."""
        demo = self.env.ref("l10n_br_fiscal.demo_nfe_same_state")
        demo.manual_fiscal_additional_data = "Observacao fiscal de teste C195"
        line = demo.fiscal_line_ids[0]
        line.icms_relief_id = relief
        line.icms_relief_value = 12.34

        declaration = self.env["l10n_br_sped.efd_icms_ipi.0000"].create(
            {"company_id": demo.company_id.id, "debug": True}
        )
        declaration.button_populate_sped_from_odoo()
        return declaration

    def _registers(self, code, declaration):
        return self.env[f"l10n_br_sped.efd_icms_ipi.{code}"].search(
            [("declaration_id", "=", declaration.id)]
        )

    def test_c195_c197_generation(self):
        """A fiscal observation generates C195 backed by 0460, and an ICMS
        relief with no Tabela 5.3 code generates no C197: COD_AJ is C 010*
        and the relief code (or the cBenef, "SC820028") is not a code of the
        table, so the PVA refused every C197 built from it."""
        relief = self.env["l10n_br_fiscal.icms.relief"].create(
            {"code": "SC820028", "name": "Desoneracao sem codigo de ajuste"}
        )
        declaration = self._populate_with_relief(relief)

        c195 = self._registers("c195", declaration)
        self.assertTrue(c195, "No C195 register generated for the observation")
        self.assertIn(
            fiscal_obs_code("Observacao fiscal de teste C195"),
            c195.mapped("COD_OBS"),
        )
        reg0460 = self._registers("0460", declaration)
        self.assertIn("Observacao fiscal de teste C195", reg0460.mapped("TXT"))

        self.assertFalse(
            self._registers("c197", declaration),
            "C197 generated without a Tabela 5.3 adjustment code",
        )

    def test_c197_uses_sped_cod_aj(self):
        """When the accountant sets a Tabela 5.3 code on the relief, C197
        uses it as COD_AJ, never the relief code."""
        relief = self.env["l10n_br_fiscal.icms.relief"].create(
            {
                "code": "RJ000001",
                "name": "Desoneracao de teste",
                "sped_cod_aj": "RJ99999999",
            }
        )
        # the code has 10 positions and must be stored whole
        self.assertEqual(relief.sped_cod_aj, "RJ99999999")
        declaration = self._populate_with_relief(relief)

        c197 = self._registers("c197", declaration)
        self.assertTrue(c197, "No C197 register generated for the adjustment")
        self.assertEqual(set(c197.mapped("COD_AJ")), {"RJ99999999"})
