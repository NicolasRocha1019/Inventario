-- Esquema de Base de Datos para PostgreSQL

CREATE TABLE IF NOT EXISTS insumos (
    id SERIAL PRIMARY KEY,
    nombre VARCHAR(100) NOT NULL,
    stock_actual NUMERIC(10, 3) NOT NULL,
    unidad VARCHAR(20) NOT NULL,
    alerta_minima NUMERIC(10, 3) NOT NULL
);

CREATE TABLE IF NOT EXISTS recetas (
    id SERIAL PRIMARY KEY,
    producto_pos_id VARCHAR(50) NOT NULL,
    insumo_id INT REFERENCES insumos(id) ON DELETE CASCADE,
    cantidad_a_descontar NUMERIC(10, 3) NOT NULL
);

-- Datos iniciales de prueba
INSERT INTO insumos (nombre, stock_actual, unidad, alerta_minima) VALUES
('Carne Al Pastor', 10.000, 'kg', 2.000),
('Paquetes de Tortilla (x10)', 15.000, 'paquete', 3.000),
('Contenedor Plástico', 100.000, 'unidad', 20.000);

-- Ejemplo de Receta: "Orden Tacos Pastor" en Totit (ID Producto: 'TACO-01')
INSERT INTO recetas (producto_pos_id, insumo_id, cantidad_a_descontar) VALUES
('TACO-01', 1, 0.080),  -- Descuenta 80 gramos (0.080 kg) de carne
('TACO-01', 2, 0.300),  -- Descuenta 0.3 paquetes (3 tortillas de paquete de 10)
('TACO-01', 3, 1.000);  -- Descuenta 1 contenedor plástico
