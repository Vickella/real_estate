from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.tests.helpers import ensure_customer, ensure_supplier, ensure_test_company_setup


class TestAgencyAndSettlements(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()
		self.landlord = ensure_supplier("RE Test Landlord")
		self.tenant = ensure_customer("RE Test Agency Tenant")
		self.prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Managed Manor",
				"company": self.company,
				"property_type": "Residential",
				"ownership_type": "Third-Party Managed",
				"landlord": self.landlord,
				"accounting_classification": "Third-Party Managed Property",
			}
		).insert(ignore_permissions=True)
		self.unit = frappe.get_doc(
			{
				"doctype": "Property Unit",
				"unit_name": "Unit M1",
				"property": self.prop.name,
				"unit_type": "Apartment",
				"available_for": "Rent",
			}
		).insert(ignore_permissions=True)

	def test_agency_billing_and_landlord_settlement(self):
		pma = frappe.get_doc(
			{
				"doctype": "Property Management Agreement",
				"company": self.company,
				"landlord": self.landlord,
				"agreement_start_date": "2026-01-01",
				"agreement_end_date": "2026-12-31",
				"currency": self.accounts["currency"],
				"fee_calculation_method": "Percentage of Eligible Rent Collected",
				"management_fee_percentage": 10,
				"properties_covered": [{"property": self.prop.name, "active": 1}],
			}
		).insert(ignore_permissions=True)
		pma.submit()

		lease = frappe.get_doc(
			{
				"doctype": "Lease Agreement",
				"company": self.company,
				"tenant": self.tenant,
				"property": self.prop.name,
				"property_unit": self.unit.name,
				"lease_start_date": "2026-01-01",
				"lease_end_date": "2026-01-31",
				"currency": self.accounts["currency"],
				"rental_amount": 1000,
				"billing_frequency": "Monthly",
			}
		).insert(ignore_permissions=True)
		lease.submit()
		lease.reload()

		inv_name = lease.generate_rental_invoice(schedule_row_name=lease.billing_schedule[0].name, submit=1)
		si = frappe.get_doc("Sales Invoice", inv_name)
		# Verify agency invoice credits Landlord Funds Payable, NOT Rental Income
		self.assertEqual(si.items[0].income_account, self.accounts["landlord_payable"])
