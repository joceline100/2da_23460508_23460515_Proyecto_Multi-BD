import json
from django.test import Client, TestCase, override_settings
from acceso.db_clients import get_mongo_client, get_redis_client
from acceso.models import Inventario, Proveedor, Venta


@override_settings(MONGO_DB='dulce_pecado_test', REDIS_DB=15)
class MultiDatabaseWebServiceTests(TestCase):
    """Pruebas de integración para los 7 recursos en PostgreSQL, MongoDB y Redis."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        get_mongo_client.cache_clear()
        get_redis_client.cache_clear()

    def setUp(self):
        self.client = Client()
        get_mongo_client().drop_database('dulce_pecado_test')
        get_redis_client().flushdb()

    @classmethod
    def tearDownClass(cls):
        get_mongo_client().drop_database('dulce_pecado_test')
        get_redis_client().flushdb()
        get_mongo_client.cache_clear()
        get_redis_client.cache_clear()
        super().tearDownClass()

    def _assert_crud_and_soft_delete(self, base_url, create_payload, patch_payload, check_field, check_patched_value):
        # 1. POST (crear)
        res_create = self.client.post(
            base_url,
            data=json.dumps(create_payload),
            content_type='application/json',
        )
        self.assertEqual(res_create.status_code, 201, res_create.content)
        created = res_create.json()['datos']
        item_id = created['id']
        self.assertFalse(created['eliminado'])

        # 2. GET lista y detalle
        res_list = self.client.get(base_url)
        self.assertEqual(res_list.status_code, 200)
        self.assertTrue(any(str(i['id']) == str(item_id) for i in res_list.json()['datos']))

        detail_url = f'{base_url}{item_id}/'
        res_detail = self.client.get(detail_url)
        self.assertEqual(res_detail.status_code, 200)
        self.assertEqual(str(res_detail.json()['datos']['id']), str(item_id))

        # 3. PATCH (actualización parcial)
        res_patch = self.client.patch(
            detail_url,
            data=json.dumps(patch_payload),
            content_type='application/json',
        )
        self.assertEqual(res_patch.status_code, 200, res_patch.content)
        patched = res_patch.json()['datos']
        self.assertEqual(patched[check_field], check_patched_value)

        # 4. DELETE (borrado lógico)
        res_delete = self.client.delete(detail_url)
        self.assertEqual(res_delete.status_code, 200, res_delete.content)
        deleted_body = res_delete.json()
        self.assertTrue(deleted_body['eliminado'])
        self.assertTrue(deleted_body['datos']['eliminado'])
        self.assertIsNotNone(deleted_body['datos']['fecha_eliminacion'])

        # 5. Verificar que desaparece de GET normal pero permanece en BD con incluir_eliminados=true
        res_after_detail = self.client.get(detail_url)
        self.assertEqual(res_after_detail.status_code, 404)

        res_after_list = self.client.get(base_url)
        self.assertFalse(any(str(i['id']) == str(item_id) for i in res_after_list.json()['datos']))

        res_audit = self.client.get(f'{base_url}?incluir_eliminados=true')
        self.assertEqual(res_audit.status_code, 200)
        audit_match = [i for i in res_audit.json()['datos'] if str(i['id']) == str(item_id)]
        self.assertEqual(len(audit_match), 1)
        self.assertTrue(audit_match[0]['eliminado'])
        return item_id

    def test_health_and_api_index(self):
        res_idx = self.client.get('/api/')
        self.assertEqual(res_idx.status_code, 200)
        self.assertGreaterEqual(len(res_idx.json()['endpoints']), 7)

        res_health = self.client.get('/api/health/')
        self.assertEqual(res_health.status_code, 200, res_health.content)
        motores = res_health.json()['motores']
        self.assertTrue(motores['relacional_postgresql']['conectado'])
        self.assertTrue(motores['nosql_mongodb']['conectado'])
        self.assertTrue(motores['clave_valor_redis']['conectado'])

    def test_recurso_proveedores_postgresql(self):
        item_id = self._assert_crud_and_soft_delete(
            '/api/proveedores/',
            {'nombre': 'Harinas Selectas', 'producto': 'Harina 000', 'telefono': '5511112222', 'correo': 'h@selectas.mx'},
            {'telefono': '5599998888'},
            'telefono',
            '5599998888',
        )
        self.assertTrue(Proveedor.objects.filter(id=item_id, eliminado=True).exists())

    def test_recurso_inventario_postgresql(self):
        prov = Proveedor.objects.create(nombre='Azúcares del Sur', producto='Azúcar glass')
        item_id = self._assert_crud_and_soft_delete(
            '/api/inventario/',
            {'producto': 'Azúcar glass', 'proveedor_id': prov.id, 'area': 'Almacén', 'cantidad': 15, 'unidad': 'kg'},
            {'cantidad': 22},
            'cantidad',
            22,
        )
        self.assertTrue(Inventario.objects.filter(id=item_id, eliminado=True).exists())

    def test_recurso_ventas_postgresql(self):
        item_id = self._assert_crud_and_soft_delete(
            '/api/ventas/',
            {'nombre_cliente': 'Elena Ruiz', 'producto': 'Brownies', 'cantidad': 3, 'precio': 55.0},
            {'estado': 'entregado'},
            'estado',
            'entregado',
        )
        self.assertTrue(Venta.objects.filter(id=item_id, eliminado=True).exists())

    def test_recurso_postres_mongodb(self):
        self._assert_crud_and_soft_delete(
            '/api/postres/',
            {'nombre': 'Tiramisú Clásico', 'categoria': 'Fríos', 'precio': 240.0, 'ingredientes': ['Mascarpone', 'Café']},
            {'precio': 260.0},
            'precio',
            260.0,
        )

    def test_recurso_resenas_mongodb(self):
        self._assert_crud_and_soft_delete(
            '/api/resenas/',
            {'cliente': 'Pedro', 'postre_nombre': 'Tiramisú Clásico', 'calificacion': 4, 'comentario': 'Muy bueno'},
            {'calificacion': 5},
            'calificacion',
            5,
        )

    def test_recurso_promociones_redis(self):
        self._assert_crud_and_soft_delete(
            '/api/promociones/',
            {'codigo': 'NAVIDAD15', 'titulo': 'Descuento navideño', 'descuento_porcentaje': 15, 'usos_restantes': 30},
            {'descuento_porcentaje': 25},
            'descuento_porcentaje',
            25.0,
        )

    def test_recurso_carritos_redis(self):
        self._assert_crud_and_soft_delete(
            '/api/carritos/',
            {'cliente': 'Lucía', 'items': [{'producto': 'Gelatina', 'cantidad': 2, 'precio_unitario': 50.0}]},
            {'notas': 'Sin azúcar extra'},
            'notas',
            'Sin azúcar extra',
        )
