from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.tests.helpers import ensure_customer, ensure_test_company_setup


class TestPropertySales(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()
		self.buyer = ensure_customer("RE Test Stand Buyer")
		self.prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Sunrise Estate",
				"company": self.company,
				"property_type": "Development Estate",
				"ownership_type": "Company Owned",
				"accounting_classification": "Property Inventory Held for Sale",
			}
		).insert(ignore_permissions=True)
		self.stand = frappe.get_doc(
			{
				"doctype": "Property Unit",
				"unit_name": "Stand 10",
				"stand_number": "10",
				"property": self.prop.name,
				"unit_type": "Residential Stand",
				"available_for": "Sale",
				"selling_price": 10000,
				"selling_currency": self.accounts["currency"],
			}
		).insert(ignore_permissions=True)

	def test_sale_instalments_advance_and_revenue_recognition(self):
		psa = frappe.get_doc(
			{
				"doctype": "Property Sale Agreement",
				"company": self.company,
				"buyer": self.buyer,
				"property": self.prop.name,
				"property_unit": self.stand.name,
				"selling_currency": self.accounts["currency"],
				"agreed_selling_price": 10000,
				"deposit_required": 2000,
				"payment_plan": "Monthly Instalments",
				"number_of_instalments": 4,
			}
		).insert(ignore_permissions=True)
		psa.submit()
		psa.reload()

		self.assertEqual(len(psa.instalment_schedule), 5)
		total_inst = sum(flt(r.instalment_amount) for r in psa.instalment_schedule)
		self.assertAlmostEqual(total_inst, 10000.0, places=2)

		psa.receive_payment(10000, self.accounts["bank"], "2026-01-10")
		psa.reload()
		self.assertEqual(psa.agreement_status, "Fully Settled")
		self.assertEqual(psa.revenue_recognised, 0)

		je_name = psa.recognise_revenue("2026-01-15", 6000)
		psa.reload()
		self.assertEqual(psa.revenue_recognised, 1)
		self.assertEqual(psa.revenue_journal_entry, je_name)
		psa.complete_transfer()
		self.assertEqual(frappe.db.get_value("Property Unit", self.stand.name, "unit_status"), "Sold")
