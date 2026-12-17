import json
from bson import ObjectId
from bson.errors import InvalidId
from django.utils import timezone

from .db_clients import get_mongo_collection, get_redis_client


class ValidationError(ValueError):
    """Error de validación para datos de entrada en repositorios."""


def _now_iso() -> str:
    return timezone.now().isoformat()


def _parse_bool(value, default=False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'si', 'sí')
    if value is None:
        return default
    return bool(value)


def _parse_str_list(value) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [s.strip() for s in value.split(',') if s.strip()]
    raise ValidationError('Se esperaba una lista o texto separado por comas.')


class MongoCollectionRepository:
    """Repositorio genérico sobre MongoDB con soporte de borrado lógico."""

    collection_name: str = ''
    motor_name: str = 'MongoDB'

    def _collection(self):
        return get_mongo_collection(self.collection_name)

    def _serialize(self, doc: dict) -> dict:
        data = dict(doc)
        data['id'] = str(data.pop('_id'))
        data['motor'] = self.motor_name
        return data

    def _object_id(self, item_id: str) -> ObjectId | None:
        try:
            return ObjectId(item_id)
        except (InvalidId, TypeError):
            return None

    def normalize_create(self, payload: dict) -> dict:
        raise NotImplementedError

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        raise NotImplementedError

    def list_items(self, include_deleted: bool = False) -> list[dict]:
        query = {} if include_deleted else {'eliminado': False}
        docs = self._collection().find(query).sort('creado_en', -1)
        return [self._serialize(doc) for doc in docs]

    def get_item(self, item_id: str, include_deleted: bool = False) -> dict | None:
        oid = self._object_id(item_id)
        if oid is None:
            return None
        query = {'_id': oid}
        if not include_deleted:
            query['eliminado'] = False
        doc = self._collection().find_one(query)
        return self._serialize(doc) if doc else None

    def create_item(self, payload: dict) -> dict:
        now = _now_iso()
        doc = self.normalize_create(payload)
        doc.update({
            'eliminado': False,
            'fecha_eliminacion': None,
            'creado_en': now,
            'actualizado_en': now,
        })
        result = self._collection().insert_one(doc)
        doc['_id'] = result.inserted_id
        return self._serialize(doc)

    def update_item(self, item_id: str, payload: dict) -> dict | None:
        oid = self._object_id(item_id)
        if oid is None:
            return None
        col = self._collection()
        current = col.find_one({'_id': oid, 'eliminado': False})
        if not current:
            return None
        updates = self.normalize_patch(payload, current)
        if not updates:
            raise ValidationError('No se enviaron campos válidos para actualizar.')
        updates['actualizado_en'] = _now_iso()
        col.update_one({'_id': oid}, {'$set': updates})
        updated = col.find_one({'_id': oid})
        return self._serialize(updated)

    def soft_delete_item(self, item_id: str) -> dict | None:
        oid = self._object_id(item_id)
        if oid is None:
            return None
        col = self._collection()
        current = col.find_one({'_id': oid, 'eliminado': False})
        if not current:
            return None
        now = _now_iso()
        col.update_one(
            {'_id': oid},
            {'$set': {'eliminado': True, 'fecha_eliminacion': now, 'actualizado_en': now}},
        )
        updated = col.find_one({'_id': oid})
        return self._serialize(updated)


