# # Copyright (c) 2026, Krish and contributors
# # For license information, please see license.txt

# # import frappe

# # Material Report (Script Report, Ref DocType: BOM, Module: pyro_reports)
# # Qty            -> BOM Item stock_qty (submitted BOMs, grouped by Sales Order + Item)
# # Issued Qty     -> Work Order Item consumed_qty (used qty)
# # Issued Date    -> latest Work Order posting date for that Sales Order / BOM
# # Transferred    -> Work Order Item transferred_qty
# # Current Stock  -> Bin actual_qty

# import frappe
# from frappe import _
# from frappe.utils import flt, getdate


# def execute(filters=None):
# 	filters = frappe._dict(filters or {})
# 	return get_columns(), get_data(filters)


# # ------------------------------------------------------------------ helpers
# def find_link_fields(doctype, target, preferred=()):
# 	"""Link fieldnames on `doctype` that point to `target` (preferred names first)."""
# 	meta = frappe.get_meta(doctype)
# 	found = [f for f in preferred if meta.has_field(f)]
# 	for df in meta.fields:
# 		if df.fieldtype == "Link" and df.options == target and df.fieldname not in found:
# 			found.append(df.fieldname)
# 	return found


# def get_wo_date_field():
# 	"""Work Order has no standard posting_date, so use the custom one if it exists."""
# 	meta = frappe.get_meta("Work Order")
# 	for f in ("posting_date", "custom_posting_date", "transaction_date", "custom_transaction_date"):
# 		if meta.has_field(f):
# 			return f
# 	return "planned_start_date"


# # ------------------------------------------------------------------ data
# def get_data(filters):
# 	so_fields = find_link_fields("BOM", "Sales Order", ("sales_order", "custom_sales_order"))
# 	so_field = so_fields[0] if so_fields else None

# 	boms = get_boms(filters, so_field)
# 	if not boms:
# 		return []

# 	bom_map = {b.name: b for b in boms}
# 	so_list = sorted({b.sales_order for b in boms if b.sales_order})
# 	customers = get_customers(so_list)

# 	rows = get_required_items(bom_map, filters)
# 	if not rows:
# 		return []

# 	used = get_consumed(bom_map, so_list, filters)
# 	stock = get_stock({r.item_code for r in rows.values()}, filters)

# 	data = []
# 	for key, r in rows.items():
# 		u = used.get(key) or frappe._dict(consumed=0, transferred=0, amount=0, last_date=None)
# 		balance = flt(r.qty) - flt(u.consumed)
# 		if filters.show_pending_only and balance <= 0:
# 			continue

# 		cust = customers.get(r.sales_order) or frappe._dict()
# 		data.append(
# 			{
# 				"sales_order": r.sales_order,
# 				"bom": ", ".join(sorted(r.boms)),
# 				"customer_name": cust.get("customer_name") or cust.get("customer"),
# 				"item_code": r.item_code,
# 				"description": r.description,
# 				"qty": r.qty,
# 				"uom": r.uom,
# 				"issued_qty": u.consumed,
# 				"issued_date": u.last_date,
# 				"transferred_qty": u.transferred,
# 				"total_issued": u.consumed,
# 				"current_stock": flt(stock.get(r.item_code)),
# 				"balance_qty": balance,
# 				"per_issued": (flt(u.consumed) / r.qty * 100) if r.qty else 0,
# 				"issue_amount": u.amount,
# 			}
# 		)

# 	data.sort(key=lambda d: (d["sales_order"] or "", (d["description"] or "").lower()))
# 	return data


# def get_boms(filters, so_field):
# 	conds = {"docstatus": 1}
# 	if not filters.include_inactive:
# 		conds["is_active"] = 1
# 	if filters.company:
# 		conds["company"] = filters.company
# 	if filters.bom:
# 		conds["name"] = filters.bom

# 	if so_field:
# 		if filters.sales_order:
# 			conds[so_field] = filters.sales_order
# 		elif filters.customer:
# 			sos = frappe.get_all(
# 				"Sales Order", {"customer": filters.customer, "docstatus": 1}, pluck="name"
# 			)
# 			conds[so_field] = ("in", sos or [""])
# 		elif not filters.bom:
# 			conds[so_field] = ("is", "set")
# 	elif filters.sales_order or filters.customer:
# 		frappe.throw(_("BOM has no Link field to Sales Order."))

# 	fields = ["name", "item", "quantity", "company"]
# 	if so_field:
# 		fields.append(f"`{so_field}` as sales_order")

