from __future__ import annotations

import frappe
from frappe.utils.dashboard import cache_source

from real_estate.api.dashboard import get_buyer_instalment_performance_chart


@frappe.whitelist()
@cache_source
def get(chart_name=None, chart=None, no_cache=None, filters=None, from_date=None, to_date=None, timespan=None, time_interval=None, heatmap_year=None):
	return get_buyer_instalment_performance_chart(filters)
