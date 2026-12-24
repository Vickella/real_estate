"""Automated, reversible VerityProperty workspace and module visibility management."""

from __future__ import annotations

import json

import frappe
from frappe import _

DEFAULT_HIDDEN_WORKSPACES = [
	"Manufacturing",
	"Quality",
	"Support",
	"Website",
	"Tools",
	"Integrations",
	"ERPNext Integrations",
	"Build",
	"Subcontracting",
]

DEFAULT_HIDDEN_MODULES = [
	"Manufacturing",
	"Quality Management",
	"Subcontracting",
	"Support",
	"Website",
	"ERPNext Integrations",
	"Integrations",
	"Maintenance",
]

DEFAULT_VISIBLE_MODULES = [
	"Real Estate",
	"Accounts",
	"CRM",
	"Selling",
	"Buying",
	"Stock",
	"Projects",
	"Assets",
	"Setup",
	"Core",
	"Desk",
	"Contacts",
	"Printing",
	"Email",
]

MODULE_PROFILE_NAME = "VerityProperty Standard"


def _parse_lines(value: str | None, fallback: list[str]) -> list[str]:
	if not value:
		return list(fallback)
	return [line.strip() for line in value.replace(",", "\n").splitlines() if line.strip()]


def _snapshot_original_workspaces(settings) -> None:
	"""Capture pre-VerityProperty Workspace is_hidden state once before modifying."""
	if settings.get("original_workspace_state"):
		return
	workspaces = frappe.get_all(
		"Workspace",
		filters={"public": 1},
		fields=["name", "is_hidden", "sequence_id"],
	)
	snapshot = {w.name: {"is_hidden": int(w.is_hidden or 0), "sequence_id": w.sequence_id} for w in workspaces}
	settings.db_set("original_workspace_state", json.dumps(snapshot), update_modified=False)


def ensure_module_profile(hidden_modules: list[str]) -> str:
	"""Create or update the VerityProperty Standard Module Profile idempotently."""
	existing_modules = set(frappe.get_all("Module Def", pluck="name"))
	valid_blocked = [m for m in hidden_modules if m in existing_modules]

	if frappe.db.exists("Module Profile", MODULE_PROFILE_NAME):
		mp = frappe.get_doc("Module Profile", MODULE_PROFILE_NAME)
		current = {r.module for r in mp.block_modules}
		if current == set(valid_blocked):
			return mp.name
	else:
		mp = frappe.new_doc("Module Profile")
		mp.module_profile_name = MODULE_PROFILE_NAME

	mp.set("block_modules", [])
	for mod in valid_blocked:
		mp.append("block_modules", {"module": mod})
	mp.save(ignore_permissions=True)
	return mp.name


@frappe.whitelist()
def refresh_verityproperty_workspace() -> str:
	"""Reload and prominently position the VerityProperty public workspace and native Dashboard."""
	frappe.only_for(("System Manager", "Real Estate Manager"))
	frappe.reload_doc("real_estate", "workspace", "verityproperty", force=True)
	frappe.reload_doc("real_estate", "dashboard", "verityproperty", force=True)
	if frappe.db.exists("Workspace", "VerityProperty"):
		frappe.db.set_value(
			"Workspace",
			"VerityProperty",
			{"public": 1, "is_hidden": 0, "icon": "organization", "sequence_id": 1.0},
			update_modified=False,
		)
	frappe.clear_cache()
	return "VerityProperty"


@frappe.whitelist()
def apply_recommended_configuration(force_users: int = 0) -> dict:
	"""Apply VerityProperty workspace visibility, Module Profile, and default workspace safely."""
	frappe.only_for(("System Manager", "Real Estate Manager"))
	settings = frappe.get_single("Real Estate Settings")
	if not settings.enable_workspace_configuration:
		return {"status": "skipped", "reason": "Workspace configuration disabled"}

	_snapshot_original_workspaces(settings)

	# Populate default text fields if empty
	if not settings.visible_modules:
		settings.db_set("visible_modules", "\n".join(DEFAULT_VISIBLE_MODULES), update_modified=False)
	if not settings.hidden_modules:
		settings.db_set("hidden_modules", "\n".join(DEFAULT_HIDDEN_WORKSPACES), update_modified=False)

	refresh_verityproperty_workspace()

	hidden_ws = _parse_lines(settings.hidden_modules, DEFAULT_HIDDEN_WORKSPACES)
	hidden_mods = [m for m in DEFAULT_HIDDEN_MODULES if m in hidden_ws or m == "Quality Management" and "Quality" in hidden_ws]
	if not hidden_mods:
		hidden_mods = list(DEFAULT_HIDDEN_MODULES)

	ensure_module_profile(hidden_mods)

	hidden_applied = []
	if settings.hide_unrelated_modules:
		for ws_name in hidden_ws:
			if frappe.db.exists("Workspace", ws_name):
				frappe.db.set_value("Workspace", ws_name, "is_hidden", 1, update_modified=False)
				hidden_applied.append(ws_name)

	# Set default workspace for Real Estate users without overwriting explicit customisations unless forced
	updated_users = 0
	if settings.set_default_workspace:
		re_roles = (
			"Real Estate Manager",
			"Property Manager",
			"Leasing Officer",
			"Real Estate Accountant",
			"Rental Cashier",
			"Sales Officer",
			"Development Manager",
			"Maintenance Officer",
		)
		users = frappe.db.sql_list(
			"""
			SELECT DISTINCT u.name
			FROM `tabUser` u
			INNER JOIN `tabHas Role` hr ON hr.parent = u.name
			WHERE u.enabled = 1
			  AND u.user_type = 'System User'
			  AND hr.role IN %s
			""",
			(re_roles,),
		)
		for user in users:
			curr_ws = frappe.db.get_value("User", user, "default_workspace")
			if not curr_ws or int(force_users):
				frappe.db.set_value("User", user, "default_workspace", "VerityProperty", update_modified=False)
				updated_users += 1

	frappe.clear_cache()
	return {
		"status": "applied",
		"hidden_workspaces": hidden_applied,
		"module_profile": MODULE_PROFILE_NAME,
		"updated_users": updated_users,
	}


@frappe.whitelist()
def restore_original_module_visibility() -> dict:
	"""Reversibly restore Workspace visibility to the pre-VerityProperty snapshot."""
	frappe.only_for(("System Manager", "Real Estate Manager"))
	settings = frappe.get_single("Real Estate Settings")
	raw = settings.get("original_workspace_state")
	restored = []
	if raw:
		snapshot = json.loads(raw)
		for ws_name, state in snapshot.items():
			if frappe.db.exists("Workspace", ws_name):
				frappe.db.set_value(
					"Workspace",
					ws_name,
					{"is_hidden": int(state.get("is_hidden", 0))},
					update_modified=False,
				)
				restored.append(ws_name)
	else:
		for ws_name in DEFAULT_HIDDEN_WORKSPACES:
			if frappe.db.exists("Workspace", ws_name):
				frappe.db.set_value("Workspace", ws_name, "is_hidden", 0, update_modified=False)
				restored.append(ws_name)

	frappe.clear_cache()
	return {"status": "restored", "workspaces": restored}
