from __future__ import annotations

import frappe
from frappe import _


def execute(filters=None):
	filters = filters or {}
	columns = [
		{"label": _("Receipt Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 105},
		{"label": _("Receipt No"), "fieldname": "payment_entry", "fieldtype": "Link", "options": "Payment Entry", "width": 150},
		{"label": _("Tenant"), "fieldname": "party_name", "fieldtype": "Data", "width": 170},
		{"label": _("Property"), "fieldname": "property", "fieldtype": "Link", "options": "Property", "width": 140},
		{"label": _("Lease"), "fieldname": "lease", "fieldtype": "Link", "options": "Lease Agreement", "width": 140},
		{"label": _("Invoice"), "fieldname": "invoice", "fieldtype": "Link", "options": "Sales Invoice", "width": 150},
		{"label": _("Currency"), "fieldname": "currency", "fieldtype": "Link", "options": "Currency", "width": 80},
		{"label": _("Allocated Amount"), "fieldname": "allocated_amount", "fieldtype": "Currency", "options": "currency", "width": 130},
		{"label": _("Mode of Payment"), "fieldname": "mode_of_payment", "fieldtype": "Data", "width": 130},
		{"label": _("Received By"), "fieldname": "owner", "fieldtype": "Link", "options": "User", "width": 150},
	]
	conds = ["pe.docstatus = 1", "pe.payment_type = 'Receive'", "pe.party_type = 'Customer'"]
	params = {}
	if filters.get("company"):
		conds.append("pe.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("from_date"):
		conds.append("pe.posting_date >= %(from_date)s")
		params["from_date"] = filters["from_date"]
	if filters.get("to_date"):
		conds.append("pe.posting_date <= %(to_date)s")
		params["to_date"] = filters["to_date"]
	if filters.get("tenant"):
		conds.append("pe.party = %(tenant)s")
		params["tenant"] = filters["tenant"]

	data = frappe.db.sql(
		f"""
		SELECT
			pe.posting_date,
			pe.name AS payment_entry,
			pe.party_name,
			COALESCE(si.property, pe.property) AS property,
			lbs.parent AS lease,
			per.reference_name AS invoice,
			pe.paid_from_account_currency AS currency,
			per.allocated_amount,
			pe.mode_of_payment,
			pe.owner
		FROM `tabPayment Entry Reference` per
		INNER JOIN `tabPayment Entry` pe ON pe.name = per.parent
		INNER JOIN `tabSales Invoice` si ON si.name = per.reference_name
		INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
		WHERE {' AND '.join(conds)}
		  AND per.reference_doctype = 'Sales Invoice'
		ORDER BY pe.posting_date DESC, pe.name
		""",
		params,
		as_dict=True,
	)
	return columns, data