class PostreMongoRepository(MongoCollectionRepository):
    collection_name = 'postres'

    def normalize_create(self, payload: dict) -> dict:
        nombre = str(payload.get('nombre', '')).strip()
        if not nombre:
            raise ValidationError('El campo "nombre" es obligatorio.')
        if 'precio' not in payload:
            raise ValidationError('El campo "precio" es obligatorio.')
        try:
            precio = float(payload['precio'])
        except (TypeError, ValueError):
            raise ValidationError('El campo "precio" debe ser numérico.')
        if precio < 0:
            raise ValidationError('El precio no puede ser negativo.')

        return {
            'nombre': nombre,
            'categoria': str(payload.get('categoria', 'Pasteles')).strip() or 'Pasteles',
            'precio': round(precio, 2),
            'descripcion': str(payload.get('descripcion', '')).strip(),
            'ingredientes': _parse_str_list(payload.get('ingredientes')),
            'etiquetas': _parse_str_list(payload.get('etiquetas')),
            'disponible': _parse_bool(payload.get('disponible'), default=True),
        }

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        updates = {}
        if 'nombre' in payload:
            nombre = str(payload['nombre']).strip()
            if not nombre:
                raise ValidationError('El campo "nombre" no puede estar vacío.')
            updates['nombre'] = nombre
        if 'categoria' in payload:
            updates['categoria'] = str(payload['categoria']).strip()
        if 'precio' in payload:
            try:
                precio = float(payload['precio'])
            except (TypeError, ValueError):
                raise ValidationError('El campo "precio" debe ser numérico.')
            if precio < 0:
                raise ValidationError('El precio no puede ser negativo.')
            updates['precio'] = round(precio, 2)
        if 'descripcion' in payload:
            updates['descripcion'] = str(payload['descripcion']).strip()
        if 'ingredientes' in payload:
            updates['ingredientes'] = _parse_str_list(payload['ingredientes'])
        if 'etiquetas' in payload:
            updates['etiquetas'] = _parse_str_list(payload['etiquetas'])
        if 'disponible' in payload:
            updates['disponible'] = _parse_bool(payload['disponible'])
        return updates


class ResenaMongoRepository(MongoCollectionRepository):
    collection_name = 'resenas'

    def normalize_create(self, payload: dict) -> dict:
        cliente = str(payload.get('cliente', '')).strip()
        postre_nombre = str(payload.get('postre_nombre', '')).strip()
        if not cliente:
            raise ValidationError('El campo "cliente" es obligatorio.')
        if not postre_nombre:
            raise ValidationError('El campo "postre_nombre" es obligatorio.')
        try:
            calificacion = int(payload.get('calificacion'))
        except (TypeError, ValueError):
            raise ValidationError('El campo "calificacion" debe ser un entero entre 1 y 5.')
        if not 1 <= calificacion <= 5:
            raise ValidationError('La calificación debe estar entre 1 y 5.')

        return {
            'cliente': cliente,
            'postre_id': str(payload.get('postre_id', '')).strip() or None,
            'postre_nombre': postre_nombre,
            'calificacion': calificacion,
            'comentario': str(payload.get('comentario', '')).strip(),
            'etiquetas': _parse_str_list(payload.get('etiquetas')),
        }

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        updates = {}
        if 'cliente' in payload:
            cliente = str(payload['cliente']).strip()
            if not cliente:
                raise ValidationError('El campo "cliente" no puede estar vacío.')
            updates['cliente'] = cliente
        if 'postre_id' in payload:
            updates['postre_id'] = str(payload['postre_id']).strip() or None
        if 'postre_nombre' in payload:
            postre_nombre = str(payload['postre_nombre']).strip()
            if not postre_nombre:
                raise ValidationError('El campo "postre_nombre" no puede estar vacío.')
            updates['postre_nombre'] = postre_nombre
        if 'calificacion' in payload:
            try:
                calificacion = int(payload['calificacion'])
            except (TypeError, ValueError):
                raise ValidationError('El campo "calificacion" debe ser un entero entre 1 y 5.')
            if not 1 <= calificacion <= 5:
                raise ValidationError('La calificación debe estar entre 1 y 5.')
            updates['calificacion'] = calificacion
        if 'comentario' in payload:
            updates['comentario'] = str(payload['comentario']).strip()
        if 'etiquetas' in payload:
            updates['etiquetas'] = _parse_str_list(payload['etiquetas'])
        return updates


