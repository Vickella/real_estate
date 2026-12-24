// Copyright (c) 2026, VerityCore Consultancy (Private) Limited
// Dynamically hide disabled feature cards/charts/shortcuts and render
// actionable operational alerts on the VerityProperty workspace.

(function () {
	const CARD_FEATURE_MAP = {
		"Rentals & Leasing": "lease_management",
		"Collections": "rental_collections",
		"Property Sales": "property_sales",
		"Property Development": "property_development",
		"Landlord Management": "landlord_management",
	};

	const SHORTCUT_FEATURE_MAP = {
		"Lease Agreements": "lease_management",
		"Receive Rent": "rental_collections",
		"Property Sales": "property_sales",
	};

	const NUMBER_CARD_FEATURE_MAP = {
		"Rent Billed": "lease_management",
		"Rent Collected": "rental_collections",
		"Outstanding Rent": "rental_collections",
		"Available Stands": "property_sales",
		"Outstanding Buyer Instalments": "property_sales",
		"Unsettled Landlord Funds": "landlord_management",
	};

	const CHART_FEATURE_MAP = {
		"Rental Billing vs Collections": "rental_collections",
		"Rental Income Trend": "lease_management",
	};

	function toggle_blocks(container, selector, map, flags) {
		Object.entries(map).forEach(([title, featureKey]) => {
			const enabled = featureKey === "property_sales"
				? flags.property_sales || flags.stand_sales
				: flags[featureKey];
			const el = container
				.find(selector)
				.filter((_, node) => $(node).find(".widget-title").text().trim() === title);
			if (!enabled) {
				el.closest(".ce-block").hide();
			} else {
				el.closest(".ce-block").show();
			}
		});
	}

	function render_operational_alerts(container, company) {
		frappe.call({
			method: "real_estate.api.dashboard.get_operational_alerts",
			args: { company: company || null },
			callback(r) {
				container.find("#re-operational-alerts").remove();
				const alerts = (r.message || []).filter((a) => a.count > 0);
				if (!alerts.length) return;
				const html = `
					<div id="re-operational-alerts" class="mb-3 d-flex flex-wrap" style="gap: 8px;">
						${alerts
							.map(
								(a) => `
							<a href="${a.route}" class="indicator-pill ${a.color}" style="text-decoration:none; padding: 6px 10px;">
								<strong>${a.count}</strong>&nbsp;${frappe.utils.escape_html(a.label)}
							</a>`
							)
							.join("")}
					</div>`;
				container.prepend(html);
			},
		});
	}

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

				toggle_blocks(container, ".widget.links-widget-box", CARD_FEATURE_MAP, flags);
				toggle_blocks(container, ".widget.shortcut-widget-box", SHORTCUT_FEATURE_MAP, flags);
				toggle_blocks(container, ".widget.number-widget-box", NUMBER_CARD_FEATURE_MAP, flags);
				toggle_blocks(container, ".widget.dashboard-widget-box", CHART_FEATURE_MAP, flags);
				render_operational_alerts(container, default_company);
			},
		});
	}

	$(document).on("page-change", () => {
		setTimeout(apply_dynamic_workspace_visibility, 350);
	});
})();
