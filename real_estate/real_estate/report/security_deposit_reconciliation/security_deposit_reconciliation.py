from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 160},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Operational Deposit Balance"), "fieldname": "operational_balance", "fieldtype": "Currency", "options": "currency", "width": 180},
		{"label": _("GL Liability Balance"), "fieldname": "gl_balance", "fieldtype": "Currency", "options": "currency", "width": 180},
		{"label": _("Difference"), "fieldname": "difference", "fieldtype": "Currency", "options": "currency", "width": 140},
	]
	conds = ["1=1"]
	params = {}
	if filters.get("company"):
		conds.append("company = %(company)s")
		params["company"] = filters["company"]

	op_rows = frappe.db.sql(
		f"""
		SELECT company, currency, COALESCE(SUM(deposit_balance), 0) AS operational_balance
		FROM `tabSecurity Deposit`
		WHERE {' AND '.join(conds)}
		GROUP BY company, currency
		""",
		params,
		as_dict=True,
	)

	data = []
	for r in op_rows:
		dep_acc = frappe.db.get_value(
			"Real Estate Company Settings", r.company, "tenant_security_deposit_liability_account"
		)
		gl_bal = 0.0
		if dep_acc:
			gl_res = frappe.db.sql(
				"""
				SELECT COALESCE(SUM(credit - debit), 0) AS bal
				FROM `tabGL Entry`
				WHERE company = %s AND account = %s AND is_cancelled = 0
				""",
				(r.company, dep_acc),
				as_dict=True,
			)
			gl_bal = flt(gl_res[0].bal if gl_res else 0.0, 2)
		op_bal = flt(r.operational_balance, 2)
		data.append(
			{
				"company": r.company,
				"currency": r.currency,
				"operational_balance": op_bal,
				"gl_balance": gl_bal,
				"difference": flt(op_bal - gl_bal, 2),
			}
		)
	return columns, data
