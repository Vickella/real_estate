from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase


class TestInstallation(FrappeTestCase):
	def test_roles_and_custom_fields_exist(self):
		for role in ("Real Estate Manager", "Property Manager", "Leasing Officer", "Real Estate Accountant", "Rental Cashier"):
			self.assertTrue(frappe.db.exists("Role", role), f"Missing role {role}")

		self.assertTrue(frappe.db.exists("Custom Field", {"dt": "Customer", "fieldname": "is_tenant"}))
		self.assertTrue(frappe.db.exists("Custom Field", {"dt": "Project", "fieldname": "is_real_estate_project"}))

	def test_property_accounting_dimension_exists(self):
		self.assertTrue(frappe.db.exists("Accounting Dimension", {"document_type": "Property"}))

	def test_default_property_types_and_items_exist(self):
		self.assertTrue(frappe.db.exists("Property Type", "Residential"))
		self.assertTrue(frappe.db.exists("Property Type", "Commercial"))
		self.assertTrue(frappe.db.exists("Item", "RE-RENT"))
