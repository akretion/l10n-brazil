# Copyright (C) 2026 Akretion (http://www.akretion.com).
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl).

import logging

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    """Drop the obsolete import_auto_post setting and its view.

    import_auto_post (res.company field, related res.config.settings field and
    the inherited res.config.settings view) belonged to the rebound import
    wizard and is gone from this branch. Odoo does not delete records that
    disappear from the module data, so the stale inherited view keeps
    referencing a field the model no longer has and every validation of
    res.config.settings fails during the module update.
    """
    if not version:
        return
    cr.execute(
        """
        DELETE FROM ir_ui_view v
        USING ir_model_data d
        WHERE d.model = 'ir.ui.view'
          AND d.res_id = v.id
          AND d.module = 'l10n_br_account'
          AND d.name = 'l10n_br_account_res_config_settings_form'
        """
    )
    nb_views = cr.rowcount
    cr.execute(
        """
        DELETE FROM ir_model_data
        WHERE model = 'ir.ui.view'
          AND module = 'l10n_br_account'
          AND name = 'l10n_br_account_res_config_settings_form'
        """
    )
    cr.execute(
        """
        DELETE FROM ir_model_fields
        WHERE name = 'import_auto_post'
          AND model IN ('res.company', 'res.config.settings')
        """
    )
    cr.execute("ALTER TABLE res_company DROP COLUMN IF EXISTS import_auto_post")
    _logger.info("Dropped import_auto_post and %s obsolete view(s)", nb_views)