# 	boms = frappe.get_all("BOM", filters=conds, fields=fields)
# 	for b in boms:
# 		b.sales_order = b.get("sales_order") or ""
# 	return boms


# def get_customers(so_list):
# 	if not so_list:
# 		return {}
# 	return {
# 		d.name: d
# 		for d in frappe.get_all(
# 			"Sales Order",
# 			filters={"name": ("in", so_list)},
# 			fields=["name", "customer", "customer_name"],
# 		)
# 	}


# def get_required_items(bom_map, filters):
# 	cond = " and bi.item_code = %(item_code)s" if filters.item_code else ""
# 	items = frappe.db.sql(
# 		f"""
# 		select bi.parent, bi.item_code, bi.item_name, bi.description,
# 			bi.stock_qty, bi.stock_uom
# 		from `tabBOM Item` bi
# 		where bi.parenttype = 'BOM' and bi.parent in %(boms)s {cond}
# 		order by bi.parent, bi.idx
# 		""",
# 		{"boms": tuple(bom_map), "item_code": filters.item_code},
# 		as_dict=1,
# 	)

# 	rows = {}
# 	for it in items:
# 		bom = bom_map[it.parent]
# 		group = bom.sales_order or it.parent  # group by Sales Order, else by BOM
# 		r = rows.setdefault(
# 			(group, it.item_code),
# 			frappe._dict(
# 				sales_order=bom.sales_order,
# 				boms=set(),
# 				item_code=it.item_code,
# 				description=it.item_name or it.description,
# 				uom=it.stock_uom,
# 				qty=0.0,
# 			),
# 		)
# 		r.qty += flt(it.stock_qty)
# 		r.boms.add(it.parent)
# 	return rows


# def get_work_orders(bom_map, so_list, filters):
# 	"""Work Orders made from these BOMs (bom_no or any custom BOM link) or these Sales Orders."""
# 	bom_fields = find_link_fields("Work Order", "BOM", ("bom_no",))
# 	date_field = get_wo_date_field()

# 	conditions = [f"`{f}` in %(boms)s" for f in bom_fields]
# 	if so_list and not filters.bom:
# 		conditions.append("sales_order in %(sos)s")

# 	date_cond = ""
# 	if filters.from_date:
# 		date_cond += f" and date(`{date_field}`) >= %(from_date)s"
# 	if filters.to_date:
# 		date_cond += f" and date(`{date_field}`) <= %(to_date)s"

# 	wos = frappe.db.sql(
# 		f"""
# 		select name, sales_order, `{date_field}` as wo_date,
# 			{", ".join(f"`{f}`" for f in bom_fields)}
# 		from `tabWork Order`
# 		where docstatus = 1 and ({" or ".join(conditions)}) {date_cond}
# 		""",
# 		{
# 			"boms": tuple(bom_map),
# 			"sos": tuple(so_list) or ("",),
# 			"from_date": filters.from_date,
# 			"to_date": filters.to_date,
# 		},
# 		as_dict=1,
# 	)

# 	so_set = set(so_list)
# 	wo_map = {}
# 	for wo in wos:
# 		group = None
# 		if wo.sales_order in so_set and not filters.bom:
# 			group = wo.sales_order
# 		else:
# 			for f in bom_fields:
# 				if wo.get(f) in bom_map:
# 					b = bom_map[wo.get(f)]
# 					group = b.sales_order or b.name
# 					break
# 		if group:
# 			wo.group = group
# 			wo_map[wo.name] = wo
# 	return wo_map


# def get_consumed(bom_map, so_list, filters):
# 	wo_map = get_work_orders(bom_map, so_list, filters)
# 	if not wo_map:
# 		return {}

# 	items = frappe.db.sql(
# 		"""
# 		select woi.parent, woi.item_code, woi.consumed_qty, woi.transferred_qty, woi.rate
# 		from `tabWork Order Item` woi
# 		where woi.parenttype = 'Work Order' and woi.parent in %(wos)s
# 		""",
# 		{"wos": tuple(wo_map)},
# 		as_dict=1,
# 	)

# 	used = {}
# 	for it in items:
# 		wo = wo_map[it.parent]
# 		d = used.setdefault(
# 			(wo.group, it.item_code),
# 			frappe._dict(consumed=0.0, transferred=0.0, amount=0.0, last_date=None),
# 		)
# 		d.consumed += flt(it.consumed_qty)
# 		d.transferred += flt(it.transferred_qty)
# 		d.amount += flt(it.consumed_qty) * flt(it.rate)
# 		if wo.wo_date and (not d.last_date or getdate(wo.wo_date) > getdate(d.last_date)):
# 			d.last_date = getdate(wo.wo_date)
# 	return used


