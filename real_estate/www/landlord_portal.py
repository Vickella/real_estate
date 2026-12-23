from __future__ import annotations

import frappe

from real_estate.services.settings import is_feature_enabled


def get_context(context):
	context.no_cache = 1
	if frappe.session.user == "Guest":
		frappe.local.flags.redirect_location = "/login?redirect-to=/landlord_portal"
		raise frappe.Redirect
	context.portal_enabled = is_feature_enabled("landlord_portal")
