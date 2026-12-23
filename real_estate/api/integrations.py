"""Safe runtime detection for optional VerityCore ecosystem applications."""

from __future__ import annotations

import frappe

OPTIONAL_VERITY_APPS = (
	"verity_ai",
	"verity_payroll",
	"veritytax",
	"frappe_fiscalisation",
	"verityguard",
	"paynow_gateway",
	"frappe_paynow",
)


@frappe.whitelist()
def get_available_integrations() -> dict[str, bool]:
	installed = set(frappe.get_installed_apps())
	return {app: app in installed for app in OPTIONAL_VERITY_APPS}
