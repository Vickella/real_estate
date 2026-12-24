frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Property Sales Performance"] = {
	method: "real_estate.real_estate.dashboard_chart_source.property_sales_performance.property_sales_performance.get",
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
