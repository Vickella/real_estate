"""Permission-aware, currency-safe dashboard APIs for VerityProperty Number Cards, Charts, and Alerts."""

from __future__ import annotations

import json

import frappe
from frappe import _
from frappe.utils import add_days, add_months, date_diff, flt, get_first_day, get_last_day, getdate, nowdate

from real_estate.permissions import get_allowed_companies_for_user
from real_estate.services.development import get_project_cost_summary
from real_estate.services.settings import get_company_settings, is_feature_enabled


def _parse_filters(filters) -> dict:
	if not filters:
		return {}
	if isinstance(filters, str):
		try:
			return json.loads(filters) or {}
		except Exception:
			return {}
	return dict(filters)


def _resolve_company_and_currency(company: str | None = None, filters=None) -> tuple[str | None, str | None]:
	parsed = _parse_filters(filters)
	if not company and parsed.get("company"):
		company = parsed.get("company")
	allowed = get_allowed_companies_for_user()
	if not company:
		company = frappe.defaults.get_user_default("Company")
	if not company:
		if allowed:
			company = allowed[0]
		else:
			company = frappe.db.get_single_value("Global Defaults", "default_company") or frappe.db.get_value(
				"Company", {}, "name"
			)
	if allowed and company and company not in allowed:
		frappe.throw(_("You do not have permission to view data for Company {0}.").format(company), frappe.PermissionError)
	currency = frappe.db.get_value("Company", company, "default_currency") if company else "USD"
	return company, currency


def _card_result(value: float | int, fieldtype: str = "Int", currency: str | None = None) -> dict:
	return {
		"value": value,
		"fieldtype": fieldtype,
		"currency": currency,
	}


@frappe.whitelist()
def get_total_properties(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency()
	cond = {"company": company} if company else {}
	return _card_result(frappe.db.count("Property", cond), "Int")


@frappe.whitelist()
def get_occupied_units(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency()
	cond = {"unit_status": "Occupied"}
	if company:
		cond["company"] = company
	return _card_result(frappe.db.count("Property Unit", cond), "Int")


@frappe.whitelist()
def get_vacant_units(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency()
	cond = {"unit_status": "Available", "available_for": ["in", ["Rent", "Both"]]}
	if company:
		cond["company"] = company
	return _card_result(frappe.db.count("Property Unit", cond), "Int")


@frappe.whitelist()
def get_occupancy_rate(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency()
	cond = {"unit_status": ["!=", "Inactive"], "available_for": ["in", ["Rent", "Both"]]}
	if company:
		cond["company"] = company
	total = frappe.db.count("Property Unit", cond)
	if not total:
		return _card_result(0.0, "Percent")
	occ = frappe.db.count("Property Unit", {**cond, "unit_status": "Occupied"})
	return _card_result(flt((occ / total) * 100.0, 1), "Percent")


@frappe.whitelist()
def get_rent_billed(filters=None) -> dict:
	company, currency = _resolve_company_and_currency()
	if not company or not is_feature_enabled("lease_management", company=company):
		return _card_result(0.0, "Currency", currency)
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(si.grand_total), 0) AS total
		FROM `tabSales Invoice` si
		INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
		WHERE si.company = %s AND si.currency = %s AND si.docstatus = 1
		""",
		(company, currency),
		as_dict=True,
	)
	return _card_result(flt(row[0].total if row else 0.0, 2), "Currency", currency)


@frappe.whitelist()
def get_rent_collected(filters=None) -> dict:
	company, currency = _resolve_company_and_currency()
	if not company or not is_feature_enabled("rental_collections", company=company):
		return _card_result(0.0, "Currency", currency)
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(GREATEST(0, si.grand_total - si.outstanding_amount)), 0) AS total
		FROM `tabSales Invoice` si
		INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
		WHERE si.company = %s AND si.currency = %s AND si.docstatus = 1
		""",
		(company, currency),
		as_dict=True,
	)
	return _card_result(flt(row[0].total if row else 0.0, 2), "Currency", currency)


@frappe.whitelist()
def get_outstanding_rent(filters=None) -> dict:
	company, currency = _resolve_company_and_currency()
	if not company or not is_feature_enabled("rental_collections", company=company):
		return _card_result(0.0, "Currency", currency)
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(si.outstanding_amount), 0) AS total
		FROM `tabSales Invoice` si
		INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
		WHERE si.company = %s AND si.currency = %s AND si.docstatus = 1 AND si.outstanding_amount > 0
		""",
		(company, currency),
		as_dict=True,
	)
	return _card_result(flt(row[0].total if row else 0.0, 2), "Currency", currency)


@frappe.whitelist()
def get_available_stands(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency()
	if not company or not (
		is_feature_enabled("property_sales", company=company) or is_feature_enabled("stand_sales", company=company)
	):
		return _card_result(0, "Int")
	return _card_result(
		frappe.db.count(
			"Property Unit",
			{"company": company, "unit_status": "Available", "available_for": ["in", ["Sale", "Both"]]},
		),
		"Int",
	)


@frappe.whitelist()
def get_outstanding_buyer_instalments(filters=None) -> dict:
	company, currency = _resolve_company_and_currency()
	if not company or not (
		is_feature_enabled("property_sales", company=company) or is_feature_enabled("stand_sales", company=company)
	):
		return _card_result(0.0, "Currency", currency)
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(psi.outstanding_amount), 0) AS total
		FROM `tabProperty Sale Instalment` psi
		INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
		WHERE psa.company = %s AND psa.selling_currency = %s AND psa.docstatus = 1 AND psi.outstanding_amount > 0
		""",
		(company, currency),
		as_dict=True,
	)
	return _card_result(flt(row[0].total if row else 0.0, 2), "Currency", currency)


