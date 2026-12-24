frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Rental Arrears Ageing"] = {
	method: "real_estate.real_estate.dashboard_chart_source.rental_arrears_ageing.rental_arrears_ageing.get",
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
