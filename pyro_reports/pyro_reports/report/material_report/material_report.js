// // Copyright (c) 2026, Krish and contributors
// // For license information, please see license.txt


// frappe.query_reports["Material Report"] = {
// 	filters: [
// 		{
// 			fieldname: "company",
// 			label: __("Company"),
// 			fieldtype: "Link",
// 			options: "Company",
// 			default: frappe.defaults.get_user_default("Company"),
// 		},
// 		{
// 			fieldname: "sales_order",
// 			label: __("Sales Order"),
// 			fieldtype: "Link",
// 			options: "Sales Order",
// 			get_query: () => ({ filters: { docstatus: 1 } }),
// 		},
// 		{
// 			fieldname: "customer",
// 			label: __("Customer"),
// 			fieldtype: "Link",
// 			options: "Customer",
// 		},
// 		{
// 			fieldname: "bom",
// 			label: __("BOM"),
// 			fieldtype: "Link",
// 			options: "BOM",
// 			get_query: () => ({ filters: { docstatus: 1 } }),
// 		},
// 		{
// 			fieldname: "item_code",
// 			label: __("Raw Material"),
// 			fieldtype: "Link",
// 			options: "Item",
// 		},
// 		{
// 			fieldname: "warehouse",
// 			label: __("Stock Warehouse"),
// 			fieldtype: "Link",
// 			options: "Warehouse",
// 			get_query: () => ({
// 				filters: { company: frappe.query_report.get_filter_value("company") },
// 			}),
// 		},
// 		{
// 			fieldname: "from_date",
// 			label: __("WO From Date"),
// 			fieldtype: "Date",
// 		},
// 		{
// 			fieldname: "to_date",
// 			label: __("WO To Date"),
// 			fieldtype: "Date",
// 		},
// 		{
// 			fieldname: "show_pending_only",
// 			label: __("Show Pending Only"),
// 			fieldtype: "Check",
// 		},
// 		{
// 			fieldname: "include_inactive",
// 			label: __("Include Inactive BOMs"),
// 			fieldtype: "Check",
// 		},
// 	],

// 	formatter(value, row, column, data, default_formatter) {
// 		value = default_formatter(value, row, column, data);
// 		if (!data) return value;

// 		if (column.fieldname === "balance_qty") {
// 			if (data.balance_qty < 0) return `<span style="color:#e03636;font-weight:600">${value}</span>`;
// 			if (data.balance_qty > 0) return `<span style="color:#d97706;font-weight:600">${value}</span>`;
// 		}
// 		if (column.fieldname === "per_issued") {
// 			const p = flt(data.per_issued, 2);
// 			const color = p > 100 ? "#e03636" : p === 100 ? "#16a34a" : "#d97706";
// 			return `<span style="color:${color};font-weight:600">${value}</span>`;
// 		}
// 		return value;
// 	},
// };



frappe.query_reports["Material Report"] = {
	filters: [
		{
			fieldname: "company",
			label: __("Company"),
			fieldtype: "Link",
			options: "Company",
			default: frappe.defaults.get_user_default("Company"),
			reqd: 1,
		},
		{
			fieldname: "from_date",
			label: __("From Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_start(),
			reqd: 1,
		},
		{
			fieldname: "to_date",
			label: __("To Date"),
			fieldtype: "Date",
			default: frappe.datetime.month_end(),
			reqd: 1,
		},
		{
			fieldname: "sales_order",
			label: __("Sales Order"),
			fieldtype: "Link",
			options: "Sales Order",
			get_query: () => ({
				filters: {
					docstatus: 1,
					company: frappe.query_report.get_filter_value("company"),
				},
			}),
		},
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
		{
			fieldname: "show_pending_only",
			label: __("Show Pending Only"),
			fieldtype: "Check",
		},
		{
			fieldname: "include_inactive",
			label: __("Include Inactive BOMs"),
			fieldtype: "Check",
		},
	],

	formatter(value, row, column, data, default_formatter) {
		value = default_formatter(value, row, column, data);
		if (!data) return value;

		if (column.fieldname === "balance_qty") {
			if (data.balance_qty < 0) return `<span style="color:#e03636;font-weight:600">${value}</span>`;
			if (data.balance_qty > 0) return `<span style="color:#d97706;font-weight:600">${value}</span>`;
		}
		if (column.fieldname === "per_issued") {
			const p = flt(data.per_issued, 2);
			const color = p > 100 ? "#e03636" : p === 100 ? "#16a34a" : "#d97706";
			return `<span style="color:${color};font-weight:600">${value}</span>`;
		}
		return value;
	},
};