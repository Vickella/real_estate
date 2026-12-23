from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document

STAND_TYPES = ("Residential Stand", "Commercial Stand", "Industrial Stand")


class PropertyUnit(Document):
	def validate(self) -> None:
		self.sync_company_from_property()
		self.set_default_currencies()
		self.validate_amounts()
		self.validate_status_override()

	def sync_company_from_property(self) -> None:
		if not self.property:
			return
		prop_company = frappe.db.get_value("Property", self.property, "company")
		if not prop_company:
			frappe.throw(_("Property {0} does not have a Company assigned.").format(self.property))
		if self.company and self.company != prop_company:
			frappe.throw(
				_("Property Unit Company ({0}) must match Property Company ({1}).").format(
					self.company, prop_company
				)
			)
		self.company = prop_company

	def set_default_currencies(self) -> None:
		company_currency = frappe.db.get_value("Company", self.company, "default_currency")
		if not self.rental_currency and company_currency:
			self.rental_currency = company_currency
		if not self.selling_currency and company_currency:
			self.selling_currency = company_currency

	def validate_amounts(self) -> None:
		for field in ("unit_area", "land_area", "standard_rental_amount", "standard_security_deposit", "selling_price", "minimum_deposit"):
			val = self.get(field)
			if val is not None and float(val) < 0:
				frappe.throw(_("{0} cannot be negative.").format(self.meta.get_label(field)))

	def validate_status_override(self) -> None:
		if self.allow_status_override:
			user_roles = set(frappe.get_roles())
			if not (user_roles & {"Real Estate Manager", "Property Manager", "System Manager"}):
				frappe.throw(_("Only a Property Manager or Real Estate Manager can override unit status."))
			if not self.status_override_reason:
				frappe.throw(_("Override Reason is required when Manager Approved Status Override is checked."))
			self.status_override_by = frappe.session.user

	def after_insert(self) -> None:
		self._update_parent_unit_count()

	def on_trash(self) -> None:
		self._update_parent_unit_count()

	def _update_parent_unit_count(self) -> None:
		if self.property and frappe.db.exists("Property", self.property):
			prop = frappe.get_doc("Property", self.property)
			prop.update_unit_count()
