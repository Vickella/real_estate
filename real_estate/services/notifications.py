"""Automated reminders and optional VerityAI WhatsApp notification dispatch."""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import add_days, getdate, nowdate

from real_estate.services.settings import get_real_estate_settings, is_feature_enabled


def _can_send_notifications() -> bool:
	if not is_feature_enabled("automated_reminders"):
		return False
	settings = get_real_estate_settings()
	is_dev = bool(frappe.conf.get("developer_mode")) or frappe.local.site.endswith(".local") or frappe.local.site.endswith(".test")
	if is_dev and not settings.enable_staging_notifications:
		return False
	return True


def _already_notified(ref_doctype: str, ref_name: str, subject: str) -> bool:
	return bool(
		frappe.db.exists(
			"Notification Log",
			{"document_type": ref_doctype, "document_name": ref_name, "subject": subject},
		)
	)


def _dispatch_notification(recipients: list[str], subject: str, message: str, ref_doctype: str, ref_name: str) -> None:
	if not recipients or _already_notified(ref_doctype, ref_name, subject):
		return

	settings = get_real_estate_settings()
	channels = settings.notification_channels or "Email and System Notification"

	for user in recipients:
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

	if "Email" in channels:
		email_list = [r for r in recipients if "@" in r]
		if email_list:
			frappe.sendmail(
				recipients=email_list,
				subject=subject,
				message=message,
				reference_doctype=ref_doctype,
				reference_name=ref_name,
				now=False,
			)

	if "WhatsApp" in channels and "verity_ai" in frappe.get_installed_apps():
		try:
			verity_notify = frappe.get_attr("verity_ai.api.messaging.send_notification")
			verity_notify(recipients=recipients, message=f"{subject}\n{message}")
		except Exception:
			frappe.log_error(frappe.get_traceback(), "VerityAI WhatsApp Notification Error")


def run_daily_reminders() -> dict[str, int]:
	"""Scheduled daily job for lease expiry, upcoming rent, and overdue rent reminders."""
	if not _can_send_notifications():
		return {"sent": 0}

	settings = get_real_estate_settings()
	today = getdate(nowdate())
	expiry_horizon = add_days(today, int(settings.default_lease_expiry_reminder_days or 30))
	sent = 0

	expiring_leases = frappe.get_all(
		"Lease Agreement",
		filters={
			"docstatus": 1,
			"lease_status": "Active",
			"lease_end_date": ["between", [today, expiry_horizon]],
		},
		fields=["name", "tenant_name", "property", "lease_end_date", "property_manager"],
	)
	for lease in expiring_leases:
		recipients = [lease.property_manager] if lease.property_manager else []
		if settings.default_notification_recipients:
			recipients.extend([e.strip() for e in settings.default_notification_recipients.split(",") if e.strip()])
		subject = f"Lease Expiry Reminder: {lease.name} ({lease.tenant_name})"
		msg = f"Lease {lease.name} for {lease.tenant_name} at {lease.property} expires on {lease.lease_end_date}."
		_dispatch_notification(list(set(recipients)), subject, msg, "Lease Agreement", lease.name)
		sent += 1

	return {"sent": sent}
