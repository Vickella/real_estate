from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.services.accounting import create_journal_entry
from real_estate.services.development import get_project_cost_summary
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

	def test_sale_instalments_wip_allocation_and_controlled_revenue_recognition(self):
		# Create a Real Estate Project and post 6000 into Development WIP
		project = frappe.get_doc(
			{
				"doctype": "Project",
				"project_name": f"Sunrise Dev {frappe.generate_hash(length=5)}",
				"company": self.company,
				"is_real_estate_project": 1,
				"re_property": self.prop.name,
				"re_budgeted_development_cost": 10000,
			}
		).insert(ignore_permissions=True)

		create_journal_entry(
			company=self.company,
			posting_date="2026-01-05",
			user_remark="Test WIP Expenditure",
			property_name=self.prop.name,
			accounts=[
				{"account": self.accounts["wip"], "debit_in_account_currency": 6000, "project": project.name},
				{"account": self.accounts["bank"], "credit_in_account_currency": 6000},
			],
			submit=True,
		)

		summary = get_project_cost_summary(project.name, self.company)
		self.assertEqual(flt(summary["remaining_unallocated_wip"]), 6000.0)

		# Allocate WIP to Stand 10 via Development Cost Allocation
		dca = frappe.get_doc(
			{
				"doctype": "Development Cost Allocation",
				"company": self.company,
				"project": project.name,
				"property": self.prop.name,
				"posting_date": "2026-01-06",
				"allocation_method": "Equal",
				"total_allocated_amount": 6000,
				"units": [{"property_unit": self.stand.name, "allocated_amount": 6000}],
			}
		).insert(ignore_permissions=True)
		dca.submit()
		self.assertEqual(flt(frappe.db.get_value("Property Unit", self.stand.name, "allocated_cost")), 6000.0)
		self.assertEqual(flt(get_project_cost_summary(project.name, self.company)["remaining_unallocated_wip"]), 0.0)

		psa = frappe.get_doc(
			{
				"doctype": "Property Sale Agreement",
				"company": self.company,
				"buyer": self.buyer,
				"property": self.prop.name,
				"property_unit": self.stand.name,
				"project": project.name,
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

		# Revenue recognition MUST fail until Transfer of Control is approved
		self.assertRaises(frappe.ValidationError, psa.recognise_revenue, "2026-01-15")

		psa.db_set("transfer_of_control_approved", 1)
		psa.db_set("transfer_of_control_date", "2026-01-15")
		je_name = psa.recognise_revenue("2026-01-15")
		psa.reload()
		self.assertEqual(psa.revenue_recognised, 1)
		self.assertEqual(psa.revenue_journal_entry, je_name)
		self.assertEqual(flt(psa.derived_inventory_cost), 6000.0)
		psa.complete_transfer()
		self.assertEqual(frappe.db.get_value("Property Unit", self.stand.name, "unit_status"), "Sold")
