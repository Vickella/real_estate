"""Centralized feature-flag and company-settings lookup and enforcement."""

from __future__ import annotations

import frappe
from frappe import _

FEATURE_FIELD_MAP = {
	"lease_management": "enable_lease_management",
	"property_sales": "enable_property_sales",
	"stand_sales": "enable_stand_sales",
	"property_development": "enable_property_development",
	"landlord_management": "enable_landlord_management",
	"security_deposits": "enable_security_deposits",
	"utility_billing": "enable_utility_billing",
	"property_maintenance": "enable_property_maintenance",
	"property_inspections": "enable_property_inspections",
	"property_valuation": "enable_property_valuation",
	"tenant_portal": "enable_tenant_portal",
	"landlord_portal": "enable_landlord_portal",
	"automated_billing": "enable_automated_billing",
	"automated_reminders": "enable_automated_reminders",
	"payment_integration": "enable_payment_integration",
}


def get_real_estate_settings() -> frappe._dict:
	"""Return cached Real Estate Settings single document."""
	return frappe.get_cached_doc("Real Estate Settings")


def is_feature_enabled(feature_key: str) -> bool:
	"""Return True if the given feature key is enabled in Real Estate Settings."""
	fieldname = FEATURE_FIELD_MAP.get(feature_key, feature_key)
	if not frappe.db.exists("DocType", "Real Estate Settings"):
		return False
	settings = get_real_estate_settings()
	return bool(settings.get(fieldname))


def require_feature(feature_key: str, label: str | None = None) -> None:
	"""Raise ValidationError if the given feature is disabled in Real Estate Settings."""
	if not is_feature_enabled(feature_key):
		display = label or feature_key.replace("_", " ").title()
		frappe.throw(
			_("Feature '{0}' is currently disabled in Real Estate Settings.").format(display),
			frappe.ValidationError,
		)


def get_company_settings(company: str, required: bool = True) -> frappe._dict | None:
	"""Return Real Estate Company Settings for the given company."""
	if not company:
		if required:
			frappe.throw(_("Company is required to resolve Real Estate Company Settings."))
		return None

	if not frappe.db.exists("Real Estate Company Settings", company):
		if required:
			frappe.throw(
				_(
					"Real Estate Company Settings not configured for Company {0}. "
					"Please configure company accounts before posting."
				).format(frappe.bold(company))
			)
		return None

	return frappe.get_cached_doc("Real Estate Company Settings", company)


def get_required_account(company: str, account_field: str, label: str | None = None) -> str:
	"""Return a configured account from Real Estate Company Settings, throwing if missing."""
	settings = get_company_settings(company, required=True)
	account = settings.get(account_field)
	if not account:
		display = label or account_field.replace("_", " ").title()
		frappe.throw(
			_("Please configure '{0}' in Real Estate Company Settings for {1}.").format(
				display, frappe.bold(company)
			)
		)
	return account


@frappe.whitelist()
def get_enabled_features() -> dict[str, bool]:
	"""Return dictionary of all feature flags for client-side UI visibility."""
	if not frappe.db.exists("DocType", "Real Estate Settings"):
		return {k: False for k in FEATURE_FIELD_MAP}
	settings = get_real_estate_settings()
	return {k: bool(settings.get(v)) for k, v in FEATURE_FIELD_MAP.items()}
