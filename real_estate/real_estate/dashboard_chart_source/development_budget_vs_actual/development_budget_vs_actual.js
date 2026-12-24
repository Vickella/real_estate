frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Development Budget vs Actual"] = {
	method: "real_estate.real_estate.dashboard_chart_source.development_budget_vs_actual.development_budget_vs_actual.get",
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
