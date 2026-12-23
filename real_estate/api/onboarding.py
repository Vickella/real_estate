"""Portfolio onboarding helpers with cut-off date protection against duplicate billing."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import getdate

from real_estate.services.billing import build_billing_schedule


@frappe.whitelist()
def onboard_existing_lease(
	*,
	company: str,
	tenant: str,
	property_name: str,
	property_unit: str,
	lease_start_date: str,
	lease_end_date: str,
	rental_amount: float,
	currency: str,
	cutoff_date: str,
	next_billing_date: str,
	billing_frequency: str = "Monthly",
) -> str:
	"""Create and submit an existing active lease while marking periods before cutoff_date as Skipped."""
	frappe.has_permission("Lease Agreement", "create", throw=True)
	frappe.has_permission("Lease Agreement", "submit", throw=True)

	lease = frappe.get_doc(
		{
			"doctype": "Lease Agreement",
			"company": company,
			"tenant": tenant,
			"property": property_name,
			"property_unit": property_unit,
			"lease_start_date": getdate(lease_start_date),
			"lease_end_date": getdate(lease_end_date),
			"billing_start_date": getdate(lease_start_date),
			"rental_amount": rental_amount,
			"currency": currency,
			"billing_frequency": billing_frequency,
		}
	)
	lease.insert()

	cutoff = getdate(cutoff_date)
	next_bill = getdate(next_billing_date)
	rows = build_billing_schedule(lease, preserve_invoiced=False)
	for r in rows:
		if getdate(r["billing_period_end"]) <= cutoff or getdate(r["invoice_date"]) < next_bill:
			r["billing_status"] = "Skipped"
		lease.append("billing_schedule", r)

	lease.save()
	lease.submit()
	return lease.name
