frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Property Profitability"] = {
	method: "real_estate.real_estate.dashboard_chart_source.property_profitability.property_profitability.get",
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
		},
	],
};
