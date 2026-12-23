"""HUGO BUSINESS: product catalog, pricing guardrails and sales copy."""
from __future__ import annotations
import argparse, json
from decimal import Decimal, InvalidOperation
from pathlib import Path

DEFAULT_CATALOG = {
    "currency": "ARS",
    "products": {
        "shorts": {"name": "Shorts", "price": "30000", "cost": None},
        "chombas": {"name": "Chombas", "price": "30000", "cost": None},
        "conjuntos": {"name": "Conjuntos", "price": "110000", "cost": None},
        "combo": {"name": "Camisa o chomba + shorts", "price": "60000", "cost": None},
        "zapatillas": {"name": "Zapatillas", "price": "120000", "cost": None}
    }
}
def _amount(value):
    try: number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc: raise ValueError("Monto inválido") from exc
    if not number.is_finite() or number < 0: raise ValueError("El monto debe ser finito y no negativo")
    return number
def load_catalog(path):
    target = Path(path)
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(DEFAULT_CATALOG, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data.get("products"), dict): raise ValueError("Catálogo inválido")
    return data
def save_catalog(path, data):
    target = Path(path); target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
def set_cost(path, sku, cost):
    data = load_catalog(path)
    if sku not in data["products"]: raise ValueError(f"Producto inexistente: {sku}")
    data["products"][sku]["cost"] = str(_amount(cost)); save_catalog(path, data)
    return data["products"][sku]
def set_price(path, sku, price):
    data = load_catalog(path)
    if sku not in data["products"]: raise ValueError(f"Producto inexistente: {sku}")
    value = _amount(price)
    if value <= 0: raise ValueError("El precio debe ser mayor que cero")
    data["products"][sku]["price"] = str(value)
    save_catalog(path, data)
    return data["products"][sku]

def record_completed_sale(path, sku, quantity, fees="0", other_cost="0",
                          note="", ledger_path="state/hugo_economy.json"):
    from hugo_economy import record_sale
    data = load_catalog(path)
    if sku not in data["products"]: raise ValueError(f"Producto inexistente: {sku}")
    product = data["products"][sku]
    if product.get("cost") is None:
        raise ValueError("Cargá el costo real antes de registrar la venta")
    try: count = int(quantity)
    except (TypeError, ValueError) as exc: raise ValueError("Cantidad inválida") from exc
    if count < 1: raise ValueError("La cantidad debe ser al menos 1")
    revenue = _amount(product["price"]) * count
    cogs = _amount(product["cost"]) * count
    charges = _amount(fees) + _amount(other_cost)
    state = record_sale(ledger_path, revenue, cogs, charges, note or f"Venta {sku} x{count}")
    return {"sku": sku, "quantity": count, "revenue": str(revenue),
            "cost_of_goods": str(cogs), "fees_and_other_costs": str(charges),
            "net_profit": str(revenue - cogs - charges), "ledger": state}

def pricing(path, sku, fee_pct="0", fixed_cost="0", shipping="0", packaging="0", target_margin_pct="0"):
    data = load_catalog(path)
    if sku not in data["products"]: raise ValueError(f"Producto inexistente: {sku}")
    product = data["products"][sku]
    if product.get("cost") is None:
        return {"sku": sku, "status": "COST_REQUIRED", "message": "Cargá el costo real del producto antes de calcular rentabilidad."}
    price, cost = _amount(product["price"]), _amount(product["cost"])
    fee_rate, margin_rate = _amount(fee_pct) / 100, _amount(target_margin_pct) / 100
    fixed = _amount(fixed_cost) + _amount(shipping) + _amount(packaging)
    if fee_rate >= 1 or margin_rate >= 1: raise ValueError("Comisiones y margen objetivo deben ser menores al 100%")
    variable_cost = cost + fixed
    net = price * (1 - fee_rate) - variable_cost
    break_even = variable_cost / (1 - fee_rate)
    target_price = variable_cost / (1 - fee_rate - margin_rate) if fee_rate + margin_rate < 1 else None
    return {"sku": sku, "name": product["name"], "sale_price": str(price), "cost": str(cost),
            "platform_fee_pct": str(_amount(fee_pct)), "fixed_costs": str(fixed),
            "estimated_net_profit": str(net.quantize(Decimal("0.01"))),
            "net_margin_pct": str((net / price * 100).quantize(Decimal("0.01"))) if price else "0",
            "break_even_price": str(break_even.quantize(Decimal("0.01"))),
            "price_for_target_margin": str(target_price.quantize(Decimal("0.01"))) if target_price is not None else None,
            "profitable_before_tax": net > 0,
            "warning": "Estimación: incluir impuestos, devoluciones, descuentos y costos no cargados."}
def listing(path, sku):
    data = load_catalog(path)
    if sku not in data["products"]: raise ValueError(f"Producto inexistente: {sku}")
    p = data["products"][sku]
    price_text = f"{int(_amount(p['price'])):,}".replace(",", ".")
    return f"{p['name']} — ARS {price_text}\nCalidad 5G premium. Consultá talles, colores y disponibilidad. Entrega y formas de pago a coordinar.\n#Ropa #CalidadPremium #Ofertas"
def main():
    parser = argparse.ArgumentParser(description="HUGO BUSINESS: catálogo y márgenes")
    parser.add_argument("--catalog", default="state/hugo_catalog.json")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init")
    p = sub.add_parser("set-cost"); p.add_argument("sku"); p.add_argument("cost")
    p = sub.add_parser("set-price"); p.add_argument("sku"); p.add_argument("price")
    p = sub.add_parser("sale"); p.add_argument("sku"); p.add_argument("quantity", type=int)
    p.add_argument("--fees", default="0"); p.add_argument("--other-cost", default="0")
    p.add_argument("--note", default=""); p.add_argument("--ledger", default="state/hugo_economy.json")
    p = sub.add_parser("quote"); p.add_argument("sku"); p.add_argument("--fee", default="0")
    p.add_argument("--fixed", default="0"); p.add_argument("--shipping", default="0")
    p.add_argument("--packaging", default="0"); p.add_argument("--margin", default="0")
    p = sub.add_parser("listing"); p.add_argument("sku")
    args = parser.parse_args()
    if args.command == "init": result = load_catalog(args.catalog)
    elif args.command == "set-cost": result = set_cost(args.catalog, args.sku, args.cost)
    elif args.command == "set-price": result = set_price(args.catalog, args.sku, args.price)
    elif args.command == "sale": result = record_completed_sale(args.catalog, args.sku, args.quantity, args.fees, args.other_cost, args.note, args.ledger)
    elif args.command == "quote": result = pricing(args.catalog, args.sku, args.fee, args.fixed, args.shipping, args.packaging, args.margin)
    else: result = {"listing": listing(args.catalog, args.sku)}
    print(json.dumps(result, indent=2, ensure_ascii=False))
if __name__ == "__main__": main()