@frappe.whitelist()
def get_unsettled_landlord_funds(filters=None) -> dict:
	company, currency = _resolve_company_and_currency()
	if not company or not is_feature_enabled("landlord_management", company=company):
		return _card_result(0.0, "Currency", currency)
	row = frappe.db.sql(
		"""
		SELECT COALESCE(SUM(GREATEST(0, amount_payable - amount_paid)), 0) AS total
		FROM `tabLandlord Settlement`
		WHERE company = %s AND currency = %s AND docstatus = 1
		  AND settlement_status IN ('Approved', 'Partially Settled')
		""",
		(company, currency),
		as_dict=True,
	)
	return _card_result(flt(row[0].total if row else 0.0, 2), "Currency", currency)


@frappe.whitelist()
def get_billing_vs_collections_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	today = getdate(nowdate())
	labels = []
	billed_vals = []
	collected_vals = []
	for offset in range(-5, 1):
		m_start = get_first_day(add_months(today, offset))
		m_end = get_last_day(m_start)
		labels.append(m_start.strftime("%b %Y"))
		row = frappe.db.sql(
			"""
			SELECT
				COALESCE(SUM(si.grand_total), 0) AS billed,
				COALESCE(SUM(GREATEST(0, si.grand_total - si.outstanding_amount)), 0) AS collected
			FROM `tabSales Invoice` si
			INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
			WHERE si.company = %s AND si.currency = %s AND si.docstatus = 1
			  AND si.posting_date BETWEEN %s AND %s
			""",
			(company, currency, m_start, m_end),
			as_dict=True,
		)[0]
		billed_vals.append(flt(row.billed, 2))
		collected_vals.append(flt(row.collected, 2))
	return {
		"labels": labels,
		"datasets": [
			{"name": _("Rent Billed ({0})").format(currency), "values": billed_vals},
			{"name": _("Rent Collected ({0})").format(currency), "values": collected_vals},
		],
	}


@frappe.whitelist()
def get_occupancy_chart(filters=None) -> dict:
	company, _currency = _resolve_company_and_currency(filters=filters)
	cond = {"company": company, "unit_status": ["!=", "Inactive"]} if company else {"unit_status": ["!=", "Inactive"]}
	rows = frappe.get_all(
		"Property Unit",
		filters=cond,
		fields=["unit_status", "count(name) as cnt"],
		group_by="unit_status",
	)
	if not rows:
		return {"labels": [_("No Units")], "datasets": [{"name": _("Units"), "values": [0]}]}
	return {
		"labels": [r.unit_status for r in rows],
		"datasets": [{"name": _("Units"), "values": [int(r.cnt) for r in rows]}],
	}


