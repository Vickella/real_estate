from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 105},
		{"label": _("Voucher Type"), "fieldname": "voucher_type", "fieldtype": "Data", "width": 130},
		{"label": _("Voucher No"), "fieldname": "voucher_no", "fieldtype": "Dynamic Link", "options": "voucher_type", "width": 160},
		{"label": _("Remarks"), "fieldname": "remarks", "fieldtype": "Data", "width": 220},
		{"label": _("Currency"), "fieldname": "account_currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Debit"), "fieldname": "debit", "fieldtype": "Currency", "options": "account_currency", "width": 120},
		{"label": _("Credit"), "fieldname": "credit", "fieldtype": "Currency", "options": "account_currency", "width": 120},
		{"label": _("Balance"), "fieldname": "balance", "fieldtype": "Currency", "options": "account_currency", "width": 130},
	]
	if not filters.get("tenant") or not filters.get("company"):
		return columns, []

	gl_rows = frappe.db.sql(
		"""
		SELECT posting_date, voucher_type, voucher_no, remarks, account_currency,
		       debit_in_account_currency AS debit, credit_in_account_currency AS credit
		FROM `tabGL Entry`
		WHERE company = %(company)s
		  AND party_type = 'Customer'
		  AND party = %(tenant)s
		  AND is_cancelled = 0
		ORDER BY posting_date ASC, creation ASC
		""",
		{"company": filters["company"], "tenant": filters["tenant"]},
		as_dict=True,
	)

	running = 0.0
	data = []
	for r in gl_rows:
		running += flt(r.debit) - flt(r.credit)
		data.append({**r, "balance": flt(running, 2)})
	return columns, data
