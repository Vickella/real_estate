app_name = "real_estate"
app_title = "VerityProperty"
app_publisher = "VerityCore Consultancy (Private) Limited"
app_description = "VerityProperty: Enterprise Real Estate Management System for Frappe & ERPNext v15"
app_email = "devs@veritycore.co.zw"
app_license = "MIT"
app_version = "0.1.0"

required_apps = ["erpnext"]

after_install = "real_estate.install.after_install"
after_migrate = "real_estate.install.after_migrate"

app_include_css = "/assets/real_estate/css/real_estate.css"

doctype_js = {
	"Customer": "public/js/customer.js",
	"Project": "public/js/project.js",
}

permission_query_conditions = {
	"Property": "real_estate.permissions.property_permission_query",
	"Lease Agreement": "real_estate.permissions.lease_permission_query",
}

scheduler_events = {
	"daily": [
		"real_estate.services.billing.run_automated_lease_billing",
		"real_estate.services.property_sales.release_expired_reservations",
		"real_estate.services.notifications.run_daily_reminders",
	],
}
