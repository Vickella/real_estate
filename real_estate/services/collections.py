"""Rental collections queries and native Payment Entry receipt processing."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import date_diff, flt, getdate, nowdate

from real_estate.services.accounting import create_payment_entry
from real_estate.services.settings import require_feature


def get_collections_dashboard_and_register(filters: dict | None = None) -> dict:
	"""Return summary KPIs (grouped by currency) and collection register rows."""
	filters = filters or {}
	conditions = ["la.docstatus = 1"]
	params: dict = {}

	if filters.get("company"):
		conditions.append("la.company = %(company)s")
		params["company"] = filters["company"]
	if filters.get("property"):
		conditions.append("la.property = %(property)s")
		params["property"] = filters["property"]
	if filters.get("property_unit"):
		conditions.append("la.property_unit = %(property_unit)s")
		params["property_unit"] = filters["property_unit"]
	if filters.get("tenant"):
		conditions.append("la.tenant = %(tenant)s")
		params["tenant"] = filters["tenant"]
	if filters.get("lease"):
		conditions.append("la.name = %(lease)s")
		params["lease"] = filters["lease"]
	if filters.get("currency"):
		conditions.append("la.currency = %(currency)s")
		params["currency"] = filters["currency"]
	if filters.get("from_date"):
		conditions.append("lbs.due_date >= %(from_date)s")
		params["from_date"] = getdate(filters["from_date"])
	if filters.get("to_date"):
		conditions.append("lbs.due_date <= %(to_date)s")
		params["to_date"] = getdate(filters["to_date"])

	where_clause = " AND ".join(conditions)
	rows = frappe.db.sql(
		f"""
		SELECT
			la.company,
			la.tenant,
			la.tenant_name,
			la.property,
			p.property_name,
			la.property_unit,
			pu.unit_name,
			la.name AS lease,
			la.currency,
			lbs.name AS schedule_row,
			lbs.billing_period_start,
			lbs.billing_period_end,
			lbs.due_date,
			lbs.total_expected_amount,
			lbs.sales_invoice,
			lbs.billing_status,
			si.grand_total AS invoice_total,
			si.outstanding_amount AS invoice_outstanding,
			si.docstatus AS invoice_docstatus
		FROM `tabLease Billing Schedule` lbs
		INNER JOIN `tabLease Agreement` la ON la.name = lbs.parent
		LEFT JOIN `tabProperty` p ON p.name = la.property
		LEFT JOIN `tabProperty Unit` pu ON pu.name = la.property_unit
		LEFT JOIN `tabSales Invoice` si ON si.name = lbs.sales_invoice
		WHERE {where_clause}
		ORDER BY lbs.due_date DESC, la.name ASC
		LIMIT 500
		""",
		params,
		as_dict=True,
	)

	today_date = getdate(nowdate())
	register = []
	summary_by_currency: dict[str, dict] = {}

	for r in rows:
		curr = r.currency or "USD"
		bucket = summary_by_currency.setdefault(
			curr,
			{
				"currency": curr,
				"total_rent_due": 0.0,
				"rent_billed": 0.0,
				"rent_collected": 0.0,
				"outstanding_rent": 0.0,
				"overdue_rent": 0.0,
				"unallocated_payments": 0.0,
				"collection_rate": 0.0,
			},
		)

		expected = flt(r.total_expected_amount)
		bucket["total_rent_due"] += expected

		if r.sales_invoice and r.invoice_docstatus == 1:
			billed = flt(r.invoice_total)
			outstanding = flt(r.invoice_outstanding)
			collected = max(0.0, flt(billed - outstanding))
			days_overdue = max(0, date_diff(today_date, getdate(r.due_date))) if outstanding > 0 else 0

			if outstanding <= 0.005:
				status = "Paid"
			elif collected > 0:
				status = "Overdue" if days_overdue > 0 else "Partly Paid"
			else:
				status = "Overdue" if days_overdue > 0 else "Unpaid"
		else:
			billed = 0.0
			collected = 0.0
			outstanding = expected if r.billing_status == "Pending" else 0.0
			days_overdue = max(0, date_diff(today_date, getdate(r.due_date))) if outstanding > 0 else 0
			status = "Not Invoiced" if r.billing_status == "Pending" else r.billing_status

		if filters.get("status") and status != filters["status"]:
			continue

		bucket["rent_billed"] += billed
		bucket["rent_collected"] += collected
		bucket["outstanding_rent"] += outstanding
		if days_overdue > 0:
			bucket["overdue_rent"] += outstanding

		register.append(
			{
				"company": r.company,
				"tenant": r.tenant,
				"tenant_name": r.tenant_name or r.tenant,
				"property": r.property,
				"property_name": r.property_name or r.property,
				"unit": r.property_unit,
				"unit_name": r.unit_name or r.property_unit,
				"lease": r.lease,
				"billing_period": f"{r.billing_period_start} to {r.billing_period_end}",
				"invoice_number": r.sales_invoice,
				"due_date": str(r.due_date),
				"currency": curr,
				"amount_billed": flt(billed, 2),
				"amount_received": flt(collected, 2),
				"outstanding_amount": flt(outstanding, 2),
				"days_overdue": days_overdue,
				"status": status,
			}
		)

	# Unallocated payments per currency for tenants
	pe_conditions = ["pe.docstatus = 1", "pe.payment_type = 'Receive'", "pe.party_type = 'Customer'", "pe.unallocated_amount > 0"]
	pe_params = {}
	if filters.get("company"):
		pe_conditions.append("pe.company = %(company)s")
		pe_params["company"] = filters["company"]
	if filters.get("tenant"):
		pe_conditions.append("pe.party = %(tenant)s")
		pe_params["tenant"] = filters["tenant"]

	unalloc_rows = frappe.db.sql(
		f"""
		SELECT pe.paid_from_account_currency AS currency, SUM(pe.unallocated_amount) AS unalloc
		FROM `tabPayment Entry` pe
		INNER JOIN `tabCustomer` c ON c.name = pe.party AND c.is_tenant = 1
		WHERE {' AND '.join(pe_conditions)}
		GROUP BY pe.paid_from_account_currency
		""",
		pe_params,
		as_dict=True,
	)
	for u in unalloc_rows:
		curr = u.currency or "USD"
		if curr in summary_by_currency:
			summary_by_currency[curr]["unallocated_payments"] = flt(u.unalloc, 2)

	for bucket in summary_by_currency.values():
		if bucket["rent_billed"] > 0:
			bucket["collection_rate"] = flt((bucket["rent_collected"] / bucket["rent_billed"]) * 100.0, 2)

	return {
		"summary": list(summary_by_currency.values()),
		"register": register,
	}


def receive_rent_payment(
	*,
	company: str,
	tenant: str,
	paid_amount: float,
	mode_of_payment: str | None = None,
	posting_date: str | None = None,
	reference_no: str | None = None,
	reference_date: str | None = None,
	invoices: list[dict] | None = None,
	property_name: str | None = None,
	property_unit: str | None = None,
	remarks: str | None = None,
	submit: bool = True,
) -> str:
	"""Create a native ERPNext Payment Entry for rent collection (single, multi-invoice, or advance)."""
	require_feature("lease_management", "Lease Management")
	amt = flt(paid_amount)
	if amt <= 0:
		frappe.throw(_("Payment amount must be greater than zero."))

	references = []
	if invoices:
		for inv in invoices:
			if isinstance(inv, str):
				inv_name = inv
				alloc = amt if len(invoices) == 1 else flt(
					frappe.db.get_value("Sales Invoice", inv_name, "outstanding_amount")
				)
			else:
				inv_name = inv["sales_invoice"]
				alloc = flt(inv.get("allocated_amount", 0))
			if alloc <= 0:
				continue
			inv_doc = frappe.db.get_value(
				"Sales Invoice",
				inv_name,
				["company", "customer", "outstanding_amount", "docstatus"],
				as_dict=True,
			)
			if not inv_doc or inv_doc.docstatus != 1:
				frappe.throw(_("Sales Invoice {0} is not submitted.").format(inv_name))
			if inv_doc.company != company or inv_doc.customer != tenant:
				frappe.throw(_("Sales Invoice {0} does not match Company/Tenant.").format(inv_name))
			references.append(
				{
					"reference_doctype": "Sales Invoice",
					"reference_name": inv_name,
					"allocated_amount": min(alloc, flt(inv_doc.outstanding_amount)),
				}
			)

	pe = create_payment_entry(
		company=company,
		payment_type="Receive",
		party_type="Customer",
		party=tenant,
		paid_amount=amt,
		posting_date=posting_date or nowdate(),
		mode_of_payment=mode_of_payment,
		reference_no=reference_no,
		reference_date=reference_date,
		references=references or None,
		property_name=property_name,
		property_unit=property_unit,
		remarks=remarks or f"Rent receipt from {tenant}",
		submit=submit,
	)
	return pe.name
