from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
import math

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///inventario.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# --- MODELOS DE BASE DE DATOS ---

class Insumo(db.Model):
    __tablename__ = 'insumos'
    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(100), nullable=False)
    categoria = db.Column(db.String(50), default='Materia Prima') # 'Materia Prima', 'Bebida', 'Dulces'
    es_paquete = db.Column(db.Boolean, default=False)
    unidades_por_paquete = db.Column(db.Float, default=1.0)
    stock_actual = db.Column(db.Float, default=0.0) # Siempre guardado en UNIDADES INDIVIDUALES
    alerta_minima = db.Column(db.Float, default=0.0) # En unidades
    stock_deseado = db.Column(db.Float, default=0.0) # En unidades

    def to_dict(self):
        paquetes = 0
        sueltas = self.stock_actual
        if self.es_paquete and self.unidades_por_paquete > 0:
            paquetes = int(self.stock_actual // self.unidades_por_paquete)
            sueltas = round(self.stock_actual % self.unidades_por_paquete, 2)

        return {
            'id': self.id,
            'nombre': self.nombre,
            'categoria': self.categoria,
            'es_paquete': self.es_paquete,
            'unidades_por_paquete': self.unidades_por_paquete,
            'stock_actual': self.stock_actual,
            'paquetes_completos': paquetes,
            'unidades_sueltas': sueltas,
            'alerta_minima': self.alerta_minima,
            'stock_deseado': self.stock_deseado,
            'en_alerta': self.stock_actual <= self.alerta_minima
        }

class Receta(db.Model):
    __tablename__ = 'recetas'
    id = db.Column(db.Integer, primary_key=True)
    producto_pos_id = db.Column(db.String(100), nullable=False)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumos.id'), nullable=False)
    cantidad_a_descontar = db.Column(db.Float, nullable=False) # En unidades del insumo

    insumo = db.relationship('Insumo', backref=db.backref('recetas', lazy=True))

class MovimientoStock(db.Model):
    __tablename__ = 'movimientos_stock'
    id = db.Column(db.Integer, primary_key=True)
    insumo_id = db.Column(db.Integer, db.ForeignKey('insumos.id'), nullable=False)
    tipo = db.Column(db.String(20), nullable=False) # 'entrada', 'salida', 'venta_pos', 'consumo_personal'
    cantidad = db.Column(db.Float, nullable=False) # En unidades
    motivo = db.Column(db.String(200))
    fecha = db.Column(db.DateTime, default=db.func.current_timestamp())

# --- RUTAS DE NAVEGACIÓN ---

@app.route('/')
def index():
    return render_template('index.html')

# --- RUTAS DE API ---

@app.route('/api/estado-inventario', methods=['GET'])
def estado_inventario():
    insumos = Insumo.query.all()
    return jsonify([i.to_dict() for i in insumos])

@app.route('/api/insumos', methods=['POST', 'PUT'])
def guardar_insumo():
    data = request.json
    
    if request.method == 'POST':
        es_paq = bool(data.get('es_paquete', False))
        unidades_paq = float(data.get('unidades_por_paquete', 1.0)) if es_paq else 1.0
        
        cant_inicial = float(data.get('cantidad_inicial', 0.0))
        stock_inicial_unidades = cant_inicial * unidades_paq if es_paq else cant_inicial

        stock_deseado_val = float(data.get('stock_deseado', 0.0))
        if data.get('stock_deseado_tipo') == 'paquetes' and es_paq:
            stock_deseado_val = stock_deseado_val * unidades_paq

        nuevo = Insumo(
            nombre=data['nombre'],
            categoria=data.get('categoria', 'Materia Prima'),
            es_paquete=es_paq,
            unidades_por_paquete=unidades_paq,
            stock_actual=stock_inicial_unidades,
            alerta_minima=float(data.get('alerta_minima', 0.0)),
            stock_deseado=stock_deseado_val
        )
        db.session.add(nuevo)
        db.session.commit()
        return jsonify({'status': 'ok', 'id': nuevo.id})

    elif request.method == 'PUT':
        insumo = Insumo.query.get(data['id'])
        if not insumo:
            return jsonify({'error': 'Insumo no encontrado'}), 404

        insumo.nombre = data['nombre']
        insumo.categoria = data.get('categoria', 'Materia Prima')
        insumo.es_paquete = bool(data.get('es_paquete', False))
        insumo.unidades_por_paquete = float(data.get('unidades_por_paquete', 1.0)) if insumo.es_paquete else 1.0
        insumo.alerta_minima = float(data.get('alerta_minima', 0.0))

        stock_deseado_val = float(data.get('stock_deseado', 0.0))
        if data.get('stock_deseado_tipo') == 'paquetes' and insumo.es_paquete:
            stock_deseado_val = stock_deseado_val * insumo.unidades_por_paquete

        insumo.stock_deseado = stock_deseado_val

        db.session.commit()
        return jsonify({'status': 'ok'})

@app.route('/api/recetas', methods=['GET', 'POST', 'PUT'])
def gestionar_recetas():
    if request.method == 'GET':
        recetas = Receta.query.all()
        resultado = []
        for r in recetas:
            resultado.append({
                'id': r.id,
                'pos_id': r.producto_pos_id,
                'insumo': r.insumo.nombre if r.insumo else 'Desconocido',
                'cantidad': r.cantidad_a_descontar,
                'unidad': 'unidades'
            })
        return jsonify(resultado)

    elif request.method == 'POST':
        data = request.json
        pos_id = data['producto_pos_id']
        items = data['items']

        for item in items:
            nueva = Receta(
                producto_pos_id=pos_id,
                insumo_id=item['insumo_id'],
                cantidad_a_descontar=float(item['cantidad_a_descontar'])
            )
            db.session.add(nueva)
        db.session.commit()
        return jsonify({'status': 'ok'})

    elif request.method == 'PUT':
        data = request.json
        receta = Receta.query.get(data['receta_id'])
        if receta:
            receta.cantidad_a_descontar = float(data['cantidad_a_descontar'])
            db.session.commit()
            return jsonify({'status': 'ok'})
        return jsonify({'error': 'Receta no encontrada'}), 404

@app.route('/api/ajustar-stock', methods=['POST'])
def ajustar_stock():
    data = request.json
    insumo = Insumo.query.get(data['insumo_id'])
    if not insumo:
        return jsonify({'error': 'Insumo no encontrado'}), 404

    cantidad_ingresada = float(data['cantidad'])
    es_ingreso_paquetes = data.get('ingreso_modo') == 'paquetes'

    cantidad_unidades = cantidad_ingresada * insumo.unidades_por_paquete if (es_ingreso_paquetes and insumo.es_paquete) else cantidad_ingresada

    tipo = data['tipo'] # 'entrada', 'salida', 'consumo_personal'
    
    if tipo == 'entrada':
        insumo.stock_actual += cantidad_unidades
    elif tipo in ['salida', 'consumo_personal']:
        insumo.stock_actual -= cantidad_unidades

    movimiento = MovimientoStock(
        insumo_id=insumo.id,
        tipo=tipo,
        cantidad=cantidad_unidades,
        motivo=data.get('motivo', 'Ajuste manual')
    )
    
    db.session.add(movimiento)
    db.session.commit()
    return jsonify({'status': 'ok', 'nuevo_stock': insumo.stock_actual})

@app.route('/api/orden-compra-sugerida', methods=['GET'])
def orden_compra_sugerida():
    insumos = Insumo.query.all()
    sugerencias = []

    for i in insumos:
        if i.stock_actual <= i.alerta_minima or i.stock_actual < i.stock_deseado:
            faltante_unidades = max(0.0, i.stock_deseado - i.stock_actual)

            if faltante_unidades > 0:
                if i.es_paquete and i.unidades_por_paquete > 0:
                    paquetes_a_comprar = math.ceil(faltante_unidades / i.unidades_por_paquete)
                    texto_compra = f"{paquetes_a_comprar} paquete(s) (Caja/Pack x{int(i.unidades_por_paquete)})"
                else:
                    texto_compra = f"{round(faltante_unidades, 2)} unidades"

                motivo = "Stock Bajo (Alerta)" if i.stock_actual <= i.alerta_minima else "Reabastecimiento Ideal"

                sugerencias.append({
                    'id': i.id,
                    'nombre': i.nombre,
                    'categoria': i.categoria,
                    'stock_actual_unidades': i.stock_actual,
                    'comprar': texto_compra,
                    'motivo': motivo
                })

    return jsonify(sugerencias)

@app.route('/api/consumo-personal', methods=['POST'])
def consumo_personal():
    data = request.json
    producto_pos_id = data.get('producto_pos_id')
    cantidad_platos = float(data.get('cantidad_platos', 1.0))
    motivo = data.get('motivo', 'Consumo de Personal')

    recetas = Receta.query.filter_by(producto_pos_id=producto_pos_id).all()

    if not recetas:
        return jsonify({'status': 'error', 'message': 'No se encontraron recetas vinculadas a este plato.'}), 404

    insumos_descontados = []
    for r in recetas:
        insumo = Insumo.query.get(r.insumo_id)
        if insumo:
            total_descuento = r.cantidad_a_descontar * cantidad_platos
            insumo.stock_actual -= total_descuento

            mov = MovimientoStock(
                insumo_id=insumo.id,
                tipo='consumo_personal',
                cantidad=total_descuento,
                motivo=f"{motivo} ({cantidad_platos}x {producto_pos_id})"
            )
            db.session.add(mov)
            insumos_descontados.append(f"{insumo.nombre}: -{total_descuento}")

    db.session.commit()
    return jsonify({
        'status': 'ok',
        'message': f'Se descontaron exitosamente los ingredientes para {cantidad_platos} plato(s).',
        'detalles': insumos_descontados
    })

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, port=5000)