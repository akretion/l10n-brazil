# Copyright (C) 2026 Akretion
# License AGPL-3 - See http://www.gnu.org/licenses/agpl-3.0.html

{
    "name": "Fiscal Net Cost",
    "summary": "Net cost manual override, RTC (IBS/CBS) and entry-CST creditability",
    "category": "Localisation",
    "license": "AGPL-3",
    "author": "Akretion",
    "website": "https://github.com/OCA/l10n-brazil",
    "version": "18.0.0.1.0",
    "depends": ["l10n_br_fiscal"],
    "data": [
        "security/ir.model.access.csv",
        "views/creditability_reason_view.xml",
    ],
    "installable": True,
    "development_status": "Alpha",
}
