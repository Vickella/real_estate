app_name = "real_estate"
app_title = "VerityProperty"
app_publisher = "VerityCore Consultancy (Private) Limited"
app_description = "VerityProperty: Enterprise Real Estate Management System for Frappe & ERPNext v15"
app_email = "devs@veritycore.co.zw"
app_license = "MIT"
app_version = "0.2.0"

required_apps = ["erpnext"]

after_install = "real_estate.install.after_install"
after_migrate = "real_estate.install.after_migrate"

app_include_css = "/assets/real_estate/css/real_estate.css"
app_include_js = "/assets/real_estate/js/workspace_visibility.js"

doctype_js = {
	"Customer": "public/js/customer.js",
	"Project": "public/js/project.js",
}

permission_query_conditions = {
	"Property": "real_estate.permissions.property_permission_query",
	"Property Unit": "real_estate.permissions.property_unit_permission_query",
	"Lease Agreement": "real_estate.permissions.lease_permission_query",
	"Security Deposit": "real_estate.permissions.security_deposit_permission_query",
	"Property Sale Agreement": "real_estate.permissions.property_sale_permission_query",
	"Property Management Agreement": "real_estate.permissions.pma_permission_query",
	"Landlord Settlement": "real_estate.permissions.landlord_settlement_permission_query",
	"Property Inspection": "real_estate.permissions.inspection_permission_query",
	"Property Maintenance": "real_estate.permissions.maintenance_permission_query",
	"Utility Meter": "real_estate.permissions.utility_meter_permission_query",
	"Meter Reading": "real_estate.permissions.meter_reading_permission_query",
	"Property Valuation": "real_estate.permissions.valuation_permission_query",
	"Development Cost Allocation": "real_estate.permissions.dev_alloc_permission_query",
	"Real Estate Company Settings": "real_estate.permissions.company_settings_permission_query",
}

doc_events = {
	"Journal Entry": {
		"on_cancel": "real_estate.services.deposits.on_journal_entry_cancel",
	},
}

scheduler_events = {
	"daily": [
		"real_estate.services.billing.run_daily_lease_lifecycle",
		"real_estate.services.billing.run_automated_lease_billing",
		"real_estate.services.property_sales.release_expired_reservations",
		"real_estate.services.notifications.run_daily_reminders",
	],
}
