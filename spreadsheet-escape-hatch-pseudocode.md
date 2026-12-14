# Spreadsheet escape hatch — pseudocode for review (not built)

Module: `l10n_br_fiscal_net_cost_spreadsheet` Depends: `l10n_br_fiscal_net_cost`, `spreadsheet` (Odoo 18 core).

Purpose: for the peculiar corner cases the engine deliberately does not cover, let the accountant compute the custo líquido in an Odoo spreadsheet (the way Niled/Grings do today in Excel) and write `cost_unit` back with provenance, instead of demanding a bespoke credit module or a PR against the core.

## The two seams (already frozen in l10n_br_fiscal / l10n_br_fiscal_net_cost)

1. `cost_unit` is a stored compute that skips any line whose `creditability_origin` is `manual` or `spreadsheet` — so a spreadsheet value survives every recompute.
2. `creditability_origin` has a `"spreadsheet"` value — provenance, same status as `"manual"` but with a different stamp.

## Export (what the spreadsheet reads)

    def _spreadsheet_export(self, lines):
        """One row per fiscal line: the fields the accountant needs to compute
        the cost by hand, plus the engine's current answer for reference."""
        return [{
            "id": line.id,
            "product": line.product_id.display_name,
            "quantity": line.quantity,
            "price_unit": line.price_unit,
            "gross": line.fiscal_amount_total,          # document total incl. taxes
            "icms": line.icms_value,
            "ipi": line.ipi_value,
            "pis": line.pis_value,
            "cofins": line.cofins_value,
            "cst_icms": line.icms_cst_id.code,
            "cfop": line.cfop_id.code,
            "creditable_map": line._get_tax_creditability_map(),
            "cost_unit": line.cost_unit,                # current derived value
        } for line in lines]

## Import (what the spreadsheet writes back)

    def _spreadsheet_import(self, rows):
        """Apply the accountant's cost_unit. Provenance is stamped, no other
        field is touched, and a row without a changed value is skipped."""
        for row in rows:
            line = self.browse(row["id"])
            if line.creditability_origin == "spreadsheet" and \
                    line.cost_unit == row["cost_unit"]:
                continue                                   # no-op, avoid churn
            line.write({
                "cost_unit": row["cost_unit"],
                "creditability_origin": "spreadsheet",
                "creditability_reason_id": False,          # or a "spreadsheet" reason
            })

## The spreadsheet itself (UI, Odoo 18 native)

- A `spreadsheet` document (or a dashboard on the document/picking) with a list over the fiscal line model filtered by the open purchases, and a formula column where the accountant computes their own cost from the exported fields.
- A button/action bound to `_spreadsheet_import()` that writes the cost column back to `cost_unit`. In Odoo 18 this is a list-row action, not a wizard.

## Invariants the implementation must keep

- A spreadsheet value is authoritative for valuation once written: the stock bridge reads `cost_unit` regardless of origin.
- The spreadsheet never writes any field other than `cost_unit` + `creditability_origin` (+ optional reason): the tax values and the CST/CFOP stay the engine's.
- A corner case graduates into a *gate override* module only when it recurs; until then it stays a spreadsheet, not a PR against `l10n_br_fiscal`.
