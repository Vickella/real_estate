frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Rental Income Trend"] = {
	method: "real_estate.real_estate.dashboard_chart_source.rental_income_trend.rental_income_trend.get",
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
