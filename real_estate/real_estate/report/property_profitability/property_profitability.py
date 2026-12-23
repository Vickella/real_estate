from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 170},
		{"label": _("Property Name"), "fieldname": "property_name", "fieldtype": "Data", "width": 180},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 85},
		{"label": _("Income"), "fieldname": "income", "fieldtype": "Currency", "options": "currency", "width": 140},
		{"label": _("Expense"), "fieldname": "expense", "fieldtype": "Currency", "options": "currency", "width": 140},
		{"label": _("Net Profit"), "fieldname": "net_profit", "fieldtype": "Currency", "options": "currency", "width": 140},
	]
	conds = ["gle.is_cancelled = 0", "gle.property IS NOT NULL", "gle.property != ''", "acc.root_type IN ('Income', 'Expense')"]
	params = {}
	if filters.get("company"):
		conds.append("gle.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conds.append("gle.property = %(property)s")
		params["property"] = filters["property"]
	if filters.get("from_date"):
		conds.append("gle.posting_date >= %(from_date)s")
		params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conds.append("gle.posting_date <= %(to_date)s")
		params["to_date"] = filters["to_date"]

	rows = frappe.db.sql(
		f"""
		SELECT
			gle.property,
			p.property_name,
			c.default_currency AS currency,
			SUM(CASE WHEN acc.root_type = 'Income' THEN (gle.credit - gle.debit) ELSE 0 END) AS income,
			SUM(CASE WHEN acc.root_type = 'Expense' THEN (gle.debit - gle.credit) ELSE 0 END) AS expense
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		LEFT JOIN `tabProperty` p ON p.name = gle.property
		LEFT JOIN `tabCompany` c ON c.name = gle.company
		WHERE {' AND '.join(conds)}
		GROUP BY gle.property, c.default_currency
		ORDER BY p.property_name
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["net_profit"] = flt(flt(r.income) - flt(r.expense), 2)
	return columns, rows
