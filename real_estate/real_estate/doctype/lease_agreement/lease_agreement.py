from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate, nowdate

from real_estate.services.billing import build_billing_schedule, generate_invoice_for_schedule_row
from real_estate.services.settings import require_feature


class LeaseAgreement(Document):
	def validate(self) -> None:
		require_feature("lease_management", "Lease Management")
		self.validate_dates_and_amounts()
		self.validate_company_and_units()
		self.validate_overlapping_leases()

	def validate_dates_and_amounts(self) -> None:
		if getdate(self.lease_end_date) < getdate(self.lease_start_date):
			frappe.throw(_("Lease End Date cannot be before Lease Start Date."))
		if self.billing_start_date and getdate(self.billing_start_date) < getdate(self.lease_start_date):
			frappe.throw(_("Billing Start Date cannot be before Lease Start Date."))
		if flt(self.rental_amount) < 0:
			frappe.throw(_("Rental Amount cannot be negative."))
		if flt(self.security_deposit_required) < 0:
			frappe.throw(_("Security Deposit Required cannot be negative."))
		if self.rental_due_day is not None and not (1 <= int(self.rental_due_day) <= 28):
			frappe.throw(_("Rental Due Day must be between 1 and 28."))
		if self.rent_free_start and self.rent_free_end:
			if getdate(self.rent_free_end) < getdate(self.rent_free_start):
				frappe.throw(_("Rent-Free End cannot be before Rent-Free Start."))

	def get_all_unit_names(self) -> list[str]:
		units = []
		if self.property_unit:
			units.append(self.property_unit)
		for row in self.get("lease_units") or []:
			if row.property_unit and row.property_unit not in units:
				units.append(row.property_unit)
		return units

	def validate_company_and_units(self) -> None:
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if prop_company != self.company:
			frappe.throw(
				_("Property {0} belongs to Company {1}, not {2}.").format(
					self.property, prop_company, self.company
				)
			)

		for unit_name in self.get_all_unit_names():
			unit_data = frappe.db.get_value(
				"Property Unit",
				unit_name,
				["property", "company", "unit_status", "available_for"],
				as_dict=True,
			)
			if not unit_data:
				frappe.throw(_("Property Unit {0} does not exist.").format(unit_name))
			if unit_data.company != self.company:
				frappe.throw(
					_("Property Unit {0} belongs to Company {1}, not {2}.").format(
						unit_name, unit_data.company, self.company
					)
				)
			if unit_data.property != self.property:
				frappe.throw(
					_("Property Unit {0} belongs to Property {1}, not {2}.").format(
						unit_name, unit_data.property, self.property
					)
				)
			if unit_data.unit_status in ("Sold", "Inactive"):
				frappe.throw(
					_("Property Unit {0} is {1} and cannot be leased.").format(
						unit_name, unit_data.unit_status
					)
				)
			if unit_data.available_for not in ("Rent", "Both"):
				frappe.throw(
					_("Property Unit {0} is configured as '{1}' and is not available for Rent.").format(
						unit_name, unit_data.available_for
					)
				)

	def validate_overlapping_leases(self) -> None:
		units = self.get_all_unit_names()
		if not units:
			return

		active_statuses = ("Approved", "Scheduled", "Active", "Expiring")
		for unit_name in units:
			overlaps = frappe.db.sql(
				"""
				SELECT DISTINCT la.name, la.lease_start_date, la.lease_end_date
				FROM `tabLease Agreement` la
				LEFT JOIN `tabLease Unit` lu ON lu.parent = la.name
				WHERE la.name != %s
				  AND la.docstatus = 1
				  AND la.lease_status IN %s
				  AND (la.property_unit = %s OR lu.property_unit = %s)
				  AND la.lease_start_date <= %s
				  AND la.lease_end_date >= %s
				LIMIT 1
				""",
				(
					self.name or "",
					active_statuses,
					unit_name,
					unit_name,
					self.lease_end_date,
					self.lease_start_date,
				),
				as_dict=True,
			)
			if overlaps:
				ov = overlaps[0]
				frappe.throw(
					_("Property Unit {0} already has an overlapping Lease {1} ({2} to {3}).").format(
						unit_name, ov.name, ov.lease_start_date, ov.lease_end_date
					)
				)

	def before_submit(self) -> None:
		if not self.billing_schedule:
			rows = build_billing_schedule(self, preserve_invoiced=False)
			for r in rows:
				self.append("billing_schedule", r)

	def on_submit(self) -> None:
		today_date = getdate(nowdate())
		if getdate(self.lease_start_date) > today_date:
			self.db_set("lease_status", "Scheduled")
		else:
			self.db_set("lease_status", "Active")
			self._occupy_units()

		# Mark customer as tenant
		if self.tenant and not frappe.db.get_value("Customer", self.tenant, "is_tenant"):
			frappe.db.set_value("Customer", self.tenant, "is_tenant", 1)

	def on_cancel(self) -> None:
		self.db_set("lease_status", "Cancelled")
		self._release_units()

	def _occupy_units(self) -> None:
		for unit_name in self.get_all_unit_names():
			frappe.db.set_value(
				"Property Unit",
				unit_name,
				{
					"unit_status": "Occupied",
					"current_tenant": self.tenant,
					"current_lease": self.name,
				},
			)

	def _release_units(self) -> None:
		for unit_name in self.get_all_unit_names():
			curr = frappe.db.get_value("Property Unit", unit_name, "current_lease")
			if curr == self.name:
				frappe.db.set_value(
					"Property Unit",
					unit_name,
					{
						"unit_status": "Available",
						"current_tenant": None,
						"current_lease": None,
					},
				)

	@frappe.whitelist()
	def generate_billing_schedule_action(self) -> int:
		if self.docstatus == 2:
			frappe.throw(_("Cannot generate billing schedule for a cancelled lease."))
		rows = build_billing_schedule(self, preserve_invoiced=True)
		self.set("billing_schedule", [])
		for r in rows:
			self.append("billing_schedule", r)
		self.save()
		return len(rows)

	@frappe.whitelist()
	def activate_lease(self) -> str:
		if self.docstatus != 1:
			frappe.throw(_("Only submitted leases can be activated."))
		if self.lease_status not in ("Scheduled", "Approved"):
			frappe.throw(_("Lease is already {0}.").format(self.lease_status))
		self.db_set("lease_status", "Active")
		self._occupy_units()
		return "Active"

	@frappe.whitelist()
	def generate_rental_invoice(
		self, schedule_row_name: str | None = None, submit: int = 0, allow_reissue: int = 0
	) -> str:
		return generate_invoice_for_schedule_row(
			self.name,
			schedule_row_name=schedule_row_name,
			submit=bool(int(submit)),
			allow_reissue=bool(int(allow_reissue)),
		)

	@frappe.whitelist()
	def record_notice(self, notice_date: str, termination_date: str, reason: str | None = None) -> None:
		if self.docstatus != 1:
			frappe.throw(_("Only submitted leases can record termination notice."))
		self.db_set("notice_date", getdate(notice_date))
		self.db_set("termination_date", getdate(termination_date))
		if reason:
			self.db_set("termination_reason", reason)

	@frappe.whitelist()
	def terminate_lease(self, termination_date: str, reason: str | None = None) -> str:
		if self.docstatus != 1:
			frappe.throw(_("Only submitted leases can be terminated."))
		term_date = getdate(termination_date)
		self.db_set("termination_date", term_date)
		if reason:
			self.db_set("termination_reason", reason)
		self.db_set("lease_status", "Terminated")

		for row in self.billing_schedule:
			if row.billing_status == "Pending" and not row.sales_invoice and getdate(row.billing_period_start) > term_date:
				frappe.db.set_value("Lease Billing Schedule", row.name, "billing_status", "Skipped")

		self._release_units()
		return "Terminated"

	@frappe.whitelist()
	def renew_lease(
		self,
		new_start_date: str,
		new_end_date: str,
		new_rental_amount: float | None = None,
	) -> str:
		if self.docstatus != 1:
			frappe.throw(_("Only submitted leases can be renewed."))
		new_lease = frappe.copy_doc(self)
		new_lease.lease_start_date = getdate(new_start_date)
		new_lease.lease_end_date = getdate(new_end_date)
		new_lease.billing_start_date = getdate(new_start_date)
		new_lease.actual_occupation_date = None
		if new_rental_amount is not None and flt(new_rental_amount) > 0:
			new_lease.rental_amount = flt(new_rental_amount)
		new_lease.renewed_from_lease = self.name
		new_lease.lease_status = "Draft"
		new_lease.notice_date = None
		new_lease.termination_date = None
		new_lease.termination_reason = None
		new_lease.set("billing_schedule", [])
		new_lease.insert()
		self.db_set("lease_status", "Renewed")
		return new_lease.name
