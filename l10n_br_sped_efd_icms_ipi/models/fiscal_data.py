# Copyright 2025 - Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0.html).

from odoo import fields, models


class TaxDefinition(models.Model):
    """SPED EFD ICMS/IPI: Tabela 5.3 adjustment code on fiscal benefits."""

    _inherit = "l10n_br_fiscal.tax.definition"

    sped_cod_aj = fields.Char(
        string="SPED Adjustment Code",
        size=10,
        help="Código de ajuste da apuração do ICMS (Tabela 5.3, 10 posições) "
        "usado no registro C197 do SPED EFD ICMS/IPI para este benefício "
        "fiscal. Sem ele a linha não gera C197: o cBenef não é um código "
        "da Tabela 5.3 e o PVA o recusa.",
    )


class ICMSRelief(models.Model):
    """SPED EFD ICMS/IPI: Tabela 5.3 adjustment code on ICMS relief."""

    _inherit = "l10n_br_fiscal.icms.relief"

    sped_cod_aj = fields.Char(
        string="SPED Adjustment Code",
        size=10,
        help="Código de ajuste da apuração do ICMS (Tabela 5.3, 10 posições) "
        "usado no registro C197 do SPED EFD ICMS/IPI para este motivo de "
        "desoneração. Sem ele a linha não gera C197: o código do motivo não "
        "é um código da Tabela 5.3 e o PVA o recusa.",
    )