class RedisKeyValueRepository:
    """Repositorio genérico Clave-Valor sobre Redis con índice de claves y borrado lógico."""

    namespace: str = ''
    motor_name: str = 'Redis'

    def _client(self):
        return get_redis_client()

    def _item_key(self, item_id: str) -> str:
        return f'dulcepecado:{self.namespace}:{item_id}'

    def _index_key(self) -> str:
        return f'dulcepecado:{self.namespace}:ids'

    def _seq_key(self) -> str:
        return f'dulcepecado:{self.namespace}:seq'

    def _serialize(self, data: dict) -> dict:
        result = dict(data)
        result['motor'] = self.motor_name
        result['clave_redis'] = self._item_key(str(result['id']))
        return result

    def normalize_create(self, payload: dict) -> dict:
        raise NotImplementedError

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        raise NotImplementedError

    def list_items(self, include_deleted: bool = False) -> list[dict]:
        r = self._client()
        ids = sorted(r.smembers(self._index_key()), key=lambda x: int(x) if x.isdigit() else x, reverse=True)
        items = []
        for item_id in ids:
            raw = r.get(self._item_key(item_id))
            if not raw:
                continue
            data = json.loads(raw)
            if not include_deleted and data.get('eliminado', False):
                continue
            items.append(self._serialize(data))
        return items

    def get_item(self, item_id: str, include_deleted: bool = False) -> dict | None:
        r = self._client()
        raw = r.get(self._item_key(str(item_id)))
        if not raw:
            return None
        data = json.loads(raw)
        if not include_deleted and data.get('eliminado', False):
            return None
        return self._serialize(data)

    def create_item(self, payload: dict) -> dict:
        r = self._client()
        data = self.normalize_create(payload)
        item_id = str(r.incr(self._seq_key()))
        now = _now_iso()
        data.update({
            'id': item_id,
            'eliminado': False,
            'fecha_eliminacion': None,
            'creado_en': now,
            'actualizado_en': now,
        })
        r.set(self._item_key(item_id), json.dumps(data, ensure_ascii=False))
        r.sadd(self._index_key(), item_id)
        return self._serialize(data)

    def update_item(self, item_id: str, payload: dict) -> dict | None:
        r = self._client()
        key = self._item_key(str(item_id))
        raw = r.get(key)
        if not raw:
            return None
        current = json.loads(raw)
        if current.get('eliminado', False):
            return None
        updates = self.normalize_patch(payload, current)
        if not updates:
            raise ValidationError('No se enviaron campos válidos para actualizar.')
        current.update(updates)
        current['actualizado_en'] = _now_iso()
        r.set(key, json.dumps(current, ensure_ascii=False))
        return self._serialize(current)

    def soft_delete_item(self, item_id: str) -> dict | None:
        r = self._client()
        key = self._item_key(str(item_id))
        raw = r.get(key)
        if not raw:
            return None
        current = json.loads(raw)
        if current.get('eliminado', False):
            return None
        now = _now_iso()
        current['eliminado'] = True
        current['fecha_eliminacion'] = now
        current['actualizado_en'] = now
        r.set(key, json.dumps(current, ensure_ascii=False))
        return self._serialize(current)


class PromocionRedisRepository(RedisKeyValueRepository):
    namespace = 'promociones'

    def normalize_create(self, payload: dict) -> dict:
        codigo = str(payload.get('codigo', '')).strip().upper()
        titulo = str(payload.get('titulo', '')).strip()
        if not codigo:
            raise ValidationError('El campo "codigo" es obligatorio.')
        if not titulo:
            raise ValidationError('El campo "titulo" es obligatorio.')
        if 'descuento_porcentaje' not in payload:
            raise ValidationError('El campo "descuento_porcentaje" es obligatorio.')
        try:
            descuento = float(payload['descuento_porcentaje'])
        except (TypeError, ValueError):
            raise ValidationError('El campo "descuento_porcentaje" debe ser numérico.')
        if not 0 <= descuento <= 100:
            raise ValidationError('El descuento debe estar entre 0 y 100.')
        try:
            usos = int(payload.get('usos_restantes', 100))
        except (TypeError, ValueError):
            raise ValidationError('El campo "usos_restantes" debe ser entero.')
        if usos < 0:
            raise ValidationError('Los usos restantes no pueden ser negativos.')

        return {
            'codigo': codigo,
            'titulo': titulo,
            'descuento_porcentaje': round(descuento, 2),
            'aplica_a': str(payload.get('aplica_a', 'Todos los postres')).strip() or 'Todos los postres',
            'vigente_hasta': str(payload.get('vigente_hasta', '')).strip(),
            'usos_restantes': usos,
        }

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        updates = {}
        if 'codigo' in payload:
            codigo = str(payload['codigo']).strip().upper()
            if not codigo:
                raise ValidationError('El campo "codigo" no puede estar vacío.')
            updates['codigo'] = codigo
        if 'titulo' in payload:
            titulo = str(payload['titulo']).strip()
            if not titulo:
                raise ValidationError('El campo "titulo" no puede estar vacío.')
            updates['titulo'] = titulo
        if 'descuento_porcentaje' in payload:
            try:
                descuento = float(payload['descuento_porcentaje'])
            except (TypeError, ValueError):
                raise ValidationError('El campo "descuento_porcentaje" debe ser numérico.')
            if not 0 <= descuento <= 100:
                raise ValidationError('El descuento debe estar entre 0 y 100.')
            updates['descuento_porcentaje'] = round(descuento, 2)
        if 'aplica_a' in payload:
            updates['aplica_a'] = str(payload['aplica_a']).strip()
        if 'vigente_hasta' in payload:
            updates['vigente_hasta'] = str(payload['vigente_hasta']).strip()
        if 'usos_restantes' in payload:
            try:
                usos = int(payload['usos_restantes'])
            except (TypeError, ValueError):
                raise ValidationError('El campo "usos_restantes" debe ser entero.')
            if usos < 0:
                raise ValidationError('Los usos restantes no pueden ser negativos.')
            updates['usos_restantes'] = usos
        return updates


