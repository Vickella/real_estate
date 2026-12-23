"""Whitelisted API endpoints for Rental Collections Desk Page."""

from __future__ import annotations

import json

import frappe
from frappe import _

from real_estate.services.collections import get_collections_dashboard_and_register, receive_rent_payment


@frappe.whitelist()
def get_collections_data(filters: str | dict | None = None) -> dict:
	frappe.has_permission("Lease Agreement", "read", throw=True)
	if isinstance(filters, str):
		filters = json.loads(filters) if filters else {}
	return get_collections_dashboard_and_register(filters)


@frappe.whitelist()
def process_rent_receipt(
	company: str,
	tenant: str,
	paid_amount: float,
	mode_of_payment: str | None = None,
	posting_date: str | None = None,
	reference_no: str | None = None,
	sales_invoice: str | None = None,
	property_name: str | None = None,
	property_unit: str | None = None,
	remarks: str | None = None,
) -> str:
	frappe.has_permission("Payment Entry", "create", throw=True)
	frappe.has_permission("Payment Entry", "submit", throw=True)
	invoices = [sales_invoice] if sales_invoice else None
	return receive_rent_payment(
		company=company,
		tenant=tenant,
		paid_amount=float(paid_amount),
		mode_of_payment=mode_of_payment,
		posting_date=posting_date,
		reference_no=reference_no,
		invoices=invoices,
		property_name=property_name,
		property_unit=property_unit,
		remarks=remarks,
		submit=True,
	)
