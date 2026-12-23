"""Automated reminders and optional VerityAI WhatsApp notification dispatch."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from real_estate.services.settings import get_real_estate_settings, is_feature_enabled


def _can_send_notifications(company: str | None = None) -> bool:
	if not is_feature_enabled("automated_reminders", company=company):
		return False
	settings = get_real_estate_settings()
	is_non_prod = (
		bool(frappe.conf.get("developer_mode"))
		or bool(frappe.conf.get("real_estate_staging"))
		or frappe.local.site.endswith(".local")
		or frappe.local.site.endswith(".test")
	)
	if is_non_prod and not settings.enable_staging_notifications:
		return False
	return True


def _already_notified(ref_doctype: str, ref_name: str, subject: str, user: str) -> bool:
	return bool(
		frappe.db.exists(
			"Notification Log",
			{"document_type": ref_doctype, "document_name": ref_name, "subject": subject, "for_user": user},
		)
	)


def _dispatch_notification(recipients: list[str], subject: str, message: str, ref_doctype: str, ref_name: str) -> int:
	if not recipients:
		return 0
	settings = get_real_estate_settings()
	channels = settings.notification_channels or "Email and System Notification"
	dispatched = 0

	for user in set(recipients):
		if _already_notified(ref_doctype, ref_name, subject, user):
			continue
		if "System" in channels and frappe.db.exists("User", user):
			frappe.get_doc(
				{
					"doctype": "Notification Log",
					"for_user": user,
					"type": "Alert",
					"document_type": ref_doctype,
					"document_name": ref_name,
					"subject": subject,
					"email_content": message,
				}
			).insert(ignore_permissions=True)
			dispatched += 1

		if "Email" in channels and "@" in user:
			frappe.sendmail(
				recipients=[user],
				subject=subject,
				message=message,
				reference_doctype=ref_doctype,
				reference_name=ref_name,
				now=False,
			)
			dispatched += 1

	if "WhatsApp" in channels and "verity_ai" in frappe.get_installed_apps():
		try:
			verity_notify = frappe.get_attr("verity_ai.api.messaging.send_notification")
			verity_notify(recipients=list(set(recipients)), message=f"{subject}\n{message}")
		except Exception:
			frappe.log_error(frappe.get_traceback(), "VerityAI WhatsApp Notification Error")

	return dispatched


def run_daily_reminders() -> dict[str, int]:
	"""Scheduled daily job for lease expiry, overdue rent, reservation expiry, and instalment due reminders."""
	if not _can_send_notifications():
		return {"sent": 0}

	settings = get_real_estate_settings()
	today = getdate(nowdate())
	default_recips = [
		e.strip() for e in (settings.default_notification_recipients or "").split(",") if e.strip()
	]
	sent = 0

	# 1. Lease Expiry Reminders
	expiry_horizon = add_days(today, int(settings.default_lease_expiry_reminder_days or 30))
	expiring_leases = frappe.get_all(
		"Lease Agreement",
		filters={"docstatus": 1, "lease_status": "Active", "lease_end_date": ["between", [today, expiry_horizon]]},
		fields=["name", "company", "tenant_name", "property", "lease_end_date", "property_manager"],
	)
	for lease in expiring_leases:
		if not _can_send_notifications(lease.company):
			continue
		recips = ([lease.property_manager] if lease.property_manager else []) + default_recips
		subject = f"Lease Expiry Reminder: {lease.name} ({lease.tenant_name})"
		msg = f"Lease {lease.name} for {lease.tenant_name} at {lease.property} expires on {lease.lease_end_date}."
		sent += _dispatch_notification(recips, subject, msg, "Lease Agreement", lease.name)

	# 2. Overdue Rent Reminders
	overdue_invs = frappe.db.sql(
		"""
		SELECT si.name, si.company, si.customer_name, si.due_date, si.outstanding_amount, si.currency
		FROM `tabSales Invoice` si
		INNER JOIN `tabCustomer` c ON c.name = si.customer AND c.is_tenant = 1
		WHERE si.docstatus = 1 AND si.outstanding_amount > 0 AND si.due_date < %s
		LIMIT 200
		""",
		(today,),
		as_dict=True,
	)
	for inv in overdue_invs:
		if not _can_send_notifications(inv.company):
			continue
		subject = f"Overdue Rent Reminder: {inv.name} ({inv.customer_name})"
		msg = f"Invoice {inv.name} for {inv.customer_name} (Due {inv.due_date}) has {inv.currency} {inv.outstanding_amount} overdue."
		sent += _dispatch_notification(default_recips, subject, msg, "Sales Invoice", inv.name)

	# 3. Upcoming Instalment Due Reminders (next 7 days)
	inst_horizon = add_days(today, 7)
	due_insts = frappe.db.sql(
		"""
		SELECT psa.name, psa.company, psa.buyer_name, psi.due_date, psi.outstanding_amount, psa.selling_currency
		FROM `tabProperty Sale Instalment` psi
		INNER JOIN `tabProperty Sale Agreement` psa ON psa.name = psi.parent
		WHERE psa.docstatus = 1 AND psi.outstanding_amount > 0 AND psi.due_date BETWEEN %s AND %s
		LIMIT 200
		""",
		(today, inst_horizon),
		as_dict=True,
	)
	for ins in due_insts:
		if not _can_send_notifications(ins.company):
			continue
		subject = f"Instalment Due Reminder: {ins.name} ({ins.buyer_name})"
		msg = f"Instalment on {ins.name} for {ins.buyer_name} is due on {ins.due_date} ({ins.selling_currency} {ins.outstanding_amount})."
		sent += _dispatch_notification(default_recips, subject, msg, "Property Sale Agreement", ins.name)

	return {"sent": sent}
