"""Utility meter reading billing service."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import flt, getdate, nowdate

from real_estate.services.accounting import apply_property_dimensions, get_property_cost_center
from real_estate.services.settings import get_company_settings, require_feature


def bill_meter_reading(reading_name: str, submit: bool = False) -> str:
	"""Create a native Sales Invoice for an unbilled submitted Meter Reading."""
	require_feature("utility_billing", "Utility Billing")
	reading = frappe.get_doc("Meter Reading", reading_name)
	if reading.docstatus != 1:
		frappe.throw(_("Meter Reading {0} must be submitted before billing.").format(reading.name))
	if reading.billing_status == "Billed" and reading.linked_invoice:
		inv_status = frappe.db.get_value("Sales Invoice", reading.linked_invoice, "docstatus")
		if inv_status != 2:
			frappe.throw(_("Meter Reading {0} has already been billed on {1}.").format(reading.name, reading.linked_invoice))
	if flt(reading.charge_amount) <= 0:
		frappe.throw(_("Charge Amount must be greater than zero to bill a Meter Reading."))

	lease_name = reading.lease_reference
	if not lease_name and reading.property_unit:
		lease_name = frappe.db.get_value("Property Unit", reading.property_unit, "current_lease")
	if not lease_name:
		frappe.throw(_("No active Lease Agreement found for Meter Reading {0}.").format(reading.name))

	lease = frappe.get_doc("Lease Agreement", lease_name)
	comp_settings = get_company_settings(reading.company, required=True)
	ownership_type = frappe.db.get_value("Property", reading.property, "ownership_type")
	is_agency = ownership_type == "Third-Party Managed"

	if is_agency:
		income_account = comp_settings.landlord_funds_payable_account
		if not income_account:
			frappe.throw(_("Configure 'Landlord Funds Payable Account' for Third-Party Managed utility billing."))
	else:
		income_account = comp_settings.utility_recovery_account or comp_settings.service_charge_income_account
		if not income_account:
			frappe.throw(_("Configure 'Utility Recovery Account' in Real Estate Company Settings."))

	utility_type = frappe.db.get_value("Utility Meter", reading.meter, "utility_type")
	item_code = (
		comp_settings.default_water_item
		if utility_type == "Water"
		else comp_settings.default_electricity_item
		if utility_type == "Electricity"
		else comp_settings.default_service_charge_item
	) or ("RE-WATER" if utility_type == "Water" else "RE-ELECTRICITY")

	if not frappe.db.exists("Item", item_code):
		item_code = comp_settings.default_rental_item or "RE-RENT"

	si = frappe.new_doc("Sales Invoice")
	si.company = reading.company
	si.customer = lease.tenant
	si.currency = reading.currency or lease.currency
	si.posting_date = getdate(nowdate())
	si.due_date = si.posting_date
	if comp_settings.tenant_receivable_account:
		si.debit_to = comp_settings.tenant_receivable_account

	cost_center = get_property_cost_center(reading.property, reading.company)
	si.append(
		"items",
		{
			"item_code": item_code,
			"description": _("{0} Consumption ({1} units @ {2}) - Meter {3}").format(
				utility_type, reading.consumption, reading.applicable_rate, reading.meter
			),
			"qty": flt(reading.consumption) or 1,
			"rate": flt(reading.applicable_rate) if flt(reading.consumption) > 0 else flt(reading.charge_amount),
			"income_account": income_account,
			"cost_center": cost_center,
		},
	)
	si.remarks = f"Utility Meter Reading {reading.name} | Meter {reading.meter}"
	apply_property_dimensions(si, property_name=reading.property, property_unit=reading.property_unit)
	si.set_missing_values()
	si.calculate_taxes_and_totals()
	si.insert()
	if submit:
		si.submit()

	frappe.db.set_value(
		"Meter Reading",
		reading.name,
		{"billing_status": "Billed", "linked_invoice": si.name},
	)
	return si.name
