from functools import lru_cache
from django.conf import settings
from django.db import connections
from pymongo import MongoClient
import redis


@lru_cache(maxsize=1)
def get_mongo_client() -> MongoClient:
    """Devuelve un cliente reutilizable de MongoDB (motor NoSQL documental)."""
    return MongoClient(settings.MONGO_URI, serverSelectionTimeoutMS=3000)


def get_mongo_db():
    """Devuelve la base de datos configurada en MongoDB."""
    return get_mongo_client()[settings.MONGO_DB]


def get_mongo_collection(collection_name: str):
    """Obtiene una colección específica en MongoDB."""
    return get_mongo_db()[collection_name]


@lru_cache(maxsize=1)
def get_redis_client() -> redis.Redis:
    """Devuelve un cliente reutilizable de Redis (motor Clave-Valor)."""
    return redis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        db=settings.REDIS_DB,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )


def check_databases_health() -> dict:
    """Verifica el estado de conexión de los tres motores de base de datos."""
    status = {}

    # 1. Motor Relacional (PostgreSQL)
    try:
        with connections['default'].cursor() as cursor:
            cursor.execute('SELECT version();')
            version = cursor.fetchone()[0]
        status['relacional_postgresql'] = {
            'conectado': True,
            'motor': 'PostgreSQL',
            'base_datos': settings.DATABASES['default']['NAME'],
            'detalle': version,
        }
    except Exception as exc:
        status['relacional_postgresql'] = {
            'conectado': False,
            'motor': 'PostgreSQL',
            'error': str(exc),
        }

    # 2. Motor NoSQL Documental (MongoDB)
    try:
        client = get_mongo_client()
        info = client.admin.command('ping')
        server_info = client.server_info()
        status['nosql_mongodb'] = {
            'conectado': info.get('ok') == 1.0,
            'motor': 'MongoDB',
            'base_datos': settings.MONGO_DB,
            'detalle': f"MongoDB {server_info.get('version', 'desconocida')}",
        }
    except Exception as exc:
        status['nosql_mongodb'] = {
            'conectado': False,
            'motor': 'MongoDB',
            'error': str(exc),
        }

    # 3. Motor Clave-Valor (Redis)
    try:
        r = get_redis_client()
        pong = r.ping()
        info = r.info('server')
        status['clave_valor_redis'] = {
            'conectado': bool(pong),
            'motor': 'Redis',
            'db': settings.REDIS_DB,
            'detalle': f"Redis {info.get('redis_version', 'desconocida')}",
        }
    except Exception as exc:
        status['clave_valor_redis'] = {
            'conectado': False,
            'motor': 'Redis',
            'error': str(exc),
        }

    return status