@frappe.whitelist()
def get_rental_income_trend_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	comp_settings = get_company_settings(company, required=False) if company else None
	inc_acc = comp_settings.rental_income_account if comp_settings else None
	today = getdate(nowdate())
	labels = []
	values = []
	for offset in range(-5, 1):
		m_start = get_first_day(add_months(today, offset))
		m_end = get_last_day(m_start)
		labels.append(m_start.strftime("%b %Y"))
		if inc_acc:
			row = frappe.db.sql(
				"""
				SELECT COALESCE(SUM(credit - debit), 0) AS net_inc
				FROM `tabGL Entry`
				WHERE company = %s AND account = %s AND is_cancelled = 0
				  AND posting_date BETWEEN %s AND %s
				""",
				(company, inc_acc, m_start, m_end),
				as_dict=True,
			)[0]
			values.append(flt(row.net_inc, 2))
		else:
			values.append(0.0)
	return {
		"labels": labels,
		"datasets": [{"name": _("Rental Income ({0})").format(currency), "values": values}],
	}


@frappe.whitelist()
def get_property_profitability_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	rows = frappe.db.sql(
		"""
		SELECT
			COALESCE(p.property_name, gle.property) AS label,
			SUM(CASE WHEN acc.root_type = 'Income' THEN (gle.credit - gle.debit) ELSE 0 END) AS income,
			SUM(CASE WHEN acc.root_type = 'Expense' THEN (gle.debit - gle.credit) ELSE 0 END) AS expense
		FROM `tabGL Entry` gle
		INNER JOIN `tabAccount` acc ON acc.name = gle.account
		LEFT JOIN `tabProperty` p ON p.name = gle.property
		WHERE gle.company = %s AND gle.is_cancelled = 0
		  AND gle.property IS NOT NULL AND gle.property != ''
		  AND acc.root_type IN ('Income', 'Expense')
		GROUP BY gle.property
		ORDER BY income DESC
		LIMIT 6
		""",
		(company,),
		as_dict=True,
	)
	if not rows:
		return {
			"labels": [_("No Posted Properties")],
			"datasets": [{"name": _("Income"), "values": [0]}, {"name": _("Expense"), "values": [0]}],
		}
	return {
		"labels": [r.label for r in rows],
		"datasets": [
			{"name": _("Income ({0})").format(currency), "values": [flt(r.income, 2) for r in rows]},
			{"name": _("Expense ({0})").format(currency), "values": [flt(r.expense, 2) for r in rows]},
		],
	}


@frappe.whitelist()
def get_operational_alerts(company: str | None = None) -> list[dict]:
	"""Return permission-aware operational alert counts and drill-down routes."""
	company, _currency = _resolve_company_and_currency(company)
	if not company:
		return []
	today = getdate(nowdate())
	horizon = add_days(today, 30)
	alerts = []

	if is_feature_enabled("rental_collections", company=company):
		overdue_rent = frappe.db.sql(
			"""
			SELECT COUNT(DISTINCT si.name)
			FROM `tabSales Invoice` si
			INNER JOIN `tabLease Billing Schedule` lbs ON lbs.sales_invoice = si.name
			WHERE si.company = %s AND si.docstatus = 1 AND si.outstanding_amount > 0 AND si.due_date < %s
			""",
			(company, today),
		)[0][0]
		alerts.append({
			"label": _("Overdue Rent Invoices"),
			"count": int(overdue_rent),
			"color": "red" if overdue_rent else "green",
			"route": "/app/query-report/Tenant Arrears Report",
		})

	if is_feature_enabled("lease_management", company=company):
		expiring = frappe.db.count(
			"Lease Agreement",
			{"company": company, "docstatus": 1, "lease_status": "Active", "lease_end_date": ["between", [today, horizon]]},
		)
		alerts.append({
			"label": _("Leases Expiring (30d)"),
			"count": int(expiring),
			"color": "orange" if expiring else "green",
			"route": "/app/query-report/Lease Expiry Report",
		})

	vacant = frappe.db.count(
		"Property Unit",
		{"company": company, "unit_status": "Available", "available_for": ["in", ["Rent", "Both"]]},
	)
	alerts.append({
		"label": _("Vacant Rental Units"),
		"count": int(vacant),
		"color": "blue" if vacant else "green",
		"route": "/app/property-unit?unit_status=Available",
	})

	if is_feature_enabled("property_sales", company=company) or is_feature_enabled("stand_sales", company=company):
		overdue_inst = frappe.db.sql(
			"""
			SELECT COUNT(psi.name)
			FROM `tabProperty Sale Instalment` psi
			INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
			WHERE psa.company = %s AND psa.docstatus = 1 AND psi.outstanding_amount > 0 AND psi.due_date < %s
			""",
			(company, today),
		)[0][0]
		alerts.append({
			"label": _("Overdue Buyer Instalments"),
			"count": int(overdue_inst),
			"color": "red" if overdue_inst else "green",
			"route": "/app/query-report/Instalment Due Report",
		})

	if is_feature_enabled("property_maintenance", company=company):
		open_maint = frappe.db.count(
			"Property Maintenance",
			{"company": company, "maintenance_status": ["in", ["Open", "Assigned", "In Progress", "Awaiting Parts"]]},
		)
		alerts.append({
			"label": _("Open Maintenance"),
			"count": int(open_maint),
			"color": "orange" if open_maint else "green",
			"route": "/app/property-maintenance",
		})

	if is_feature_enabled("landlord_management", company=company):
		pending_set = frappe.db.count(
			"Landlord Settlement",
			{"company": company, "docstatus": 1, "settlement_status": ["in", ["Approved", "Partially Settled"]]},
		)
		alerts.append({
			"label": _("Pending Landlord Settlements"),
			"count": int(pending_set),
			"color": "purple" if pending_set else "green",
			"route": "/app/landlord-settlement",
		})

	return alerts


