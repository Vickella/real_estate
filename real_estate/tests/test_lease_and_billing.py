from __future__ import annotations

import frappe
from frappe.tests.utils import FrappeTestCase
from frappe.utils import flt

from real_estate.tests.helpers import ensure_customer, ensure_test_company_setup


class TestLeaseAndBilling(FrappeTestCase):
	def setUp(self):
		self.company, self.accounts = ensure_test_company_setup()
		self.tenant = ensure_customer("RE Test Tenant A")
		self.prop = frappe.get_doc(
			{
				"doctype": "Property",
				"property_name": "Verity Plaza Test",
				"company": self.company,
				"property_type": "Commercial",
				"ownership_type": "Company Owned",
				"accounting_classification": "Investment Property",
				"cost_center": self.accounts["cost_center"],
			}
		).insert(ignore_permissions=True)
		self.unit = frappe.get_doc(
			{
				"doctype": "Property Unit",
				"unit_name": "Suite 101",
				"property": self.prop.name,
				"unit_type": "Office",
				"available_for": "Rent",
				"standard_rental_amount": 1000,
				"rental_currency": self.accounts["currency"],
			}
		).insert(ignore_permissions=True)

	def test_lease_lifecycle_billing_and_duplicate_prevention(self):
		lease = frappe.get_doc(
			{
				"doctype": "Lease Agreement",
				"company": self.company,
				"tenant": self.tenant,
				"property": self.prop.name,
				"property_unit": self.unit.name,
				"lease_start_date": "2026-01-01",
				"lease_end_date": "2026-03-31",
				"billing_start_date": "2026-01-01",
				"currency": self.accounts["currency"],
				"rental_amount": 1000,
				"billing_frequency": "Monthly",
			}
		).insert(ignore_permissions=True)
		lease.submit()
		lease.reload()

		self.assertEqual(lease.lease_status, "Active")
		self.assertEqual(len(lease.billing_schedule), 3)
		self.assertEqual(frappe.db.get_value("Property Unit", self.unit.name, "unit_status"), "Occupied")

		# Overlapping lease must be rejected
		overlap = frappe.get_doc(
			{
				"doctype": "Lease Agreement",
				"company": self.company,
				"tenant": self.tenant,
				"property": self.prop.name,
				"property_unit": self.unit.name,
				"lease_start_date": "2026-02-01",
				"lease_end_date": "2026-04-30",
				"currency": self.accounts["currency"],
				"rental_amount": 1000,
				"billing_frequency": "Monthly",
			}
		)
		self.assertRaises(frappe.ValidationError, overlap.insert)

		# Generate and submit first invoice
		row_name = lease.billing_schedule[0].name
		inv_name = lease.generate_rental_invoice(schedule_row_name=row_name, submit=1)
		si = frappe.get_doc("Sales Invoice", inv_name)
		self.assertEqual(si.docstatus, 1)
		self.assertEqual(flt(si.grand_total), 1000.0)
		self.assertEqual(si.property, self.prop.name)

		# Duplicate invoice generation for same schedule row must fail
		self.assertRaises(frappe.ValidationError, lease.generate_rental_invoice, schedule_row_name=row_name, submit=1)

		# Verify GL entries balance and carry Property dimension
		gl = frappe.db.sql(
			"SELECT SUM(debit) AS dr, SUM(credit) AS cr, COUNT(*) AS cnt FROM `tabGL Entry` WHERE voucher_no=%s AND is_cancelled=0 AND property=%s",
			(inv_name, self.prop.name),
			as_dict=True,
		)[0]
		self.assertGreaterEqual(gl.cnt, 2)
		self.assertAlmostEqual(flt(gl.dr), flt(gl.cr), places=2)
