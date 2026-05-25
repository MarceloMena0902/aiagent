import os
import logging
from pathlib import Path
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import text
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://postgres:postgres@localhost:5432/ecommerce_agent"
)

engine = create_async_engine(
    DATABASE_URL,
    echo=False,
    pool_pre_ping=True,
    connect_args={"ssl": False},
)
AsyncSessionLocal = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


PRODUCTS_INSERT = """
INSERT INTO inventario_productos
(codigo_sku, nombre_producto, descripcion, categoria,
precio_unitario, stock_disponible, imagen_url) VALUES
('LAP-001','Laptop HP Pavilion 15',
'Intel i5 12va gen, 8GB RAM, 512GB SSD, pantalla FHD',
'Laptops',4500.00,5,
'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400'),
('LAP-002','Laptop Dell Inspiron 14',
'AMD Ryzen 5, 16GB RAM, 512GB SSD, pantalla IPS',
'Laptops',5200.00,3,
'https://images.unsplash.com/photo-1593642632559-0c6d3fc62b89?w=400'),
('LAP-003','MacBook Air M2',
'Chip Apple M2, 8GB RAM, 256GB SSD, Liquid Retina',
'Laptops',9800.00,2,
'https://images.unsplash.com/photo-1611186871525-6dc1c6abcd15?w=400'),
('CEL-001','Samsung Galaxy A55',
'AMOLED 6.6", 128GB, cámara 50MP, batería 5000mAh',
'Celulares',2100.00,8,
'https://images.unsplash.com/photo-1610945415295-d9bbf067e59c?w=400'),
('CEL-002','iPhone 15',
'Chip A16, Super Retina 6.1", cámara 48MP, 128GB',
'Celulares',6500.00,4,
'https://images.unsplash.com/photo-1695048133142-1a20484d2569?w=400'),
('CEL-003','Xiaomi Redmi Note 13',
'AMOLED 6.67", 256GB, cámara 108MP',
'Celulares',1350.00,12,
'https://images.unsplash.com/photo-1592899677977-9c10ca588bbd?w=400'),
('AUD-001','Auriculares Sony WH-1000XM5',
'Cancelación de ruido activa, 30h batería, BT 5.2',
'Audio',1800.00,6,
'https://images.unsplash.com/photo-1546435770-a3e426bf472b?w=400'),
('AUD-002','AirPods Pro 2da Gen',
'Cancelación adaptativa, chip H2, estuche MagSafe',
'Audio',1950.00,5,
'https://images.unsplash.com/photo-1600294037681-c80b4cb5b434?w=400'),
('TAB-001','iPad 10ma Generación',
'Chip A14, pantalla 10.9", 64GB, Apple Pencil compatible',
'Tablets',3200.00,4,
'https://images.unsplash.com/photo-1544244015-0df4b3ffc6b0?w=400'),
('TAB-002','Samsung Galaxy Tab S9',
'Dynamic AMOLED 11", 128GB, S Pen incluido',
'Tablets',4100.00,3,
'https://images.unsplash.com/photo-1589739900266-43b2843f4c12?w=400'),
('ACC-001','Teclado Mecánico Logitech MX Keys',
'Inalámbrico retroiluminado, Windows/Mac compatible',
'Accesorios',850.00,10,
'https://images.unsplash.com/photo-1587829741301-dc798b83add3?w=400'),
('ACC-002','Mouse Logitech MX Master 3',
'Ergonómico, 7 botones, recarga USB-C, 70 días batería',
'Accesorios',620.00,15,
'https://images.unsplash.com/photo-1527864550417-7fd91fc51a46?w=400'),
('ACC-003','Monitor LG 27 4K',
'Panel IPS, 3840x2160, HDR400, USB-C',
'Monitores',3500.00,3,
'https://images.unsplash.com/photo-1527443224154-c4a573d5746f?w=400'),
('ALM-001','SSD Externo Samsung T7 1TB',
'USB 3.2, velocidad 1050MB/s, resistente a golpes',
'Almacenamiento',680.00,9,
'https://images.unsplash.com/photo-1597872200969-2b65d56bd16b?w=400'),
('ALM-002','Disco Duro WD My Passport 2TB',
'USB 3.0, Windows/Mac compatible, software de backup',
'Almacenamiento',450.00,11,
'https://images.unsplash.com/photo-1531492746076-161ca9bcad58?w=400');
"""


async def init_db():
    schema_path = Path(__file__).parent / "schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")

    async with engine.begin() as conn:
        # Execute schema (CREATE TABLE IF NOT EXISTS)
        for statement in schema_sql.split(";"):
            stmt = statement.strip()
            if stmt:
                await conn.execute(text(stmt))

        # Seed products if empty
        result = await conn.execute(
            text("SELECT COUNT(*) FROM inventario_productos")
        )
        count = result.scalar()
        if count == 0:
            logger.info("Seeding product inventory...")
            for statement in PRODUCTS_INSERT.split(";"):
                stmt = statement.strip()
                if stmt:
                    await conn.execute(text(stmt))
            logger.info("Product inventory seeded successfully.")

    logger.info("Database initialized.")
