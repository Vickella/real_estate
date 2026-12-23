// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
// Dynamically hide disabled feature cards/shortcuts on VerityProperty workspace
// for the user's active default company without mutating global DB workspace state.

(function () {
	const CARD_FEATURE_MAP = {
		"Rentals and Leasing": "lease_management",
		"Collections": "rental_collections",
		"Property Sales": "property_sales",
		"Property Development": "property_development",
		"Landlord Management": "landlord_management",
	};

	const SHORTCUT_FEATURE_MAP = {
		"Lease Agreements": "lease_management",
		"Rental Collections": "rental_collections",
		"Property Sales": "property_sales",
	};

	function apply_dynamic_workspace_visibility() {
		const route = frappe.get_route();
		if (!route || route[0] !== "Workspaces" || route[1] !== "VerityProperty") return;

		const default_company = frappe.defaults.get_user_default("Company");
		frappe.call({
			method: "real_estate.services.settings.get_enabled_features",
			args: { company: default_company || null },
			callback(r) {
				if (!r.message) return;
				const flags = r.message;
				const container = $(".layout-main-section");
				if (!container.length) return;

				// Hide disabled cards
				Object.entries(CARD_FEATURE_MAP).forEach(([cardTitle, featureKey]) => {
					const enabled = featureKey === "property_sales"
						? flags.property_sales || flags.stand_sales
						: flags[featureKey];
					const cardEl = container
						.find(".widget.links-widget-box")
						.filter((_, el) => $(el).find(".widget-title").text().trim() === cardTitle);
					if (!enabled) {
						cardEl.closest(".ce-block").hide();
					} else {
						cardEl.closest(".ce-block").show();
					}
				});

				// Hide disabled shortcuts
				Object.entries(SHORTCUT_FEATURE_MAP).forEach(([label, featureKey]) => {
					const enabled = featureKey === "property_sales"
						? flags.property_sales || flags.stand_sales
						: flags[featureKey];
					const scEl = container
						.find(".widget.shortcut-widget-box")
						.filter((_, el) => $(el).find(".widget-title").text().trim() === label);
					if (!enabled) {
						scEl.closest(".ce-block").hide();
					} else {
						scEl.closest(".ce-block").show();
					}
				});
			},
		});
	}

	$(document).on("page-change", () => {
		setTimeout(apply_dynamic_workspace_visibility, 300);
	});
})();
