frappe.provide("frappe.dashboards.chart_sources");

frappe.dashboards.chart_sources["Rental Billing vs Collections"] = {
	method: "real_estate.real_estate.dashboard_chart_source.rental_billing_vs_collections.rental_billing_vs_collections.get",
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
