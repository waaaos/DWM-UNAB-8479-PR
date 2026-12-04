from database import SessionLocal, engine, Base
from models import ProductoDB

def poblar_inventario():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    
    # Agrega solo los productos que falten
    productos_iniciales = [
        {"nombre": "Hamburguesa Clásica", "precio": 7500, "categoria": "Hamburguesas"},
        {"nombre": "Hamburguesa Doble Big", "precio": 9900, "categoria": "Hamburguesas"},
        {"nombre": "Hamburguesa Vegana", "precio": 8500, "categoria": "Hamburguesas"},
        {"nombre": "Porción de Papas", "precio": 6000, "categoria": "Acompañamientos"},
        {"nombre": "Lata Coca-Cola 350cc", "precio": 2000, "categoria": "Bebidas"},
        {"nombre": "Combo Clásico", "precio": 8900, "categoria": "Promos"},
        {"nombre": "Aros de Cebolla", "precio": 5500, "categoria": "Acompañamientos"},
        {"nombre": "Lata Sprite 350cc", "precio": 2000, "categoria": "Bebidas"},
        {"nombre": "Queso Cheddar", "precio": 1500, "categoria": "Extras"},
        {"nombre": "Salsa BBQ", "precio": 1000, "categoria": "Extras"},
        {"nombre": "Mayo Ajo Casera", "precio": 1000, "categoria": "Extras"}
    ]

    existentes = {p.nombre for p in db.query(ProductoDB).all()}
    nuevos = [ProductoDB(**p) for p in productos_iniciales if p["nombre"] not in existentes]
    db.add_all(nuevos)
    db.commit()
    print(f"Productos agregados: {len(nuevos)}")

    db.close()

if __name__ == "__main__":
    poblar_inventario()