@frappe.whitelist()
def get_rental_arrears_ageing_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	today = getdate(nowdate())
	buckets = {"Current": 0.0, "1-30 Days": 0.0, "31-60 Days": 0.0, "61-90 Days": 0.0, "90+ Days": 0.0}
	if company and is_feature_enabled("rental_collections", company=company):
		rows = frappe.db.sql(
			"""
			SELECT si.due_date, si.outstanding_amount
			FROM `tabSales Invoice` si
			INNER JOIN `tabCustomer` c ON c.name = si.customer AND c.is_tenant = 1
			WHERE si.company = %s AND si.currency = %s AND si.docstatus = 1 AND si.outstanding_amount > 0
			""",
			(company, currency),
			as_dict=True,
		)
		for r in rows:
			days = date_diff(today, getdate(r.due_date))
			amt = flt(r.outstanding_amount, 2)
			if days <= 0:
				buckets["Current"] += amt
			elif days <= 30:
				buckets["1-30 Days"] += amt
			elif days <= 60:
				buckets["31-60 Days"] += amt
			elif days <= 90:
				buckets["61-90 Days"] += amt
			else:
				buckets["90+ Days"] += amt
	return {
		"labels": list(buckets.keys()),
		"datasets": [{"name": _("Arrears ({0})").format(currency), "values": [flt(v, 2) for v in buckets.values()]}],
	}


@frappe.whitelist()
def get_property_sales_performance_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	if not company or not (
		is_feature_enabled("property_sales", company=company) or is_feature_enabled("stand_sales", company=company)
	):
		return {"labels": [_("Disabled / No Data")], "datasets": [{"name": _("Sales"), "values": [0]}]}
	rows = frappe.db.sql(
		"""
		SELECT
			p.property_name AS label,
			COALESCE(SUM(psa.agreed_selling_price - COALESCE(psa.discount_amount, 0)), 0) AS agreed,
			COALESCE(SUM(psa.total_amount_paid), 0) AS paid
		FROM `tabProperty Sale Agreement` psa
		LEFT JOIN `tabProperty` p ON p.name = psa.property
		WHERE psa.company = %s AND psa.selling_currency = %s AND psa.docstatus = 1
		GROUP BY psa.property
		ORDER BY agreed DESC
		LIMIT 6
		""",
		(company, currency),
		as_dict=True,
	)
	if not rows:
		return {"labels": [_("No Sales")], "datasets": [{"name": _("Agreed ({0})").format(currency), "values": [0]}, {"name": _("Paid ({0})").format(currency), "values": [0]}]}
	return {
		"labels": [r.label or _("Property") for r in rows],
		"datasets": [
			{"name": _("Agreed ({0})").format(currency), "values": [flt(r.agreed, 2) for r in rows]},
			{"name": _("Paid ({0})").format(currency), "values": [flt(r.paid, 2) for r in rows]},
		],
	}


