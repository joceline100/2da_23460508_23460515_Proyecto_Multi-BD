import json
from datetime import date, time
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from pymongo.errors import PyMongoError
from redis.exceptions import RedisError

from .db_clients import check_databases_health
from .models import Inventario, Proveedor, Venta
from .repositories import (
    ValidationError,
    carritos_repo,
    postres_repo,
    promociones_repo,
    resenas_repo,
)


def _json_body(request) -> dict:
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode('utf-8'))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ValidationError('El cuerpo de la petición debe ser JSON válido.')
    if not isinstance(data, dict):
        raise ValidationError('El JSON debe ser un objeto clave-valor.')
    return data


def _include_deleted(request) -> bool:
    val = request.GET.get('incluir_eliminados', '').strip().lower()
    return val in ('1', 'true', 'yes', 'si', 'sí')


def _parse_int(value, field_name: str, min_value: int | None = None) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f'El campo "{field_name}" debe ser un número entero.')
    if min_value is not None and parsed < min_value:
        raise ValidationError(f'El campo "{field_name}" debe ser mayor o igual a {min_value}.')
    return parsed


def _parse_float(value, field_name: str, min_value: float | None = None) -> float:
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f'El campo "{field_name}" debe ser numérico.')
    if min_value is not None and parsed < min_value:
        raise ValidationError(f'El campo "{field_name}" debe ser mayor o igual a {min_value}.')
    return parsed


def _parse_date(value, field_name: str):
    if value in (None, ''):
        return None
    try:
        return date.fromisoformat(str(value).strip())
    except ValueError:
        raise ValidationError(f'El campo "{field_name}" debe tener formato YYYY-MM-DD.')


def _parse_time(value, field_name: str):
    if value in (None, ''):
        return None
    try:
        return time.fromisoformat(str(value).strip())
    except ValueError:
        raise ValidationError(f'El campo "{field_name}" debe tener formato HH:MM o HH:MM:SS.')


def _method_not_allowed(allowed: list[str]) -> JsonResponse:
    response = JsonResponse(
        {'error': 'Método HTTP no permitido.', 'metodos_permitidos': allowed},
        status=405,
    )
    response['Allow'] = ', '.join(allowed)
    return response


