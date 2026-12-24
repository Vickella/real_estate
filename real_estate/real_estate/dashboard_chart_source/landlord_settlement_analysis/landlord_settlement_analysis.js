frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Landlord Settlement Analysis"] = {
	method: "real_estate.real_estate.dashboard_chart_source.landlord_settlement_analysis.landlord_settlement_analysis.get",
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
