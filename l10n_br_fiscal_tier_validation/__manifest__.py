{
    "name": "Fiscal Tier Validation",
    "summary": "Require a fiscal manager review of fiscal documents, definitions, products and partners.",
    "version": "16.0.1.0.0",
    "category": "Localisation",
    "license": "AGPL-3",
    "author": "Akretion, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/l10n-brazil",
    "depends": [
        "base_tier_validation",
        "l10n_br_fiscal",
    ],
    "data": [
        "data/tier_definition.xml",
    ],
    "installable": True,
    "auto_install": False,
}