def api_index(request):
    if request.method != 'GET':
        return _method_not_allowed(['GET'])
    return JsonResponse({
        'servicio': 'Dulce Pecado - Web Service Multibase de Datos',
        'version': '1.0.0',
        'borrado_logico': 'Todos los DELETE marcan eliminado=true y registran fecha_eliminacion sin borrar físicamente.',
        'motores': {
            'relacional': 'PostgreSQL',
            'nosql_documental': 'MongoDB',
            'clave_valor': 'Redis',
        },
        'endpoints': {
            'health': '/api/health/',
            'proveedores': {'ruta': '/api/proveedores/', 'motor': 'PostgreSQL', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'inventario': {'ruta': '/api/inventario/', 'motor': 'PostgreSQL', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'ventas': {'ruta': '/api/ventas/', 'motor': 'PostgreSQL', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'postres': {'ruta': '/api/postres/', 'motor': 'MongoDB', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'resenas': {'ruta': '/api/resenas/', 'motor': 'MongoDB', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'promociones': {'ruta': '/api/promociones/', 'motor': 'Redis', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
            'carritos': {'ruta': '/api/carritos/', 'motor': 'Redis', 'metodos': ['GET', 'POST', 'PATCH', 'DELETE']},
        },
    })


def api_health(request):
    if request.method != 'GET':
        return _method_not_allowed(['GET'])
    engines = check_databases_health()
    all_ok = all(item.get('conectado') for item in engines.values())
    return JsonResponse(
        {'estado': 'saludable' if all_ok else 'degradado', 'motores': engines},
        status=200 if all_ok else 503,
    )


# ---------------------------------------------------------------------------
# Recursos Relacionales (PostgreSQL)
# ---------------------------------------------------------------------------

def _handle_django_collection(request, model_cls, create_fn, order_by='-id'):
    if request.method == 'GET':
        qs = model_cls.objects.all() if _include_deleted(request) else model_cls.objects.filter(eliminado=False)
        items = [obj.to_dict() for obj in qs.order_by(order_by)]
        return JsonResponse({'total': len(items), 'datos': items})

    if request.method == 'POST':
        try:
            payload = _json_body(request)
            obj = create_fn(payload)
            return JsonResponse({'mensaje': 'Registro creado correctamente.', 'datos': obj.to_dict()}, status=201)
        except ValidationError as exc:
            return JsonResponse({'error': str(exc)}, status=400)

    return _method_not_allowed(['GET', 'POST'])


def _handle_django_detail(request, model_cls, item_id: int, patch_fn):
    if request.method == 'GET':
        qs = model_cls.objects.all() if _include_deleted(request) else model_cls.objects.filter(eliminado=False)
        obj = qs.filter(id=item_id).first()
        if not obj:
            return JsonResponse({'error': 'Registro no encontrado.'}, status=404)
        return JsonResponse({'datos': obj.to_dict()})

    if request.method == 'PATCH':
        obj = model_cls.objects.filter(id=item_id, eliminado=False).first()
        if not obj:
            return JsonResponse({'error': 'Registro no encontrado o eliminado.'}, status=404)
        try:
            payload = _json_body(request)
            updated = patch_fn(obj, payload)
            return JsonResponse({'mensaje': 'Registro actualizado correctamente.', 'datos': updated.to_dict()})
        except ValidationError as exc:
            return JsonResponse({'error': str(exc)}, status=400)

    if request.method == 'DELETE':
        obj = model_cls.objects.filter(id=item_id, eliminado=False).first()
        if not obj:
            return JsonResponse({'error': 'Registro no encontrado o ya eliminado.'}, status=404)
        obj.soft_delete()
        return JsonResponse({
            'mensaje': 'Registro marcado como eliminado (borrado lógico).',
            'eliminado': True,
            'datos': obj.to_dict(),
        })

    return _method_not_allowed(['GET', 'PATCH', 'DELETE'])


def _create_proveedor(payload: dict) -> Proveedor:
    nombre = str(payload.get('nombre', '')).strip()
    if not nombre:
        raise ValidationError('El campo "nombre" es obligatorio.')
    return Proveedor.objects.create(
        nombre=nombre,
        producto=str(payload.get('producto', '')).strip(),
        telefono=str(payload.get('telefono', '')).strip(),
        correo=str(payload.get('correo', '')).strip(),
    )


def _patch_proveedor(obj: Proveedor, payload: dict) -> Proveedor:
    changed = []
    if 'nombre' in payload:
        nombre = str(payload['nombre']).strip()
        if not nombre:
            raise ValidationError('El campo "nombre" no puede estar vacío.')
        obj.nombre = nombre
        changed.append('nombre')
    for field in ('producto', 'telefono', 'correo'):
        if field in payload:
            setattr(obj, field, str(payload[field]).strip())
            changed.append(field)
    if not changed:
        raise ValidationError('No se enviaron campos válidos para actualizar.')
    changed.append('actualizado_en')
    obj.save(update_fields=changed)
    return obj


def _create_inventario(payload: dict) -> Inventario:
    producto = str(payload.get('producto', '')).strip()
    area = str(payload.get('area', '')).strip()
    if not producto:
        raise ValidationError('El campo "producto" es obligatorio.')
    if not area:
        raise ValidationError('El campo "area" es obligatorio.')
    if 'proveedor_id' not in payload:
        raise ValidationError('El campo "proveedor_id" es obligatorio.')
    if 'cantidad' not in payload:
        raise ValidationError('El campo "cantidad" es obligatorio.')

    proveedor_id = _parse_int(payload['proveedor_id'], 'proveedor_id', min_value=1)
    proveedor = Proveedor.objects.filter(id=proveedor_id, eliminado=False).first()
    if not proveedor:
        raise ValidationError(f'No existe un proveedor activo con id={proveedor_id}.')
    cantidad = _parse_int(payload['cantidad'], 'cantidad', min_value=0)
    unidad = str(payload.get('unidad', 'unidades')).strip() or 'unidades'

    return Inventario.objects.create(
        producto=producto,
        proveedor=proveedor,
        area=area,
        cantidad=cantidad,
        unidad=unidad,
    )


def _patch_inventario(obj: Inventario, payload: dict) -> Inventario:
    changed = []
    if 'producto' in payload:
        producto = str(payload['producto']).strip()
        if not producto:
            raise ValidationError('El campo "producto" no puede estar vacío.')
        obj.producto = producto
        changed.append('producto')
    if 'area' in payload:
        area = str(payload['area']).strip()
        if not area:
            raise ValidationError('El campo "area" no puede estar vacío.')
        obj.area = area
        changed.append('area')
    if 'unidad' in payload:
        obj.unidad = str(payload['unidad']).strip() or 'unidades'
        changed.append('unidad')
    if 'cantidad' in payload:
        obj.cantidad = _parse_int(payload['cantidad'], 'cantidad', min_value=0)
        changed.append('cantidad')
    if 'proveedor_id' in payload:
        proveedor_id = _parse_int(payload['proveedor_id'], 'proveedor_id', min_value=1)
        proveedor = Proveedor.objects.filter(id=proveedor_id, eliminado=False).first()
        if not proveedor:
            raise ValidationError(f'No existe un proveedor activo con id={proveedor_id}.')
        obj.proveedor = proveedor
        changed.append('proveedor')
    if not changed:
        raise ValidationError('No se enviaron campos válidos para actualizar.')
    changed.append('actualizado_en')
    obj.save(update_fields=changed)
    return obj


def _create_venta(payload: dict) -> Venta:
    nombre_cliente = str(payload.get('nombre_cliente', '')).strip()
    producto = str(payload.get('producto', '')).strip()
    if not nombre_cliente:
        raise ValidationError('El campo "nombre_cliente" es obligatorio.')
    if not producto:
        raise ValidationError('El campo "producto" es obligatorio.')
    if 'cantidad' not in payload:
        raise ValidationError('El campo "cantidad" es obligatorio.')
    if 'precio' not in payload:
        raise ValidationError('El campo "precio" es obligatorio.')

    cantidad = _parse_int(payload['cantidad'], 'cantidad', min_value=1)
    precio = _parse_float(payload['precio'], 'precio', min_value=0)
    fecha_entrega = _parse_date(payload.get('fecha_entrega'), 'fecha_entrega')
    hora_entrega = _parse_time(payload.get('hora_entrega'), 'hora_entrega')
    estado = str(payload.get('estado', 'pendiente')).strip() or 'pendiente'

    return Venta.objects.create(
        nombre_cliente=nombre_cliente,
        producto=producto,
        cantidad=cantidad,
        precio=round(precio, 2),
        fecha_entrega=fecha_entrega,
        hora_entrega=hora_entrega,
        estado=estado,
    )


def _patch_venta(obj: Venta, payload: dict) -> Venta:
    changed = []
    if 'nombre_cliente' in payload:
        nombre = str(payload['nombre_cliente']).strip()
        if not nombre:
            raise ValidationError('El campo "nombre_cliente" no puede estar vacío.')
        obj.nombre_cliente = nombre
        changed.append('nombre_cliente')
    if 'producto' in payload:
        prod = str(payload['producto']).strip()
        if not prod:
            raise ValidationError('El campo "producto" no puede estar vacío.')
        obj.producto = prod
        changed.append('producto')
    if 'cantidad' in payload:
        obj.cantidad = _parse_int(payload['cantidad'], 'cantidad', min_value=1)
        changed.append('cantidad')
    if 'precio' in payload:
        obj.precio = round(_parse_float(payload['precio'], 'precio', min_value=0), 2)
        changed.append('precio')
    if 'fecha_entrega' in payload:
        obj.fecha_entrega = _parse_date(payload['fecha_entrega'], 'fecha_entrega')
        changed.append('fecha_entrega')
    if 'hora_entrega' in payload:
        obj.hora_entrega = _parse_time(payload['hora_entrega'], 'hora_entrega')
        changed.append('hora_entrega')
    if 'estado' in payload:
        obj.estado = str(payload['estado']).strip() or 'pendiente'
        changed.append('estado')
    if not changed:
        raise ValidationError('No se enviaron campos válidos para actualizar.')
    changed.append('actualizado_en')
    obj.save(update_fields=changed)
    return obj


@csrf_exempt
def proveedores_collection(request):
    return _handle_django_collection(request, Proveedor, _create_proveedor)


@csrf_exempt
def proveedores_detail(request, id: int):
    return _handle_django_detail(request, Proveedor, id, _patch_proveedor)


@csrf_exempt
def inventario_collection(request):
    if request.method == 'GET':
        qs = (
            Inventario.objects.select_related('proveedor').all()
            if _include_deleted(request)
            else Inventario.objects.select_related('proveedor').filter(eliminado=False)
        )
        items = [obj.to_dict() for obj in qs.order_by('-id')]
        return JsonResponse({'total': len(items), 'datos': items})
    return _handle_django_collection(request, Inventario, _create_inventario)


@csrf_exempt
def inventario_detail(request, id: int):
    return _handle_django_detail(request, Inventario, id, _patch_inventario)


@csrf_exempt
def ventas_collection(request):
    return _handle_django_collection(request, Venta, _create_venta)


@csrf_exempt
def ventas_detail(request, id: int):
    return _handle_django_detail(request, Venta, id, _patch_venta)


# ---------------------------------------------------------------------------
# Recursos NoSQL (MongoDB) y Clave-Valor (Redis)
# ---------------------------------------------------------------------------

def _handle_repo_collection(request, repo):
    try:
        if request.method == 'GET':
            items = repo.list_items(include_deleted=_include_deleted(request))
            return JsonResponse({'total': len(items), 'datos': items})

        if request.method == 'POST':
            payload = _json_body(request)
            item = repo.create_item(payload)
            return JsonResponse({'mensaje': 'Registro creado correctamente.', 'datos': item}, status=201)

        return _method_not_allowed(['GET', 'POST'])
    except ValidationError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except (PyMongoError, RedisError) as exc:
        return JsonResponse({'error': f'Error de conexión con {repo.motor_name}: {exc}'}, status=503)


def _handle_repo_detail(request, repo, item_id: str):
    try:
        if request.method == 'GET':
            item = repo.get_item(item_id, include_deleted=_include_deleted(request))
            if not item:
                return JsonResponse({'error': 'Registro no encontrado.'}, status=404)
            return JsonResponse({'datos': item})

        if request.method == 'PATCH':
            payload = _json_body(request)
            updated = repo.update_item(item_id, payload)
            if not updated:
                return JsonResponse({'error': 'Registro no encontrado o eliminado.'}, status=404)
            return JsonResponse({'mensaje': 'Registro actualizado correctamente.', 'datos': updated})

        if request.method == 'DELETE':
            deleted = repo.soft_delete_item(item_id)
            if not deleted:
                return JsonResponse({'error': 'Registro no encontrado o ya eliminado.'}, status=404)
            return JsonResponse({
                'mensaje': 'Registro marcado como eliminado (borrado lógico).',
                'eliminado': True,
                'datos': deleted,
            })

        return _method_not_allowed(['GET', 'PATCH', 'DELETE'])
    except ValidationError as exc:
        return JsonResponse({'error': str(exc)}, status=400)
    except (PyMongoError, RedisError) as exc:
        return JsonResponse({'error': f'Error de conexión con {repo.motor_name}: {exc}'}, status=503)


@csrf_exempt
def postres_collection(request):
    return _handle_repo_collection(request, postres_repo)


@csrf_exempt
def postres_detail(request, id: str):
    return _handle_repo_detail(request, postres_repo, id)


@csrf_exempt
def resenas_collection(request):
    return _handle_repo_collection(request, resenas_repo)


@csrf_exempt
def resenas_detail(request, id: str):
    return _handle_repo_detail(request, resenas_repo, id)


@csrf_exempt
def promociones_collection(request):
    return _handle_repo_collection(request, promociones_repo)


@csrf_exempt
def promociones_detail(request, id: str):
    return _handle_repo_detail(request, promociones_repo, id)


@csrf_exempt
def carritos_collection(request):
    return _handle_repo_collection(request, carritos_repo)


@csrf_exempt
def carritos_detail(request, id: str):
    return _handle_repo_detail(request, carritos_repo, id)
