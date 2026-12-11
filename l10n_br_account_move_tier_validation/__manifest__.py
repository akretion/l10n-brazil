{
    "name": "Account Move Tier Validation for Fiscal Import",
    "summary": "Require a fiscal manager review of bills generated from imported fiscal documents.",
    "version": "16.0.1.0.0",
    "category": "Localisation",
    "license": "AGPL-3",
    "author": "Akretion, Odoo Community Association (OCA)",
    "website": "https://github.com/OCA/l10n-brazil",
    "depends": [
        "l10n_br_account",
        "account_move_tier_validation",
    ],
    "data": [
        "data/tier_definition.xml",
    ],
    "installable": True,
    "auto_install": False,
}
