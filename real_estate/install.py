"""Automated, idempotent, non-destructive installation and setup for VerityProperty."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields

ROLES = [
	"Real Estate Manager",
	"Property Manager",
	"Leasing Officer",
	"Real Estate Accountant",
	"Rental Cashier",
	"Sales Officer",
	"Development Manager",
	"Maintenance Officer",
	"Internal Auditor",
	"Tenant Portal User",
	"Landlord Portal User",
	"Buyer Portal User",
]

DEFAULT_PROPERTY_TYPES = [
	{"property_type_name": "Residential", "category": "Residential", "is_land": 0},
	{"property_type_name": "Commercial", "category": "Commercial", "is_land": 0},
	{"property_type_name": "Industrial", "category": "Industrial", "is_land": 0},
	{"property_type_name": "Agricultural", "category": "Agricultural", "is_land": 1},
	{"property_type_name": "Mixed Use", "category": "Mixed Use", "is_land": 0},
	{"property_type_name": "Vacant Land", "category": "Land", "is_land": 1},
	{"property_type_name": "Development Estate", "category": "Development Estate", "is_land": 1},
	{"property_type_name": "Other", "category": "Other", "is_land": 0},
]

DEFAULT_SERVICE_ITEMS = [
	{"item_code": "RE-RENT", "item_name": "Rent", "description": "Property Rental Charge"},
	{"item_code": "RE-SERVICE-CHARGE", "item_name": "Service Charge", "description": "Property Service Charge"},
	{"item_code": "RE-WATER", "item_name": "Water Charge", "description": "Water Utility Recovery"},
	{"item_code": "RE-ELECTRICITY", "item_name": "Electricity Charge", "description": "Electricity Utility Recovery"},
	{"item_code": "RE-PARKING", "item_name": "Parking Charge", "description": "Parking Bay Rental"},
	{"item_code": "RE-MAINT-RECOVERY", "item_name": "Maintenance Recovery", "description": "Tenant Maintenance Recovery"},
	{"item_code": "RE-MGMT-FEE", "item_name": "Property Management Fee", "description": "Third-Party Property Management Fee"},
	{"item_code": "RE-RESERVATION-FEE", "item_name": "Reservation Fee", "description": "Property / Stand Reservation Fee"},
	{"item_code": "RE-PROPERTY-SALE", "item_name": "Property Sale", "description": "Property / Stand Sale"},
]

CUSTOM_FIELDS = {
	"Customer": [
		{
			"fieldname": "real_estate_section",
			"fieldtype": "Section Break",
			"label": "Real Estate",
			"insert_after": "represents_company",
			"collapsible": 1,
		},
		{
			"fieldname": "is_tenant",
			"fieldtype": "Check",
			"label": "Is Tenant",
			"insert_after": "real_estate_section",
		},
		{
			"fieldname": "tenant_reference",
			"fieldtype": "Data",
			"label": "Tenant Reference",
			"insert_after": "is_tenant",
			"depends_on": "eval:doc.is_tenant",
		},
		{
			"fieldname": "preferred_communication_method",
			"fieldtype": "Select",
			"label": "Preferred Communication Method",
			"options": "\nEmail\nPhone\nWhatsApp\nSMS",
			"insert_after": "tenant_reference",
		},
	],
	"Project": [
		{
			"fieldname": "real_estate_dev_section",
			"fieldtype": "Section Break",
			"label": "Real Estate Development",
			"insert_after": "is_active",
			"collapsible": 1,
		},
		{
			"fieldname": "is_real_estate_project",
			"fieldtype": "Check",
			"label": "Is Real Estate Project",
			"insert_after": "real_estate_dev_section",
		},
		{
			"fieldname": "re_property",
			"fieldtype": "Link",
			"label": "Property",
			"options": "Property",
			"insert_after": "is_real_estate_project",
			"depends_on": "eval:doc.is_real_estate_project",
		},
		{
			"fieldname": "re_development_type",
			"fieldtype": "Select",
			"label": "Development Type",
			"options": "\nStand Servicing\nResidential Estate\nCommercial Complex\nMixed Use\nRefurbishment",
			"insert_after": "re_property",
			"depends_on": "eval:doc.is_real_estate_project",
		},
		{
			"fieldname": "re_development_phase",
			"fieldtype": "Data",
			"label": "Development Phase",
			"insert_after": "re_development_type",
			"depends_on": "eval:doc.is_real_estate_project",
		},
		{
			"fieldname": "re_planned_units",
			"fieldtype": "Int",
			"label": "Planned Units",
			"insert_after": "re_development_phase",
			"depends_on": "eval:doc.is_real_estate_project",
		},
		{
			"fieldname": "re_development_status",
			"fieldtype": "Select",
			"label": "Development Status",
			"options": "\nPlanned\nIn Progress\nCompleted\nOn Hold",
			"insert_after": "re_planned_units",
			"depends_on": "eval:doc.is_real_estate_project",
		},
		{
			"fieldname": "re_budgeted_development_cost",
			"fieldtype": "Currency",
			"label": "Budgeted Development Cost",
			"insert_after": "re_development_status",
			"depends_on": "eval:doc.is_real_estate_project",
		},
	],
}


def after_install() -> None:
	"""Idempotent post-install setup for VerityProperty."""
	from real_estate.services.workspace import apply_recommended_configuration

	ensure_roles()
	ensure_uoms()
	ensure_custom_fields()
	ensure_property_types()
	ensure_service_items()
	ensure_accounting_dimensions()
	ensure_settings()
	apply_recommended_configuration(force_users=0)
	frappe.db.commit()


def after_migrate() -> None:
	"""Keep custom fields, roles, and accounting dimensions synchronized on migrate."""
	from real_estate.services.workspace import apply_recommended_configuration

	ensure_roles()
	ensure_uoms()
	ensure_custom_fields()
	ensure_property_types()
	ensure_service_items()
	ensure_accounting_dimensions()
	apply_recommended_configuration(force_users=0)


def ensure_uoms() -> None:
	for uom_name in ("Square Metre", "Hectare"):
		if not frappe.db.exists("UOM", uom_name):
			frappe.get_doc({"doctype": "UOM", "uom_name": uom_name, "enabled": 1}).insert(
				ignore_permissions=True
			)


def ensure_roles() -> None:
	for role_name in ROLES:
		if not frappe.db.exists("Role", role_name):
			role = frappe.get_doc({"doctype": "Role", "role_name": role_name, "desk_access": 1})
			if role_name in ("Tenant Portal User", "Landlord Portal User", "Buyer Portal User"):
				role.desk_access = 0
			role.insert(ignore_permissions=True)


def ensure_custom_fields() -> None:
	create_custom_fields(CUSTOM_FIELDS, ignore_validate=True)


def ensure_property_types() -> None:
	for pt in DEFAULT_PROPERTY_TYPES:
		if not frappe.db.exists("Property Type", pt["property_type_name"]):
			frappe.get_doc({"doctype": "Property Type", **pt, "is_active": 1}).insert(
				ignore_permissions=True
			)


def ensure_service_items() -> None:
	item_group = frappe.db.get_value("Item Group", {"is_group": 0}, "name") or "Services"
	if not frappe.db.exists("Item Group", item_group):
		item_group = "All Item Groups"
	if not frappe.db.exists("Item Group", item_group):
		# Fresh ERPNext site before Setup Wizard: Item Groups are created by Setup Wizard.
		return
	uom = frappe.db.exists("UOM", "Nos") and "Nos" or frappe.db.get_value("UOM", {}, "name")
	if not uom:
		return

	for item_def in DEFAULT_SERVICE_ITEMS:
		if frappe.db.exists("Item", item_def["item_code"]):
			continue
		if frappe.db.exists("Item", {"item_name": item_def["item_name"], "is_stock_item": 0}):
			continue
		doc = frappe.get_doc(
			{
				"doctype": "Item",
				"item_code": item_def["item_code"],
				"item_name": item_def["item_name"],
				"description": item_def["description"],
				"item_group": item_group,
				"stock_uom": uom,
				"is_stock_item": 0,
				"is_sales_item": 1,
				"is_purchase_item": 1,
			}
		)
		doc.insert(ignore_permissions=True)


def ensure_accounting_dimensions() -> None:
	"""Create Property Accounting Dimension safely via ERPNext's Accounting Dimension DocType."""
	from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
		make_dimension_in_accounting_doctypes,
	)

	if not frappe.db.exists("DocType", "Property"):
		return

	if not frappe.db.exists("Accounting Dimension", {"document_type": "Property"}):
		dim = frappe.get_doc(
			{
				"doctype": "Accounting Dimension",
				"document_type": "Property",
				"label": "Property",
			}
		)
		dim.flags.ignore_permissions = True
		dim.insert()
		make_dimension_in_accounting_doctypes(doc=dim)


def ensure_settings() -> None:
	if frappe.db.exists("DocType", "Real Estate Settings"):
		settings = frappe.get_single("Real Estate Settings")
		if not settings.default_billing_frequency:
			settings.default_billing_frequency = "Monthly"
			settings.save(ignore_permissions=True)