# def get_stock(items, filters):
# 	if not items:
# 		return {}
# 	cond, params = "", {"items": tuple(items), "company": filters.company}
# 	if filters.warehouse:
# 		lft, rgt = frappe.db.get_value("Warehouse", filters.warehouse, ["lft", "rgt"])
# 		params.update(lft=lft, rgt=rgt)
# 		cond = """ and exists (select 1 from `tabWarehouse` w where w.name = b.warehouse
# 			and w.lft >= %(lft)s and w.rgt <= %(rgt)s)"""
# 	elif filters.company:
# 		cond = """ and exists (select 1 from `tabWarehouse` w where w.name = b.warehouse
# 			and w.company = %(company)s)"""

# 	return dict(
# 		frappe.db.sql(
# 			f"""select b.item_code, sum(b.actual_qty) from `tabBin` b
# 			where b.item_code in %(items)s {cond} group by b.item_code""",
# 			params,
# 		)
# 	)


# # ------------------------------------------------------------------ columns
# def get_columns():
# 	return [
# 		{"label": _("Sales Order"), "fieldname": "sales_order", "fieldtype": "Link", "options": "Sales Order", "width": 110},
# 		{"label": _("BOM"), "fieldname": "bom", "fieldtype": "Data", "width": 150},
# 		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 160},
# 		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 100},
# 		{"label": _("Material Description"), "fieldname": "description", "fieldtype": "Data", "width": 260},
# 		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
# 		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
# 		{"label": _("Issued Qty"), "fieldname": "issued_qty", "fieldtype": "Float", "width": 90},
# 		{"label": _("Issued Date"), "fieldname": "issued_date", "fieldtype": "Date", "width": 105},
# 		{"label": _("Issue Qty (Transferred)"), "fieldname": "transferred_qty", "fieldtype": "Float", "width": 120},
# 		{"label": _("Total Issued Qty"), "fieldname": "total_issued", "fieldtype": "Float", "width": 110},
# 		{"label": _("Current Stock Qty"), "fieldname": "current_stock", "fieldtype": "Float", "width": 110},
# 		{"label": _("Balance Qty"), "fieldname": "balance_qty", "fieldtype": "Float", "width": 100},
# 		{"label": _("% Issued"), "fieldname": "per_issued", "fieldtype": "Percent", "width": 90},
# 		{"label": _("Issue Amount"), "fieldname": "issue_amount", "fieldtype": "Currency", "width": 120},
# 	]






# Material Report (Script Report, Ref DocType: BOM, Module: pyro_reports)
#
# Filters: Company, From Date, To Date, Sales Order, Customer, Show Pending Only, Include Inactive BOMs
#
# A row (Sales Order + Raw Material) is shown when, inside From Date - To Date,
#   a Work Order was created from its BOM, or the BOM itself was created.
#
# Qty            -> BOM Item stock_qty (full requirement)
# Issued Qty     -> consumed qty of Work Orders dated inside From - To Date (that month's usage)
# Issued Date    -> latest Work Order date inside the period
# Issue Qty (Transferred) -> transferred qty of Work Orders inside the period
# Total Issued   -> consumed qty of all Work Orders up to To Date
# Balance Qty    -> Qty - Total Issued
# % Issued       -> Total Issued / Qty
# Issue Amount   -> period consumed qty x Work Order Item rate
# Current Stock  -> Bin actual_qty in the company's warehouses

import frappe
from frappe import _
from frappe.utils import flt, getdate


def execute(filters=None):
	filters = frappe._dict(filters or {})
	validate_filters(filters)
	return get_columns(), get_data(filters)


def validate_filters(filters):
	if not filters.from_date or not filters.to_date:
		frappe.throw(_("From Date and To Date are mandatory"))
	filters.from_date = getdate(filters.from_date)
	filters.to_date = getdate(filters.to_date)
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date cannot be after To Date"))


# ------------------------------------------------------------------ helpers
def find_link_fields(doctype, target, preferred=()):
	"""Link fieldnames on `doctype` that point to `target` (preferred names first)."""
	meta = frappe.get_meta(doctype)
	found = [f for f in preferred if meta.has_field(f)]
	for df in meta.fields:
		if df.fieldtype == "Link" and df.options == target and df.fieldname not in found:
			found.append(df.fieldname)
	return found


def get_wo_date_field():
	meta = frappe.get_meta("Work Order")
	for f in ("posting_date", "custom_posting_date", "transaction_date"):
		if meta.has_field(f):
			return f
	return "planned_start_date"


