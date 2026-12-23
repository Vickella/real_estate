"""Permission helpers and query conditions for VerityProperty."""

from __future__ import annotations

import frappe


def get_allowed_companies_for_user(user: str | None = None) -> list[str]:
	"""Return list of companies allowed for user via User Permissions, or empty if unrestricted."""
	user = user or frappe.session.user
	if user == "Administrator" or "System Manager" in frappe.get_roles(user):
		return []
	return frappe.get_all(
		"User Permission",
		filters={"user": user, "allow": "Company"},
		pluck="for_value",
	)


def get_company_permission_query(doctype: str, user: str | None = None) -> str:
	"""Return SQL condition restricting records to companies permitted for user."""
	allowed = get_allowed_companies_for_user(user)
	if not allowed:
		return ""
	escaped = ", ".join(frappe.db.escape(c) for c in allowed)
	return f"`tab{doctype}`.`company` in ({escaped})"


def property_permission_query(user: str | None = None) -> str:
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if "Landlord Portal User" in roles and "System Manager" not in roles and "Property Manager" not in roles:
		suppliers = frappe.get_all(
			"Portal User",
			filters={"user": user, "parenttype": "Supplier"},
			pluck="parent",
		)
		if not suppliers:
			return "1=0"
		escaped = ", ".join(frappe.db.escape(s) for s in suppliers)
		return f"`tabProperty`.`landlord` in ({escaped})"
	return get_company_permission_query("Property", user)


def lease_permission_query(user: str | None = None) -> str:
	user = user or frappe.session.user
	roles = frappe.get_roles(user)
	if "Tenant Portal User" in roles and "System Manager" not in roles and "Leasing Officer" not in roles:
		customers = frappe.get_all(
			"Portal User",
			filters={"user": user, "parenttype": "Customer"},
			pluck="parent",
		)
		if not customers:
			return "1=0"
		escaped = ", ".join(frappe.db.escape(c) for c in customers)
		return f"`tabLease Agreement`.`tenant` in ({escaped})"
	return get_company_permission_query("Lease Agreement", user)


def _make_company_pqc(doctype: str):
	def _pqc(user: str | None = None) -> str:
		return get_company_permission_query(doctype, user)

	return _pqc


property_unit_permission_query = _make_company_pqc("Property Unit")
security_deposit_permission_query = _make_company_pqc("Security Deposit")
property_sale_permission_query = _make_company_pqc("Property Sale Agreement")
pma_permission_query = _make_company_pqc("Property Management Agreement")
landlord_settlement_permission_query = _make_company_pqc("Landlord Settlement")
inspection_permission_query = _make_company_pqc("Property Inspection")
maintenance_permission_query = _make_company_pqc("Property Maintenance")
utility_meter_permission_query = _make_company_pqc("Utility Meter")
meter_reading_permission_query = _make_company_pqc("Meter Reading")
valuation_permission_query = _make_company_pqc("Property Valuation")
dev_alloc_permission_query = _make_company_pqc("Development Cost Allocation")
company_settings_permission_query = _make_company_pqc("Real Estate Company Settings")
