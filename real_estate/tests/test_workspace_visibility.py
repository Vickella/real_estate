from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase

from real_estate.services.workspace import (
	MODULE_PROFILE_NAME,
	apply_recommended_configuration,
	restore_original_module_visibility,
)


class TestWorkspaceVisibility(FrappeTestCase):
	def setUp(self):
		settings = frappe.get_single("Real Estate Settings")
		settings.enable_workspace_configuration = 1
		settings.hide_unrelated_modules = 1
		settings.set_default_workspace = 1
		settings.save(ignore_permissions=True)

	def test_apply_and_restore_module_visibility(self):
		res = apply_recommended_configuration(force_users=0)
		self.assertEqual(res["status"], "applied")
		self.assertTrue(frappe.db.exists("Workspace", "VerityProperty"))
		self.assertEqual(frappe.db.get_value("Workspace", "VerityProperty", "is_hidden"), 0)
		self.assertTrue(frappe.db.exists("Module Profile", MODULE_PROFILE_NAME))

		# Unrelated modules hidden, core ERPNext modules retained
		if frappe.db.exists("Workspace", "Manufacturing"):
			self.assertEqual(frappe.db.get_value("Workspace", "Manufacturing", "is_hidden"), 1)
		if frappe.db.exists("Workspace", "Accounting"):
			self.assertEqual(frappe.db.get_value("Workspace", "Accounting", "is_hidden"), 0)

		# Idempotent re-run
		res2 = apply_recommended_configuration(force_users=0)
		self.assertEqual(res2["status"], "applied")
		self.assertEqual(frappe.db.count("Workspace", {"name": "VerityProperty"}), 1)

		# Reversible restore
		restore_res = restore_original_module_visibility()
		self.assertEqual(restore_res["status"], "restored")
		if frappe.db.exists("Workspace", "Manufacturing"):
			self.assertEqual(frappe.db.get_value("Workspace", "Manufacturing", "is_hidden"), 0)

		# Re-apply for subsequent UI/UAT state
		apply_recommended_configuration(force_users=0)
		self.assertEqual(frappe.db.get_value("Workspace", "VerityProperty", "icon"), "organization")

	def test_dashboard_cards_charts_and_alerts(self):
		from real_estate.api.dashboard import (
			get_billing_vs_collections_chart,
			get_occupancy_chart,
			get_occupancy_rate,
			get_operational_alerts,
			get_property_profitability_chart,
			get_rental_income_trend_chart,
			get_total_properties,
		)

		self.assertIn("value", get_total_properties())
		self.assertIn("value", get_occupancy_rate())
		self.assertIn("datasets", get_billing_vs_collections_chart())
		self.assertIn("datasets", get_occupancy_chart())
		self.assertIn("datasets", get_rental_income_trend_chart())
		self.assertIn("datasets", get_property_profitability_chart())
		self.assertIsInstance(get_operational_alerts(), list)