def in_period(d, filters):
	return bool(d) and filters.from_date <= getdate(d) <= filters.to_date


# ------------------------------------------------------------------ data
def get_data(filters):
	so_fields = find_link_fields("BOM", "Sales Order", ("sales_order", "custom_sales_order"))
	so_field = so_fields[0] if so_fields else None

	boms = get_boms(filters, so_field)
	if not boms:
		return []

	bom_map = {b.name: b for b in boms}
	so_list = sorted({b.sales_order for b in boms if b.sales_order})

	rows = get_required_items(bom_map, filters)
	if not rows:
		return []

	used = get_consumed(bom_map, so_list, filters)
	customers = get_customers(so_list)
	stock = get_stock({r.item_code for r in rows.values()}, filters)

	data = []
	for key, r in rows.items():
		u = used.get(key) or frappe._dict(
			period_consumed=0, total_consumed=0, transferred=0, amount=0, last_date=None, active=False
		)
		# show only rows with activity in the selected period
		if not (u.active or r.created_in_period):
			continue

		balance = flt(r.qty) - flt(u.total_consumed)
		if filters.show_pending_only and balance <= 0:
			continue

		cust = customers.get(r.sales_order) or frappe._dict()
		data.append(
			{
				"sales_order": r.sales_order,
				"bom": ", ".join(sorted(r.boms)),
				"customer_name": cust.get("customer_name") or cust.get("customer"),
				"item_code": r.item_code,
				"description": r.description,
				"qty": r.qty,
				"uom": r.uom,
				"issued_qty": u.period_consumed,
				"issued_date": u.last_date,
				"transferred_qty": u.transferred,
				"total_issued": u.total_consumed,
				"current_stock": flt(stock.get(r.item_code)),
				"balance_qty": balance,
				"per_issued": (flt(u.total_consumed) / r.qty * 100) if r.qty else 0,
				"issue_amount": u.amount,
			}
		)

	data.sort(key=lambda d: (d["sales_order"] or "", (d["description"] or "").lower()))
	return data


def get_boms(filters, so_field):
	conds = {"docstatus": 1, "creation": ("<=", f"{filters.to_date} 23:59:59")}
	if not filters.include_inactive:
		conds["is_active"] = 1
	if filters.company:
		conds["company"] = filters.company

	if so_field:
		if filters.sales_order:
			conds[so_field] = filters.sales_order
		elif filters.customer:
			sos = frappe.get_all(
				"Sales Order", {"customer": filters.customer, "docstatus": 1}, pluck="name"
			)
			conds[so_field] = ("in", sos or [""])
		else:
			conds[so_field] = ("is", "set")
	elif filters.sales_order or filters.customer:
		frappe.throw(_("BOM has no Link field to Sales Order."))

	fields = ["name", "item", "quantity", "company", "creation"]
	if so_field:
		fields.append(f"`{so_field}` as sales_order")

	boms = frappe.get_all("BOM", filters=conds, fields=fields)
	for b in boms:
		b.sales_order = b.get("sales_order") or ""
	return boms


def get_customers(so_list):
	if not so_list:
		return {}
	return {
		d.name: d
		for d in frappe.get_all(
			"Sales Order",
			filters={"name": ("in", so_list)},
			fields=["name", "customer", "customer_name"],
		)
	}


def get_required_items(bom_map, filters):
	items = frappe.db.sql(
		"""
		select bi.parent, bi.item_code, bi.item_name, bi.description,
			bi.stock_qty, bi.stock_uom
		from `tabBOM Item` bi
		where bi.parenttype = 'BOM' and bi.parent in %(boms)s
		order by bi.parent, bi.idx
		""",
		{"boms": tuple(bom_map)},
		as_dict=1,
	)

	rows = {}
	for it in items:
		bom = bom_map[it.parent]
		group = bom.sales_order or it.parent  # group by Sales Order, else by BOM
		r = rows.setdefault(
			(group, it.item_code),
			frappe._dict(
				sales_order=bom.sales_order,
				boms=set(),
				item_code=it.item_code,
				description=it.item_name or it.description,
				uom=it.stock_uom,
				qty=0.0,
				created_in_period=False,
			),
		)
		r.qty += flt(it.stock_qty)
		r.boms.add(it.parent)
		if in_period(bom.creation, filters):
			r.created_in_period = True
	return rows


