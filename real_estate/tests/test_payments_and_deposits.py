from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.services.collections import receive_rent_payment
from real_estate.tests.helpers import ensure_customer, ensure_test_company_setup


class TestPaymentsAndDeposits(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()
		self.tenant = ensure_customer("RE Test Tenant Deposit")
		self.prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Deposit Test Heights",
				"company": self.company,
				"property_type": "Residential",
				"ownership_type": "Company Owned",
				"accounting_classification": "Investment Property",
			}
		).insert(ignore_permissions=True)
		self.unit = frappe.get_doc(
			{
				"doctype": "Property Unit",
				"unit_name": "Apt 2B",
				"property": self.prop.name,
				"unit_type": "Apartment",
				"available_for": "Rent",
			}
		).insert(ignore_permissions=True)
		self.lease = frappe.get_doc(
			{
				"doctype": "Lease Agreement",
				"company": self.company,
				"tenant": self.tenant,
				"property": self.prop.name,
				"property_unit": self.unit.name,
				"lease_start_date": "2026-01-01",
				"lease_end_date": "2026-02-28",
				"currency": self.accounts["currency"],
				"rental_amount": 500,
				"security_deposit_required": 500,
				"billing_frequency": "Monthly",
			}
		).insert(ignore_permissions=True)
		self.lease.submit()
		self.lease.reload()

	def test_security_deposit_collection_refund_and_application(self):
		dep = frappe.get_doc(
			{
				"doctype": "Security Deposit",
				"company": self.company,
				"lease_agreement": self.lease.name,
				"tenant": self.tenant,
				"property": self.prop.name,
				"property_unit": self.unit.name,
				"currency": self.accounts["currency"],
				"required_amount": 500,
			}
		).insert(ignore_permissions=True)

		dep.collect(500, self.accounts["bank"], "2026-01-01")
		dep.reload()
		self.assertEqual(flt(dep.deposit_balance), 500.0)
		self.assertEqual(dep.deposit_status, "Held")

		# Excess refund must fail
		self.assertRaises(frappe.ValidationError, dep.refund, 600, self.accounts["bank"], "2026-01-15")

		# Partial refund of 200
		dep.refund(200, self.accounts["bank"], "2026-01-15")
		dep.reload()
		self.assertEqual(flt(dep.deposit_balance), 300.0)

		# Apply remaining 300 against generated invoice
		inv_name = self.lease.generate_rental_invoice(schedule_row_name=self.lease.billing_schedule[0].name, submit=1)
		dep.apply_to_invoice(inv_name, 300, "2026-01-20")
		dep.reload()
		self.assertEqual(flt(dep.deposit_balance), 0.0)
		self.assertEqual(flt(frappe.db.get_value("Sales Invoice", inv_name, "outstanding_amount")), 200.0)

		# Pay remaining 200 via Payment Entry
		pe_name = receive_rent_payment(
			company=self.company,
			tenant=self.tenant,
			paid_amount=200,
			paid_to=None,
			invoices=[inv_name],
			property_name=self.prop.name,
			property_unit=self.unit.name,
		) if False else receive_rent_payment(
			company=self.company,
			tenant=self.tenant,
			paid_amount=200,
			invoices=[inv_name],
			property_name=self.prop.name,
			property_unit=self.unit.name,
		)
		self.assertTrue(frappe.db.exists("Payment Entry", pe_name))
		self.assertEqual(flt(frappe.db.get_value("Sales Invoice", inv_name, "outstanding_amount")), 0.0)