@frappe.whitelist()
def get_buyer_instalment_performance_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	if not company or not (
		is_feature_enabled("property_sales", company=company) or is_feature_enabled("stand_sales", company=company)
	):
		return {"labels": [_("Paid"), _("Pending"), _("Overdue")], "datasets": [{"name": _("Instalments"), "values": [0, 0, 0]}]}
	today = getdate(nowdate())
	row = frappe.db.sql(
		"""
		SELECT
			COALESCE(SUM(psi.amount_paid), 0) AS paid,
			COALESCE(SUM(CASE WHEN psi.outstanding_amount > 0 AND psi.due_date >= %s THEN psi.outstanding_amount ELSE 0 END), 0) AS pending,
			COALESCE(SUM(CASE WHEN psi.outstanding_amount > 0 AND psi.due_date < %s THEN psi.outstanding_amount ELSE 0 END), 0) AS overdue
		FROM `tabProperty Sale Instalment` psi
		INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
		WHERE psa.company = %s AND psa.selling_currency = %s AND psa.docstatus = 1
		""",
		(today, today, company, currency),
		as_dict=True,
	)[0]
	return {
		"labels": [_("Paid"), _("Pending"), _("Overdue")],
		"datasets": [{"name": _("Instalments ({0})").format(currency), "values": [flt(row.paid, 2), flt(row.pending, 2), flt(row.overdue, 2)]}],
	}


@frappe.whitelist()
def get_development_budget_vs_actual_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	if not company or not is_feature_enabled("property_development", company=company):
		return {"labels": [_("No Projects")], "datasets": [{"name": _("Budget"), "values": [0]}, {"name": _("WIP"), "values": [0]}]}
	projects = frappe.get_all(
		"Project",
		filters={"company": company, "is_real_estate_project": 1},
		fields=["name", "project_name"],
		limit=6,
	)
	if not projects:
		return {"labels": [_("No Projects")], "datasets": [{"name": _("Budget ({0})").format(currency), "values": [0]}, {"name": _("WIP ({0})").format(currency), "values": [0]}]}
	labels, budgets, wips = [], [], []
	for p in projects:
		s = get_project_cost_summary(p.name, company)
		labels.append(p.project_name or p.name)
		budgets.append(s["budgeted_cost"])
		wips.append(s["total_wip_debits"])
	return {
		"labels": labels,
		"datasets": [
			{"name": _("Budget ({0})").format(currency), "values": budgets},
			{"name": _("Actual WIP ({0})").format(currency), "values": wips},
		],
	}


@frappe.whitelist()
def get_landlord_settlement_analysis_chart(filters=None) -> dict:
	company, currency = _resolve_company_and_currency(filters=filters)
	if not company or not is_feature_enabled("landlord_management", company=company):
		return {"labels": [_("No Settlements")], "datasets": [{"name": _("Collections"), "values": [0]}, {"name": _("Paid"), "values": [0]}]}
	rows = frappe.db.sql(
		"""
		SELECT
			landlord AS label,
			COALESCE(SUM(rental_collections), 0) AS collections,
			COALESCE(SUM(management_fees), 0) AS fees,
			COALESCE(SUM(amount_paid), 0) AS paid
		FROM `tabLandlord Settlement`
		WHERE company = %s AND currency = %s AND docstatus = 1
		GROUP BY landlord
		ORDER BY collections DESC
		LIMIT 6
		""",
		(company, currency),
		as_dict=True,
	)
	if not rows:
		return {"labels": [_("No Settlements")], "datasets": [{"name": _("Collections ({0})").format(currency), "values": [0]}, {"name": _("Paid ({0})").format(currency), "values": [0]}]}
	return {
		"labels": [r.label for r in rows],
		"datasets": [
			{"name": _("Collections ({0})").format(currency), "values": [flt(r.collections, 2) for r in rows]},
			{"name": _("Fees ({0})").format(currency), "values": [flt(r.fees, 2) for r in rows]},
			{"name": _("Paid ({0})").format(currency), "values": [flt(r.paid, 2) for r in rows]},
		],
	}