def get_work_orders(bom_map, so_list, filters):
	"""Submitted Work Orders up to To Date made from these BOMs
	(bom_no / custom_source_production_bom) or these Sales Orders."""
	bom_fields = find_link_fields("Work Order", "BOM", ("bom_no", "custom_source_production_bom"))
	date_field = get_wo_date_field()

	conditions = [f"`{f}` in %(boms)s" for f in bom_fields]
	if so_list:
		conditions.append("sales_order in %(sos)s")

	wos = frappe.db.sql(
		f"""
		select name, sales_order, `{date_field}` as wo_date,
			{", ".join(f"`{f}`" for f in bom_fields)}
		from `tabWork Order`
		where docstatus = 1
			and date(`{date_field}`) <= %(to_date)s
			and ({" or ".join(conditions)})
		""",
		{"boms": tuple(bom_map), "sos": tuple(so_list) or ("",), "to_date": filters.to_date},
		as_dict=1,
	)

	so_set = set(so_list)
	wo_map = {}
	for wo in wos:
		group = None
		if wo.sales_order in so_set:
			group = wo.sales_order
		else:
			for f in bom_fields:
				if wo.get(f) in bom_map:
					b = bom_map[wo.get(f)]
					group = b.sales_order or b.name
					break
		if group:
			wo.group = group
			wo.in_period = in_period(wo.wo_date, filters)
			wo_map[wo.name] = wo
	return wo_map


def get_consumed(bom_map, so_list, filters):
	wo_map = get_work_orders(bom_map, so_list, filters)
	if not wo_map:
		return {}

	items = frappe.db.sql(
		"""
		select woi.parent, woi.item_code, woi.consumed_qty, woi.transferred_qty, woi.rate
		from `tabWork Order Item` woi
		where woi.parenttype = 'Work Order' and woi.parent in %(wos)s
		""",
		{"wos": tuple(wo_map)},
		as_dict=1,
	)

	used = {}
	for it in items:
		wo = wo_map[it.parent]
		d = used.setdefault(
			(wo.group, it.item_code),
			frappe._dict(
				period_consumed=0.0, total_consumed=0.0, transferred=0.0,
				amount=0.0, last_date=None, active=False,
			),
		)
		d.total_consumed += flt(it.consumed_qty)
		if wo.in_period:
			d.active = True
			d.period_consumed += flt(it.consumed_qty)
			d.transferred += flt(it.transferred_qty)
			d.amount += flt(it.consumed_qty) * flt(it.rate)
			wo_date = getdate(wo.wo_date)
			if not d.last_date or wo_date > d.last_date:
				d.last_date = wo_date
	return used


def get_stock(items, filters):
	if not items:
		return {}
	cond = ""
	if filters.company:
		cond = """ and exists (select 1 from `tabWarehouse` w
			where w.name = b.warehouse and w.company = %(company)s)"""
	return dict(
		frappe.db.sql(
			f"""select b.item_code, sum(b.actual_qty) from `tabBin` b
			where b.item_code in %(items)s {cond} group by b.item_code""",
			{"items": tuple(items), "company": filters.company},
		)
	)


# ------------------------------------------------------------------ columns
def get_columns():
	return [
		{"label": _("Sales Order"), "fieldname": "sales_order", "fieldtype": "Link", "options": "Sales Order", "width": 110},
		{"label": _("BOM"), "fieldname": "bom", "fieldtype": "Data", "width": 150},
		{"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 160},
		{"label": _("Item Code"), "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 100},
		{"label": _("Material Description"), "fieldname": "description", "fieldtype": "Data", "width": 260},
		{"label": _("Qty"), "fieldname": "qty", "fieldtype": "Float", "width": 90},
		{"label": _("UOM"), "fieldname": "uom", "fieldtype": "Link", "options": "UOM", "width": 70},
		{"label": _("Issued Qty"), "fieldname": "issued_qty", "fieldtype": "Float", "width": 90},
		{"label": _("Issued Date"), "fieldname": "issued_date", "fieldtype": "Date", "width": 105},
		{"label": _("Issue Qty (Transferred)"), "fieldname": "transferred_qty", "fieldtype": "Float", "width": 120},
		{"label": _("Total Issued Qty"), "fieldname": "total_issued", "fieldtype": "Float", "width": 110},
		{"label": _("Current Stock Qty"), "fieldname": "current_stock", "fieldtype": "Float", "width": 110},
		{"label": _("Balance Qty"), "fieldname": "balance_qty", "fieldtype": "Float", "width": 100},
		{"label": _("% Issued"), "fieldname": "per_issued", "fieldtype": "Percent", "width": 90},
		{"label": _("Issue Amount"), "fieldname": "issue_amount", "fieldtype": "Currency", "width": 120},
	]