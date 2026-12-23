"""Rental billing schedule generation, proration, escalation, and native Sales Invoice creation."""

from __future__ import annotations

import calendar
from datetime import date

import frappe
from frappe import _
from frappe.utils import add_days, add_months, date_diff, flt, get_last_day, getdate, now_datetime, nowdate

from real_estate.services.accounting import apply_property_dimensions, create_journal_entry, get_property_cost_center
from real_estate.services.settings import get_company_settings, get_real_estate_settings, is_feature_enabled

FREQUENCY_MONTHS = {
	"Monthly": 1,
	"Quarterly": 3,
	"Half-Yearly": 6,
	"Annually": 12,
}


def _clamp_day(year: int, month: int, day: int) -> date:
	last_day = calendar.monthrange(year, month)[1]
	return date(year, month, min(max(1, day), last_day))


def _next_period_end(period_start: date, frequency: str) -> date:
	if frequency == "Weekly":
		return add_days(period_start, 6)
	months = FREQUENCY_MONTHS.get(frequency, 1)
	if period_start.day == 1:
		target = add_months(period_start, months - 1)
		return get_last_day(target)
	return add_days(add_months(period_start, months), -1)


def _compute_proration_factor(
	period_start: date,
	period_end: date,
	full_period_start: date,
	full_period_end: date,
	method: str,
) -> float:
	if method == "No Proration":
		return 1.0
	if period_start == full_period_start and period_end == full_period_end:
		return 1.0

	occupied_days = date_diff(period_end, period_start) + 1
	if occupied_days <= 0:
		return 0.0

	if method == "30-Day Month":
		return min(1.0, flt(occupied_days) / 30.0)

	total_days = date_diff(full_period_end, full_period_start) + 1
	if total_days <= 0:
		return 1.0
	return min(1.0, flt(occupied_days) / flt(total_days))


def get_effective_base_rent(lease_doc, period_start: date) -> float:
	"""Resolve base rent effective on period_start from escalation rules or header escalation settings."""
	base_rent = flt(lease_doc.rental_amount)

	rules = sorted(
		[r for r in (lease_doc.get("escalation_schedule") or []) if r.effective_date],
		key=lambda r: getdate(r.effective_date),
	)
	if rules:
		current_rent = base_rent
		for rule in rules:
			if getdate(rule.effective_date) <= period_start:
				if rule.escalation_method == "Fixed Percentage":
					current_rent = flt(current_rent * (1.0 + flt(rule.percentage) / 100.0), 2)
				elif rule.escalation_method == "Fixed Amount":
					current_rent = flt(current_rent + flt(rule.amount), 2)
				elif rule.escalation_method == "Manual New Rental" and flt(rule.new_rental_amount) > 0:
					current_rent = flt(rule.new_rental_amount, 2)
		return current_rent

	method = lease_doc.get("rent_escalation_method")
	first_esc = lease_doc.get("first_escalation_date")
	if not method or method in ("None", "Manual") or not first_esc:
		return base_rent

	esc_date = getdate(first_esc)
	if period_start < esc_date:
		return base_rent

	esc_months = FREQUENCY_MONTHS.get(lease_doc.get("escalation_frequency") or "Annually", 12)
	current_rent = base_rent
	while esc_date <= period_start:
		if method == "Fixed Percentage":
			current_rent = flt(current_rent * (1.0 + flt(lease_doc.get("rent_escalation_percentage")) / 100.0), 2)
		elif method == "Fixed Amount":
			current_rent = flt(current_rent + flt(lease_doc.get("rent_escalation_amount")), 2)
		esc_date = add_months(esc_date, esc_months)
	return current_rent


def _charge_applies_to_period(charge, period_start: date, period_end: date) -> bool:
	if not charge.active:
		return False
	if charge.effective_from and getdate(charge.effective_from) > period_end:
		return False
	if charge.effective_to and getdate(charge.effective_to) < period_start:
		return False
	if charge.charge_method == "One-Off" and charge.billing_frequency == "One-Off":
		if not charge.effective_from:
			return False
		eff = getdate(charge.effective_from)
		return period_start <= eff <= period_end
	return True


