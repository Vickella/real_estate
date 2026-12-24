frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Buyer Instalment Performance"] = {
	method: "real_estate.real_estate.dashboard_chart_source.buyer_instalment_performance.buyer_instalment_performance.get",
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
