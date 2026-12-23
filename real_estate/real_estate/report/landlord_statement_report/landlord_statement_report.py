from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt

from real_estate.permissions import get_allowed_companies_for_user


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Settlement"), "fieldname": "name", "fieldtype": "Link", "options": "Landlord Settlement", "width": 150},
		{"label": _("Landlord"), "fieldname": "landlord", "fieldtype": "Link", "options": "Supplier", "width": 150},
		{"label": _("Period Start"), "fieldname": "period_start", "fieldtype": "Date", "width": 100},
		{"label": _("Period End"), "fieldname": "period_end", "fieldtype": "Date", "width": 100},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 75},
		{"label": _("Collections"), "fieldname": "rental_collections", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Mgmt Fees"), "fieldname": "management_fees", "fieldtype": "Currency", "options": "currency", "width": 115},
		{"label": _("Maintenance"), "fieldname": "approved_maintenance_expenses", "fieldtype": "Currency", "options": "currency", "width": 115},
		{"label": _("Payable"), "fieldname": "amount_payable", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Remitted"), "fieldname": "amount_paid", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Closing Balance"), "fieldname": "closing_balance", "fieldtype": "Currency", "options": "currency", "width": 120},
		{"label": _("Status"), "fieldname": "settlement_status", "fieldtype": "Data", "width": 110},
	]
	conds = ["docstatus = 1"]
	params = {}
	allowed = get_allowed_companies_for_user()
	if filters.get("company"):
		if allowed and filters["company"] not in allowed:
			frappe.throw(_("Unauthorised Company filter."), frappe.PermissionError)
		conds.append("company = %(company)s")
		params["company"] = filters["company"]
	elif allowed:
		conds.append("company IN %(allowed)s")
		params["allowed"] = tuple(allowed)
	if filters.get("landlord"):
		conds.append("landlord = %(landlord)s")
		params["landlord"] = filters["landlord"]

	rows = frappe.db.sql(
		f"""
		SELECT name, landlord, period_start, period_end, currency, rental_collections,
		       management_fees, approved_maintenance_expenses, amount_payable, amount_paid, settlement_status
		FROM `tabLandlord Settlement`
		WHERE {' AND '.join(conds)}
		ORDER BY period_end DESC
		""",
		params,
		as_dict=True,
	)
	for r in rows:
		r["closing_balance"] = flt(flt(r.amount_payable) - flt(r.amount_paid), 2)
	return columns, rows
