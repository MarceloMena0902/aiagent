class ValidadorTransaccional:

    def validar_preorden(
        self,
        monto_total: float,
        nombre: str | None,
        ci_nit: str | None,
        correo: str | None,
        items: list[dict],
    ) -> dict:
        if not monto_total or monto_total <= 0:
            return {"valido": False, "razon": "El monto total debe ser mayor a cero."}

        if not nombre or not nombre.strip():
            return {"valido": False, "razon": "El nombre del cliente es requerido."}

        if not ci_nit or not ci_nit.strip() or len(ci_nit.strip()) < 5:
            return {"valido": False, "razon": "El CI/NIT debe tener al menos 5 caracteres."}

        if not correo or "@" not in correo:
            return {"valido": False, "razon": "El correo electrónico no es válido."}

        for item in items:
            cantidad = item.get("cantidad_pedida", item.get("cantidad", 0))
            if not cantidad or int(cantidad) <= 0:
                return {
                    "valido": False,
                    "razon": f"La cantidad del producto {item.get('id_producto', '?')} debe ser mayor a cero.",
                }

        return {"valido": True}
