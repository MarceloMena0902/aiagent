CREATE TABLE IF NOT EXISTS usuarios_clientes (
    id_cliente SERIAL PRIMARY KEY,
    nombre_completo VARCHAR(150) NOT NULL,
    ci_nit VARCHAR(20) NOT NULL,
    correo_electronico VARCHAR(100) UNIQUE NOT NULL,
    pin_hash VARCHAR(64) NOT NULL,
    telefono VARCHAR(15),
    fecha_registro TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sesiones_chat (
    id_sesion_chat VARCHAR(100) PRIMARY KEY,
    id_cliente INTEGER REFERENCES usuarios_clientes(id_cliente),
    fecha_inicio TIMESTAMP DEFAULT NOW(),
    estado_sesion VARCHAR(20) DEFAULT 'activa'
);

CREATE TABLE IF NOT EXISTS historial_memoria_chat (
    id_mensaje SERIAL PRIMARY KEY,
    id_sesion_chat VARCHAR(100)
        REFERENCES sesiones_chat(id_sesion_chat),
    rol_emisor VARCHAR(20) NOT NULL,
    contenido_texto TEXT NOT NULL,
    fecha_emision TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventario_productos (
    id_producto SERIAL PRIMARY KEY,
    codigo_sku VARCHAR(50) NOT NULL UNIQUE,
    nombre_producto VARCHAR(100) NOT NULL,
    descripcion TEXT,
    categoria VARCHAR(50),
    precio_unitario NUMERIC(10,2) NOT NULL,
    stock_disponible INTEGER NOT NULL,
    imagen_url TEXT
);

CREATE TABLE IF NOT EXISTS pedidos_preorden (
    id_preorden SERIAL PRIMARY KEY,
    id_cliente INTEGER
        REFERENCES usuarios_clientes(id_cliente),
    id_sesion_chat VARCHAR(100)
        REFERENCES sesiones_chat(id_sesion_chat),
    monto_total NUMERIC(10,2) NOT NULL,
    estado_logico VARCHAR(25) DEFAULT 'pendiente_pago',
    fecha_creacion TIMESTAMP DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS detalles_preorden (
    id_detalle SERIAL PRIMARY KEY,
    id_preorden INTEGER
        REFERENCES pedidos_preorden(id_preorden),
    id_producto INTEGER
        REFERENCES inventario_productos(id_producto),
    cantidad_pedida INTEGER NOT NULL,
    precio_historico NUMERIC(10,2) NOT NULL
);