class CarritoRedisRepository(RedisKeyValueRepository):
    namespace = 'carritos'

    def _normalize_items(self, items) -> list[dict]:
        if items is None:
            return []
        if not isinstance(items, list):
            raise ValidationError('El campo "items" debe ser una lista de objetos.')
        normalized = []
        for idx, entry in enumerate(items):
            if not isinstance(entry, dict):
                raise ValidationError(f'El elemento {idx} de "items" debe ser un objeto JSON.')
            producto = str(entry.get('producto', '')).strip()
            if not producto:
                raise ValidationError(f'El elemento {idx} de "items" requiere "producto".')
            try:
                cantidad = int(entry.get('cantidad', 1))
                precio = float(entry.get('precio_unitario', 0))
            except (TypeError, ValueError):
                raise ValidationError(f'Cantidad y precio_unitario inválidos en item {idx}.')
            if cantidad <= 0 or precio < 0:
                raise ValidationError(f'Cantidad debe ser > 0 y precio_unitario >= 0 en item {idx}.')
            normalized.append({
                'producto': producto,
                'cantidad': cantidad,
                'precio_unitario': round(precio, 2),
                'subtotal': round(cantidad * precio, 2),
            })
        return normalized

    def _calc_total(self, items: list[dict]) -> float:
        return round(sum(i['subtotal'] for i in items), 2)

    def normalize_create(self, payload: dict) -> dict:
        cliente = str(payload.get('cliente', '')).strip()
        if not cliente:
            raise ValidationError('El campo "cliente" es obligatorio.')
        items = self._normalize_items(payload.get('items', []))
        return {
            'cliente': cliente,
            'items': items,
            'total_estimado': self._calc_total(items),
            'codigo_promocion': str(payload.get('codigo_promocion', '')).strip().upper(),
            'notas': str(payload.get('notas', '')).strip(),
            'estado': str(payload.get('estado', 'activo')).strip() or 'activo',
        }

    def normalize_patch(self, payload: dict, current: dict) -> dict:
        updates = {}
        if 'cliente' in payload:
            cliente = str(payload['cliente']).strip()
            if not cliente:
                raise ValidationError('El campo "cliente" no puede estar vacío.')
            updates['cliente'] = cliente
        if 'items' in payload:
            items = self._normalize_items(payload['items'])
            updates['items'] = items
            updates['total_estimado'] = self._calc_total(items)
        if 'codigo_promocion' in payload:
            updates['codigo_promocion'] = str(payload['codigo_promocion']).strip().upper()
        if 'notas' in payload:
            updates['notas'] = str(payload['notas']).strip()
        if 'estado' in payload:
            updates['estado'] = str(payload['estado']).strip()
        return updates


postres_repo = PostreMongoRepository()
resenas_repo = ResenaMongoRepository()
promociones_repo = PromocionRedisRepository()
carritos_repo = CarritoRedisRepository()
