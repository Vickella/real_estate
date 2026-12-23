from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase

from real_estate.tests.helpers import ensure_test_company_setup


class TestSecurityAndPortals(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()

	def test_disabled_feature_blocks_creation(self):
		settings = frappe.get_single("Real Estate Settings")
		settings.enable_property_valuation = 0
		settings.save(ignore_permissions=True)
		try:
			prop = frappe.get_doc(
				{
					"doctype": "Property",
					"property_name": "Feature Gate Test",
					"company": self.company,
					"property_type": "Commercial",
					"ownership_type": "Company Owned",
					"accounting_classification": "Investment Property",
				}
			).insert(ignore_permissions=True)
			val = frappe.get_doc(
				{
					"doctype": "Property Valuation",
					"company": self.company,
					"property": prop.name,
					"valuation_date": "2026-06-30",
					"valuation_type": "Indicative Market Value",
					"currency": self.accounts["currency"],
					"current_fair_value": 50000,
				}
			)
			self.assertRaises(frappe.ValidationError, val.insert)
		finally:
			settings.enable_property_valuation = 1
			settings.save(ignore_permissions=True)
