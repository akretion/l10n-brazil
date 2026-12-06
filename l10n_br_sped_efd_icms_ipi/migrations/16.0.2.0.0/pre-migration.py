# Copyright 2026 - TODAY, Akretion - Raphael Valyi <raphael.valyi@akretion.com>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

"""Rename the leiaute-020 fields that changed identifier.

The spec was regenerated from Guia Prático EFD-ICMS/IPI 3.2.4, arbitrated by the
PVA descriptor the validator loads. Most of that is additive (registers D101,
E220, G125, K300; the 1250/1255 tables; a dozen registers short of fields), but
a few fields kept their data and changed name — the layout renamed them, or the
previous extraction had clipped them:

* C170 prints ``ALIQ_PIS`` twice in the 2026 table; the descriptor separates the
  percentage from the value in reais, so ``aliq_pis`` becomes ``aliq_pis_perc``
  and the synthetic ``aliq_pis_index_29`` becomes ``aliq_pis_reais`` (same for
  COFINS);
* D510/D590/D610/D690/D696 carry ``VL_BC_ICMS_ST``/``VL_ICMS_ST`` now, not
  ``VL_BC_ICMS_UF``/``VL_ICMS_UF``; D697 gets the ``_ST`` suffix too;
* E310 drops the ``_DIFAL`` suffix from three identifiers that are unambiguous
  inside the register;
* ``cod_item`` in 1400 becomes ``cod_item_ipm``, ``cofins_imp`` loses the
  underscore the PDF ate, ``tp_ligacao`` is printed ``tpligacao``, and the
  clipped ``cod_item_des`` (K215) is ``cod_item_dest``;
* C185's ``vl_unit_icms_st_`` was a truncated identifier pushed down by the
  table geometry; the field it names is ``vl_unit_icms_st_conv_rest``.

Without this the columns keep their old names while the models look for the new
ones: every stored value would be read as empty, and the first write of a
declaration would drop it.

The renames are applied to the concrete register models (the abstract spec model
has no table); rows left on the abstract model are rebuilt by the module update
itself.
"""

import logging

from openupgradelib import openupgrade

_logger = logging.getLogger(__name__)

# (register suffix of the concrete model, old column, new column)
RENAMES = [
    ("1400", "cod_item", "cod_item_ipm"),
    ("c120", "cofins_imp", "cofinsimp"),
    ("c170", "aliq_pis", "aliq_pis_perc"),
    ("c170", "aliq_pis_index_29", "aliq_pis_reais"),
    ("c170", "aliq_cofins", "aliq_cofins_perc"),
    ("c170", "aliq_cofins_index_35", "aliq_cofins_reais"),
    # the field was clipped in the previous extraction, not renamed by the
    # layout: it sits one position earlier now because 020 inserted a new FCP
    # field before it
    ("c185", "vl_unit_icms_st_", "vl_unit_icms_st_conv_rest"),
    ("c500", "tp_ligacao", "tpligacao"),
    ("d510", "vl_bc_icms_uf", "vl_bc_icms_st"),
    ("d510", "vl_icms_uf", "vl_icms_st"),
    ("d590", "vl_bc_icms_uf", "vl_bc_icms_st"),
    ("d590", "vl_icms_uf", "vl_icms_st"),
    ("d610", "vl_bc_icms_uf", "vl_bc_icms_st"),
    ("d610", "vl_icms_uf", "vl_icms_st"),
    ("d690", "vl_bc_icms_uf", "vl_bc_icms_st"),
    ("d690", "vl_icms_uf", "vl_icms_st"),
    ("d696", "vl_bc_icms_uf", "vl_bc_icms_st"),
    ("d696", "vl_icms_uf", "vl_icms_st"),
    ("d697", "vl_bc_icms", "vl_bc_icms_st"),
    ("d697", "vl_icms", "vl_icms_st"),
    ("e310", "ind_mov_fcp_difal", "ind_mov_difal"),
    ("e310", "vl_recol_difal", "vl_recol"),
    ("e310", "vl_sld_cred_transportar_difal", "vl_sld_cred_transportar"),
    ("k215", "cod_item_des", "cod_item_dest"),
]


def _model_name(register):
    return "l10n_br_sped.efd_icms_ipi.%s" % register


def _field_specs(env):
    """Keep only the renames whose old column is really there."""
    specs = []
    for register, old_name, new_name in RENAMES:
        model = _model_name(register)
        table = model.replace(".", "_")
        if not openupgrade.column_exists(env.cr, table, old_name):
            _logger.info(
                "l10n_br_sped_efd_icms_ipi: %s.%s not found, rename skipped",
                model,
                old_name,
            )
            continue
        specs.append((model, table, old_name, new_name))
    return specs


@openupgrade.migrate()
def migrate(env, version):
    field_specs = _field_specs(env)
    if field_specs:
        openupgrade.rename_fields(env, field_specs)
        _logger.info(
            "l10n_br_sped_efd_icms_ipi: %d leiaute-020 field(s) renamed",
            len(field_specs),
        )