def _charge_multiplier(charge, lease_frequency: str, period_start: date, period_end: date) -> float:
	"""Scale a charge rate accurately when charge frequency differs from lease billing frequency."""
	c_freq = charge.billing_frequency or lease_frequency
	if c_freq == "One-Off" or c_freq == lease_frequency:
		return 1.0
	lease_months = FREQUENCY_MONTHS.get(lease_frequency, 1)
	charge_months = FREQUENCY_MONTHS.get(c_freq, 1)
	if charge_months <= lease_months:
		return flt(lease_months / charge_months, 4)
	# e.g. Annual charge on a Monthly lease: only bill in the anniversary month of effective_from or period_start
	anchor = getdate(charge.effective_from) if charge.effective_from else period_start
	if period_start.month == anchor.month:
		return 1.0
	return 0.0


def build_billing_schedule(lease_doc, preserve_invoiced: bool = True) -> list[dict]:
	"""Generate deterministic billing schedule rows for a Lease Agreement."""
	start_date = getdate(lease_doc.billing_start_date or lease_doc.lease_start_date)
	end_date = getdate(lease_doc.lease_end_date or add_months(start_date, 12))
	if end_date < start_date:
		frappe.throw(_("Lease End Date cannot be before Billing Start Date."))

	existing_by_key = {}
	if preserve_invoiced:
		for row in lease_doc.get("billing_schedule") or []:
			if row.billing_key:
				existing_by_key[row.billing_key] = row

	frequency = lease_doc.billing_frequency or "Monthly"
	due_day = int(lease_doc.rental_due_day or 1)
	billing_mode = lease_doc.get("billing_mode") or "In Advance"
	proration_method = lease_doc.get("rental_proration_method") or "Actual Days in Month"
	rent_free_start = getdate(lease_doc.rent_free_start) if lease_doc.get("rent_free_start") else None
	rent_free_end = getdate(lease_doc.rent_free_end) if lease_doc.get("rent_free_end") else None

	rows: list[dict] = []
	cursor = start_date
	while cursor <= end_date:
		full_end = _next_period_end(cursor, frequency)
		period_end = min(full_end, end_date)
		billing_key = f"{lease_doc.name}::{cursor.isoformat()}::{period_end.isoformat()}"

		existing = existing_by_key.get(billing_key)
		if existing and existing.billing_status == "Invoiced" and existing.sales_invoice:
			rows.append(existing.as_dict())
			cursor = add_days(period_end, 1)
			continue

		proration = _compute_proration_factor(cursor, period_end, cursor, full_end, proration_method)
		effective_rent = get_effective_base_rent(lease_doc, cursor)
		base_rent = flt(effective_rent * proration, 2)

		if rent_free_start and rent_free_end:
			if cursor >= rent_free_start and period_end <= rent_free_end:
				base_rent = 0.0
			elif not (period_end < rent_free_start or cursor > rent_free_end):
				overlap_start = max(cursor, rent_free_start)
				overlap_end = min(period_end, rent_free_end)
				free_days = date_diff(overlap_end, overlap_start) + 1
				total_days = date_diff(period_end, cursor) + 1
				if total_days > 0:
					base_rent = flt(base_rent * max(0.0, (total_days - free_days) / total_days), 2)

		additional = 0.0
		for charge in lease_doc.get("lease_charges") or []:
			if _charge_applies_to_period(charge, cursor, period_end):
				mult = _charge_multiplier(charge, frequency, cursor, period_end)
				additional += flt(charge.rate) * flt(charge.quantity or 1) * mult
		additional = flt(additional, 2)

		invoice_date = cursor if billing_mode == "In Advance" else period_end
		if frequency == "Weekly":
			due_date = invoice_date
		else:
			due_date = _clamp_day(invoice_date.year, invoice_date.month, due_day)
			if due_date < invoice_date:
				due_date = invoice_date

		rows.append(
			{
				"billing_key": billing_key,
				"billing_period_start": cursor,
				"billing_period_end": period_end,
				"invoice_date": invoice_date,
				"due_date": due_date,
				"base_rent": base_rent,
				"additional_charges": additional,
				"discount_amount": 0.0,
				"tax_amount": 0.0,
				"total_expected_amount": flt(base_rent + additional, 2),
				"billing_status": "Pending",
			}
		)
		cursor = add_days(period_end, 1)

	return rows


