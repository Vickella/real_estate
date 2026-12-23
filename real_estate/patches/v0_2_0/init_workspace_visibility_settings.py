from __future__ import annotations

import frappe


def execute() -> None:
	if not frappe.db.exists("DocType", "Real Estate Settings"):
		return
	settings = frappe.get_single("Real Estate Settings")
	if not settings.visible_modules and not settings.hidden_modules:
		settings.enable_workspace_configuration = 1
		settings.hide_unrelated_modules = 1
		settings.set_default_workspace = 1
		settings.save(ignore_permissions=True)
