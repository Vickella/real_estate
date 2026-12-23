"""Calendar event aggregation API for Real Estate Calendar page."""

from __future__ import annotations

import json

import frappe
from frappe.utils import getdate


@frappe.whitelist()
def get_calendar_events(
	start: str,
	end: str,
	filters: str | dict | None = None,
) -> list[dict]:
	frappe.has_permission("Property", "read", throw=True)
	if isinstance(filters, str):
		filters = json.loads(filters) if filters else {}
	filters = filters or {}

	start_date = getdate(start)
	end_date = getdate(end)
	event_type_filter = filters.get("event_type")
	events: list[dict] = []
	seen_keys: set[str] = set()

	def add_event(key: str, title: str, event_date: str, event_type: str, color: str, doctype: str, docname: str, details: str = ""):
		if key in seen_keys:
			return
		if event_type_filter and event_type_filter != event_type:
			return
		seen_keys.add(key)
		events.append(
			{
				"id": key,
				"title": title,
				"start": str(event_date),
				"allDay": True,
				"color": color,
				"event_type": event_type,
				"doctype": doctype,
				"docname": docname,
				"details": details,
			}
		)

	company_cond = "AND company = %(company)s" if filters.get("company") else ""
	prop_cond = "AND property = %(property)s" if filters.get("property") else ""
	params = {
		"start": start_date,
		"end": end_date,
		"company": filters.get("company"),
		"property": filters.get("property"),
		"tenant": filters.get("tenant"),
	}

	# 1. Lease Start & Expiry
	tenant_cond = "AND tenant = %(tenant)s" if filters.get("tenant") else ""
	leases = frappe.db.sql(
		f"""
		SELECT name, tenant_name, property, lease_start_date, lease_end_date, lease_status
		FROM `tabLease Agreement`
		WHERE docstatus = 1 {company_cond} {prop_cond} {tenant_cond}
		  AND ((lease_start_date BETWEEN %(start)s AND %(end)s) OR (lease_end_date BETWEEN %(start)s AND %(end)s))
		""",
		params,
		as_dict=True,
	)
	for l in leases:
		if start_date <= getdate(l.lease_start_date) <= end_date:
			add_event(f"lease-start-{l.name}", f"Lease Start: {l.tenant_name}", l.lease_start_date, "Lease Start", "#2563eb", "Lease Agreement", l.name, f"Property: {l.property}")
		if start_date <= getdate(l.lease_end_date) <= end_date:
			add_event(f"lease-end-{l.name}", f"Lease Expiry: {l.tenant_name}", l.lease_end_date, "Lease Expiry", "#dc2626", "Lease Agreement", l.name, f"Property: {l.property}")

	# 2. Rent Due Dates
	rent_dues = frappe.db.sql(
		f"""
		SELECT lbs.name, la.name AS lease, la.tenant_name, lbs.due_date, lbs.total_expected_amount, la.currency
		FROM `tabLease Billing Schedule` lbs
		INNER JOIN `tabLease Agreement` la ON la.name = lbs.parent
		WHERE la.docstatus = 1 AND lbs.billing_status IN ('Pending', 'Invoiced')
		  AND lbs.due_date BETWEEN %(start)s AND %(end)s
		  {company_cond.replace('company', 'la.company')}
		  {prop_cond.replace('property', 'la.property')}
		  {tenant_cond.replace('tenant', 'la.tenant')}
		""",
		params,
		as_dict=True,
	)
	for r in rent_dues:
		add_event(f"rent-due-{r.name}", f"Rent Due: {r.tenant_name} ({r.currency} {r.total_expected_amount})", r.due_date, "Rent Due", "#d97706", "Lease Agreement", r.lease)

	# 3. Inspections
	inspections = frappe.db.sql(
		f"""
		SELECT name, property, inspection_type, inspection_date, inspection_status
		FROM `tabProperty Inspection`
		WHERE inspection_date BETWEEN %(start)s AND %(end)s
		  {company_cond} {prop_cond}
		""",
		params,
		as_dict=True,
	)
	for i in inspections:
		add_event(f"insp-{i.name}", f"{i.inspection_type} Inspection ({i.property})", i.inspection_date, "Inspection", "#0891b2", "Property Inspection", i.name, f"Status: {i.inspection_status}")

	# 4. Maintenance deadlines
	maints = frappe.db.sql(
		f"""
		SELECT name, property, maintenance_category, expected_completion_date, maintenance_status
		FROM `tabProperty Maintenance`
		WHERE expected_completion_date BETWEEN %(start)s AND %(end)s
		  AND maintenance_status NOT IN ('Completed', 'Cancelled')
		  {company_cond} {prop_cond}
		""",
		params,
		as_dict=True,
	)
	for m in maints:
		add_event(f"maint-{m.name}", f"Maintenance: {m.maintenance_category} ({m.property})", m.expected_completion_date, "Maintenance", "#ea580c", "Property Maintenance", m.name)

	# 5. Insurance Renewal
	insurances = frappe.db.sql(
		f"""
		SELECT name, property_name, insurance_expiry_date
		FROM `tabProperty`
		WHERE insurance_expiry_date BETWEEN %(start)s AND %(end)s
		  {company_cond}
		""",
		params,
		as_dict=True,
	)
	for p in insurances:
		add_event(f"ins-{p.name}", f"Insurance Renewal: {p.property_name}", p.insurance_expiry_date, "Insurance Renewal", "#059669", "Property", p.name)

	# 6. Property Sale Instalments & Reservations (if DocType exists)
	if frappe.db.exists("DocType", "Property Sale Agreement"):
		insts = frappe.db.sql(
			f"""
			SELECT psi.name, psa.name AS agreement, psa.buyer_name, psi.due_date, psi.instalment_amount, psa.selling_currency
			FROM `tabProperty Sale Instalment` psi
			INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
			WHERE psa.docstatus = 1 AND psi.status != 'Paid'
			  AND psi.due_date BETWEEN %(start)s AND %(end)s
			  {company_cond.replace('company', 'psa.company')}
			  {prop_cond.replace('property', 'psa.property')}
			""",
			params,
			as_dict=True,
		)
		for ins in insts:
			add_event(f"inst-{ins.name}", f"Instalment Due: {ins.buyer_name} ({ins.selling_currency} {ins.instalment_amount})", ins.due_date, "Instalment Due", "#7c3aed", "Property Sale Agreement", ins.agreement)

	return events
