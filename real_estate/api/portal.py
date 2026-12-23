"""Server-side isolated Tenant, Landlord, and Buyer Portal APIs."""

from __future__ import annotations

import frappe
from frappe import _

from real_estate.services.settings import require_feature


def _get_portal_customer() -> str:
	if frappe.session.user == "Guest":
		frappe.throw(_("Authentication required."), frappe.AuthenticationError)
	customer = frappe.db.get_value(
		"Portal User", {"user": frappe.session.user, "parenttype": "Customer"}, "parent"
	)
	if not customer:
		frappe.throw(_("No Customer profile is linked to your user account."), frappe.PermissionError)
	return customer


def _get_portal_supplier() -> str:
	if frappe.session.user == "Guest":
		frappe.throw(_("Authentication required."), frappe.AuthenticationError)
	supplier = frappe.db.get_value(
		"Portal User", {"user": frappe.session.user, "parenttype": "Supplier"}, "parent"
	)
	if not supplier:
		frappe.throw(_("No Landlord Supplier profile is linked to your user account."), frappe.PermissionError)
	return supplier


@frappe.whitelist()
def get_tenant_portal_summary() -> dict:
	require_feature("tenant_portal", "Tenant Portal")
	customer = _get_portal_customer()

	leases = frappe.get_all(
		"Lease Agreement",
		filters={"tenant": customer, "docstatus": 1},
		fields=["name", "property", "property_unit", "lease_start_date", "lease_end_date", "rental_amount", "currency", "lease_status"],
		order_by="lease_start_date desc",
	)
	# Restrict Sales Invoices strictly to those linked to this tenant's leases or real estate properties
	lease_inv_names = frappe.db.sql_list(
		"""
		SELECT DISTINCT lbs.sales_invoice
		FROM `tabLease Billing Schedule` lbs
		INNER JOIN `tabLease Agreement` la ON la.name = lbs.parent
		WHERE la.tenant = %s AND la.docstatus = 1 AND lbs.sales_invoice IS NOT NULL AND lbs.sales_invoice != ''
		""",
		(customer,),
	)
	invoices = []
	if lease_inv_names:
		invoices = frappe.get_all(
			"Sales Invoice",
			filters={"customer": customer, "docstatus": 1, "name": ["in", lease_inv_names]},
			fields=["name", "posting_date", "due_date", "grand_total", "outstanding_amount", "currency", "status"],
			order_by="posting_date desc",
			limit=50,
		)

	deposits = frappe.get_all(
		"Security Deposit",
		filters={"tenant": customer},
		fields=["name", "lease_agreement", "required_amount", "amount_received", "deposit_balance", "currency", "deposit_status"],
	)
	maintenance = frappe.get_all(
		"Property Maintenance",
		filters={"tenant": customer},
		fields=["name", "property", "property_unit", "maintenance_category", "priority", "maintenance_status", "reported_date"],
		order_by="reported_date desc",
		limit=30,
	)
	return {
		"customer": customer,
		"leases": leases,
		"invoices": invoices,
		"deposits": deposits,
		"maintenance": maintenance,
	}


@frappe.whitelist()
def submit_tenant_maintenance_request(lease_name: str, category: str, description: str, priority: str = "Medium") -> str:
	require_feature("tenant_portal", "Tenant Portal")
	customer = _get_portal_customer()

	lease = frappe.db.get_value(
		"Lease Agreement",
		lease_name,
		["tenant", "company", "property", "property_unit", "docstatus"],
		as_dict=True,
	)
	if not lease or lease.docstatus != 1 or lease.tenant != customer:
		frappe.throw(_("You are not authorised to log maintenance for this lease."), frappe.PermissionError)

	require_feature("property_maintenance", "Property Maintenance", company=lease.company)
	doc = frappe.get_doc(
		{
			"doctype": "Property Maintenance",
			"company": lease.company,
			"property": lease.property,
			"property_unit": lease.property_unit,
			"lease_agreement": lease_name,
			"tenant": customer,
			"maintenance_category": category,
			"priority": priority,
			"description": frappe.utils.escape_html(description),
		}
	)
	doc.insert(ignore_permissions=True)
	return doc.name


@frappe.whitelist()
def get_landlord_portal_summary() -> dict:
	require_feature("landlord_portal", "Landlord Portal")
	supplier = _get_portal_supplier()

	properties = frappe.get_all(
		"Property",
		filters={"landlord": supplier},
		fields=["name", "property_name", "company", "property_status", "number_of_units"],
	)
	prop_names = [p.name for p in properties] or ["__none__"]
	units = frappe.get_all(
		"Property Unit",
		filters={"property": ["in", prop_names]},
		fields=["name", "unit_name", "property", "unit_status", "standard_rental_amount", "rental_currency"],
	)
	settlements = frappe.get_all(
		"Landlord Settlement",
		filters={"landlord": supplier, "docstatus": 1},
		fields=["name", "settlement_date", "period_start", "period_end", "rental_collections", "management_fees", "amount_payable", "amount_paid", "currency", "settlement_status"],
		order_by="settlement_date desc",
		limit=30,
	)
	maintenance = frappe.get_all(
		"Property Maintenance",
		filters={"property": ["in", prop_names]},
		fields=["name", "property", "property_unit", "maintenance_category", "maintenance_status", "actual_cost", "approved_by_landlord"],
		order_by="reported_date desc",
		limit=30,
	)
	return {
		"landlord": supplier,
		"properties": properties,
		"units": units,
		"settlements": settlements,
		"maintenance": maintenance,
	}


@frappe.whitelist()
def get_buyer_portal_summary() -> dict:
	require_feature("buyer_portal", "Buyer Portal")
	customer = _get_portal_customer()

	agreements = frappe.get_all(
		"Property Sale Agreement",
		filters={"buyer": customer, "docstatus": ["<", 2]},
		fields=[
			"name",
			"property",
			"property_unit",
			"agreement_date",
			"selling_currency",
			"agreed_selling_price",
			"discount_amount",
			"total_amount_paid",
			"agreement_status",
			"ownership_transfer_status",
		],
		order_by="agreement_date desc",
	)
	agr_names = [a.name for a in agreements] or ["__none__"]
	instalments = frappe.get_all(
		"Property Sale Instalment",
		filters={"parent": ["in", agr_names]},
		fields=["parent", "instalment_number", "due_date", "instalment_amount", "amount_paid", "outstanding_amount", "status"],
		order_by="due_date asc",
	)
	return {
		"buyer": customer,
		"agreements": agreements,
		"instalments": instalments,
	}
