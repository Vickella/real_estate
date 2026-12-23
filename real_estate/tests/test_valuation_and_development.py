from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.tests.helpers import ensure_test_company_setup


class TestValuationAndDevelopment(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()

	def test_ias40_fair_value_gain_and_inventory_rejection(self):
		inv_prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "IAS 40 Mall",
				"company": self.company,
				"property_type": "Commercial",
				"ownership_type": "Company Owned",
				"accounting_classification": "Investment Property",
				"applicable_valuation_policy": "Fair Value Model (IAS 40)",
				"purchase_cost": 100000,
			}
		).insert(ignore_permissions=True)

		val = frappe.get_doc(
			{
				"doctype": "Property Valuation",
				"company": self.company,
				"property": inv_prop.name,
				"valuation_date": "2026-06-30",
				"valuation_type": "Approved Accounting Valuation",
				"currency": self.accounts["currency"],
				"previous_carrying_amount": 100000,
				"current_fair_value": 125000,
				"accounting_treatment": "IAS 40 Fair Value Gain / Loss",
			}
		).insert(ignore_permissions=True)
		val.submit()
		val.reload()
		self.assertEqual(flt(val.valuation_movement), 25000.0)
		self.assertTrue(bool(val.linked_journal_entry))

		# Inventory property must reject IAS 40 fair value gain posting
		stock_prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Inventory Stands",
				"company": self.company,
				"property_type": "Development Estate",
				"ownership_type": "Company Owned",
				"accounting_classification": "Property Inventory Held for Sale",
				"purchase_cost": 50000,
			}
		).insert(ignore_permissions=True)
		bad_val = frappe.get_doc(
			{
				"doctype": "Property Valuation",
				"company": self.company,
				"property": stock_prop.name,
				"valuation_date": "2026-06-30",
				"valuation_type": "Approved Accounting Valuation",
				"currency": self.accounts["currency"],
				"previous_carrying_amount": 50000,
				"current_fair_value": 60000,
				"accounting_treatment": "IAS 40 Fair Value Gain / Loss",
			}
		).insert(ignore_permissions=True)
		self.assertRaises(frappe.ValidationError, bad_val.submit)