def generate_invoice_for_schedule_row(
	lease_name: str,
	schedule_row_name: str | None = None,
	submit: bool = False,
	allow_reissue: bool = False,
) -> str:
	"""Create a native ERPNext Sales Invoice for a Lease Billing Schedule row with concurrency & duplicate protection."""
	lease = frappe.get_doc("Lease Agreement", lease_name)
	if lease.docstatus != 1:
		frappe.throw(_("Lease Agreement {0} must be submitted before generating invoices.").format(lease.name))
	if lease.lease_status in ("Terminated", "Expired", "Cancelled"):
		frappe.throw(_("Cannot bill a {0} Lease Agreement.").format(lease.lease_status))

	company_settings = get_company_settings(lease.company, required=True)
	ownership_type = frappe.db.get_value("Property", lease.property, "ownership_type")
	is_agency = ownership_type == "Third-Party Managed"

	if is_agency:
		income_account = company_settings.landlord_funds_payable_account
		if not income_account:
			frappe.throw(
				_(
					"Third-Party Managed Property requires 'Landlord Funds Payable Account' in "
					"Real Estate Company Settings for {0} so agency collections are not booked as company revenue."
				).format(lease.company)
			)
	else:
		income_account = company_settings.rental_income_account
		if not income_account:
			frappe.throw(
				_("Please configure 'Rental Income Account' in Real Estate Company Settings for {0}.").format(
					lease.company
				)
			)

	target_row = None
	for row in lease.billing_schedule:
		if schedule_row_name and row.name == schedule_row_name:
			target_row = row
			break
		if not schedule_row_name and row.billing_status == "Pending":
			target_row = row
			break

	if not target_row:
		frappe.throw(_("No pending billing schedule row found for Lease {0}.").format(lease.name))

	# Lock the row in DB to prevent concurrent duplicate invoice creation
	locked = frappe.db.sql(
		"""
		SELECT name, sales_invoice, billing_status, billing_key
		FROM `tabLease Billing Schedule`
		WHERE name = %s
		FOR UPDATE
		""",
		(target_row.name,),
		as_dict=True,
	)
	if not locked:
		frappe.throw(_("Billing schedule row {0} no longer exists.").format(target_row.name))

	row_state = locked[0]
	if row_state.sales_invoice:
		inv_docstatus = frappe.db.get_value("Sales Invoice", row_state.sales_invoice, "docstatus")
		if inv_docstatus != 2:
			frappe.throw(
				_("Sales Invoice {0} has already been generated for this billing period.").format(
					row_state.sales_invoice
				)
			)
		if not allow_reissue:
			frappe.throw(
				_("Previous Sales Invoice {0} was cancelled. Use Reissue to generate a replacement.").format(
					row_state.sales_invoice
				)
			)

	billing_key = row_state.billing_key or f"{lease.name}::{target_row.billing_period_start}::{target_row.billing_period_end}"
	marker = f"[RE-BILL:{billing_key}]"
	existing_inv = frappe.db.sql(
		"""
		SELECT name FROM `tabSales Invoice`
		WHERE company = %s AND customer = %s AND docstatus != 2 AND remarks LIKE %s
		LIMIT 1
		""",
		(lease.company, lease.tenant, f"%{marker}%"),
		as_dict=True,
	)
	if existing_inv:
		frappe.db.set_value(
			"Lease Billing Schedule",
			target_row.name,
			{"sales_invoice": existing_inv[0].name, "billing_status": "Invoiced"},
		)
		return existing_inv[0].name

	si = frappe.new_doc("Sales Invoice")
	si.company = lease.company
	si.customer = lease.tenant
	si.currency = lease.currency
	si.posting_date = getdate(target_row.invoice_date)
	si.set_posting_time = 1
	si.due_date = max(getdate(target_row.due_date), si.posting_date)
	if company_settings.tenant_receivable_account:
		rec_curr = frappe.db.get_value("Account", company_settings.tenant_receivable_account, "account_currency")
		if rec_curr == lease.currency:
			si.debit_to = company_settings.tenant_receivable_account
	if company_settings.default_sales_tax_template and not is_agency:
		si.taxes_and_charges = company_settings.default_sales_tax_template

	cost_center = get_property_cost_center(lease.property, lease.company)
	rental_item = company_settings.default_rental_item or "RE-RENT"
	if not frappe.db.exists("Item", rental_item):
		frappe.throw(_("Default Rental Item {0} does not exist.").format(rental_item))

	if flt(target_row.base_rent) > 0:
		si.append(
			"items",
			{
				"item_code": rental_item,
				"item_name": _("Rent ({0} to {1})").format(
					target_row.billing_period_start, target_row.billing_period_end
				),
				"description": _("Rental for {0} ({1} to {2})").format(
					lease.property_unit or lease.property,
					target_row.billing_period_start,
					target_row.billing_period_end,
				),
				"qty": 1,
				"rate": flt(target_row.base_rent),
				"income_account": income_account,
				"cost_center": cost_center,
			},
		)

	for charge in lease.get("lease_charges") or []:
		if _charge_applies_to_period(
			charge, getdate(target_row.billing_period_start), getdate(target_row.billing_period_end)
		):
			mult = _charge_multiplier(
				charge,
				lease.billing_frequency or "Monthly",
				getdate(target_row.billing_period_start),
				getdate(target_row.billing_period_end),
			)
			if mult <= 0:
				continue
			ch_account = (
				income_account
				if is_agency
				else (charge.income_account or company_settings.service_charge_income_account or income_account)
			)
			si.append(
				"items",
				{
					"item_code": charge.item,
					"description": charge.description or charge.charge_type,
					"qty": flt(charge.quantity or 1) * mult,
					"rate": flt(charge.rate),
					"income_account": ch_account,
					"cost_center": cost_center,
					"item_tax_template": charge.tax_template,
				},
			)

	if not si.items:
		frappe.db.set_value(
			"Lease Billing Schedule",
			target_row.name,
			{"billing_status": "Skipped", "last_processing_attempt": now_datetime(), "error_message": "Zero billable amount"},
		)
		return ""

	si.remarks = f"Lease {lease.name} | {target_row.billing_period_start} to {target_row.billing_period_end} {marker}"
	apply_property_dimensions(si, property_name=lease.property, property_unit=lease.property_unit)
	si.set_missing_values()
	si.calculate_taxes_and_totals()
	si.insert()

	if submit:
		si.submit()

	new_status = "Invoiced" if submit else "Draft Generated"
	frappe.db.set_value(
		"Lease Billing Schedule",
		target_row.name,
		{
			"sales_invoice": si.name,
			"billing_status": new_status,
			"tax_amount": flt(si.total_taxes_and_charges),
			"total_expected_amount": flt(si.grand_total),
			"last_processing_attempt": now_datetime(),
			"error_message": "",
		},
	)
	return si.name


