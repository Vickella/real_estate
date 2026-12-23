from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase

from real_estate.services.collections import get_collections_dashboard_and_register
from real_estate.tests.helpers import ensure_test_company_setup


class TestSecurityAndPortals(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()

	def test_disabled_feature_blocks_creation_and_company_override(self):
		cs = frappe.get_doc("Real Estate Company Settings", self.company)
		cs.use_site_feature_defaults = 0
		cs.enable_property_valuation = 0
		cs.save(ignore_permissions=True)
		try:
			prop = frappe.get_doc(
				{
					"doctype": "Property",
					"property_name": "Company Feature Gate Test",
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
			cs.use_site_feature_defaults = 1
			cs.enable_property_valuation = 1
			cs.save(ignore_permissions=True)

	def test_bulk_unit_creation_and_duplicate_rejection(self):
		prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Bulk Estate Test",
				"company": self.company,
				"property_type": "Development Estate",
				"ownership_type": "Company Owned",
				"accounting_classification": "Property Inventory Held for Sale",
			}
		).insert(ignore_permissions=True)
		created = prop.create_bulk_units(prefix="Lot-", start_number=1, end_number=3)
		self.assertEqual(len(created), 3)
		self.assertRaises(frappe.ValidationError, prop.create_bulk_units, prefix="Lot-", start_number=2, end_number=4)

	def test_collections_pagination_and_kpis(self):
		res = get_collections_dashboard_and_register({"company": self.company}, page=1, page_size=10)
		self.assertIn("summary", res)
		self.assertIn("register", res)
		self.assertEqual(res["page"], 1)
		self.assertEqual(res["page_size"], 10)
