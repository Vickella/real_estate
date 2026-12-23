from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.services.collections import receive_rent_payment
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

	def test_agency_billing_partial_receipts_and_landlord_settlement(self):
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
		self.assertEqual(si.items[0].income_account, self.accounts["landlord_payable"])

		# Jan partial payment: 400, Feb partial payment: 600
		receive_rent_payment(
			company=self.company,
			tenant=self.tenant,
			paid_amount=400,
			posting_date="2026-01-15",
			invoices=[inv_name],
			property_name=self.prop.name,
			property_unit=self.unit.name,
		)
		receive_rent_payment(
			company=self.company,
			tenant=self.tenant,
			paid_amount=600,
			posting_date="2026-02-05",
			invoices=[inv_name],
			property_name=self.prop.name,
			property_unit=self.unit.name,
		)

		# Jan settlement must capture exactly 400 collection & 40 fee -> 360 payable
		jan_set = frappe.get_doc(
			{
				"doctype": "Landlord Settlement",
				"company": self.company,
				"management_agreement": pma.name,
				"landlord": self.landlord,
				"period_start": "2026-01-01",
				"period_end": "2026-01-31",
				"settlement_date": "2026-01-31",
				"currency": self.accounts["currency"],
			}
		).insert(ignore_permissions=True)
		jan_set.fetch_unsettled_transactions()
		jan_set.reload()
		self.assertEqual(flt(jan_set.rental_collections), 400.0)
		self.assertEqual(flt(jan_set.management_fees), 40.0)
		self.assertEqual(flt(jan_set.amount_payable), 360.0)
		jan_set.submit()
		jan_set.execute_payout(200)
		jan_set.reload()
		self.assertEqual(jan_set.settlement_status, "Partially Settled")
		# Exceeding remaining 160 must fail
		self.assertRaises(frappe.ValidationError, jan_set.execute_payout, 200)
		jan_set.execute_payout(160)
		jan_set.reload()
		self.assertEqual(jan_set.settlement_status, "Settled")

		# Feb settlement must capture remaining 600 collection (never duplicating Jan's 400)
		feb_set = frappe.get_doc(
			{
				"doctype": "Landlord Settlement",
				"company": self.company,
				"management_agreement": pma.name,
				"landlord": self.landlord,
				"period_start": "2026-02-01",
				"period_end": "2026-02-28",
				"settlement_date": "2026-02-28",
				"currency": self.accounts["currency"],
			}
		).insert(ignore_permissions=True)
		feb_set.fetch_unsettled_transactions()
		feb_set.reload()
		self.assertEqual(flt(feb_set.rental_collections), 600.0)
		self.assertEqual(flt(feb_set.management_fees), 60.0)
		self.assertEqual(flt(feb_set.amount_payable), 540.0)