def run_automated_lease_billing() -> dict[str, int]:
	"""Scheduled job: generate rental invoices for active leases due on or before today."""
	if not is_feature_enabled("lease_management") or not is_feature_enabled("automated_billing"):
		return {"processed": 0, "failed": 0}

	settings = get_real_estate_settings()
	mode = settings.automatic_invoice_generation_mode or "Manual"
	if mode == "Manual":
		return {"processed": 0, "failed": 0}

	auto_submit = mode == "Auto Submit" and bool(settings.allow_auto_invoice_submission)
	today_date = getdate(nowdate())

	due_rows = frappe.db.sql(
		"""
		SELECT lbs.name AS row_name, la.name AS lease_name, la.company
		FROM `tabLease Billing Schedule` lbs
		INNER JOIN `tabLease Agreement` la ON la.name = lbs.parent
		WHERE la.docstatus = 1
		  AND la.lease_status IN ('Active', 'Expiring')
		  AND lbs.billing_status = 'Pending'
		  AND (lbs.sales_invoice IS NULL OR lbs.sales_invoice = '')
		  AND lbs.invoice_date <= %s
		ORDER BY lbs.invoice_date ASC
		""",
		(today_date,),
		as_dict=True,
	)

	processed = 0
	failed = 0
	for item in due_rows:
		comp_settings = get_company_settings(item.company, required=False)
		if not comp_settings or not comp_settings.auto_posting_enabled:
			continue
		try:
			generate_invoice_for_schedule_row(item.lease_name, item.row_name, submit=auto_submit)
			processed += 1
		except Exception as exc:
			failed += 1
			frappe.db.set_value(
				"Lease Billing Schedule",
				item.row_name,
				{
					"billing_status": "Failed",
					"last_processing_attempt": now_datetime(),
					"error_message": str(exc)[:500],
				},
			)
			frappe.log_error(frappe.get_traceback(), f"Automated Lease Billing Failed: {item.lease_name}")

	return {"processed": processed, "failed": failed}


def recognise_advance_rental_income(
	company: str,
	lease_name: str,
	amount: float,
	posting_date: str | None = None,
) -> str:
	"""Recognise earned portion from Rental Income Received in Advance via native Journal Entry."""
	lease = frappe.get_doc("Lease Agreement", lease_name)
	comp_settings = get_company_settings(company, required=True)
	adv_acc = comp_settings.rental_income_received_in_advance_account
	inc_acc = comp_settings.rental_income_account
	if not adv_acc or not inc_acc:
		frappe.throw(
			_("Configure both Rental Income Received in Advance Account and Rental Income Account for {0}.").format(
				company
			)
		)

	je = create_journal_entry(
		company=company,
		posting_date=posting_date or nowdate(),
		user_remark=f"Rental income recognition for Lease {lease.name}",
		property_name=lease.property,
		property_unit=lease.property_unit,
		accounts=[
			{"account": adv_acc, "debit_in_account_currency": flt(amount)},
			{"account": inc_acc, "credit_in_account_currency": flt(amount)},
		],
		submit=True,
	)
	return je.name


def run_daily_lease_lifecycle() -> dict[str, int]:
	"""Daily job: activate Scheduled leases on start date and expire ended leases."""
	today_date = getdate(nowdate())
	activated = 0
	expired = 0

	scheduled = frappe.get_all(
		"Lease Agreement",
		filters={"docstatus": 1, "lease_status": "Scheduled", "lease_start_date": ["<=", today_date]},
		pluck="name",
	)
	for name in scheduled:
		doc = frappe.get_doc("Lease Agreement", name)
		if is_feature_enabled("lease_management", company=doc.company):
			doc.activate_lease()
			activated += 1

	ended = frappe.get_all(
		"Lease Agreement",
		filters={"docstatus": 1, "lease_status": ["in", ["Active", "Expiring"]], "lease_end_date": ["<", today_date]},
		pluck="name",
	)
	for name in ended:
		doc = frappe.get_doc("Lease Agreement", name)
		if not frappe.db.exists("Lease Agreement", {"renewed_from_lease": name, "docstatus": 1}):
			doc.db_set("lease_status", "Expired")
			doc._release_units()
			expired += 1

	return {"activated": activated, "expired": expired}
