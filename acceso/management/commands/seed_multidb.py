from django.core.management.base import BaseCommand
from acceso.models import Inventario, Proveedor, Venta
from acceso.repositories import (
    carritos_repo,
    postres_repo,
    promociones_repo,
    resenas_repo,
)


class Command(BaseCommand):
    help = 'Carga datos iniciales de ejemplo en PostgreSQL, MongoDB y Redis.'

    def handle(self, *args, **options):
        # 1. PostgreSQL (Relacional)
        if not Proveedor.objects.filter(eliminado=False).exists():
            p1 = Proveedor.objects.create(
                nombre='Chocolates Finos MX',
                producto='Cacao amargo 70%',
                telefono='5512345678',
                correo='ventas@chocolatesmx.com',
            )
            p2 = Proveedor.objects.create(
                nombre='Lácteos Santa Clara',
                producto='Queso crema y mantequilla',
                telefono='5587654321',
                correo='pedidos@lacteossantaclara.com',
            )
            Inventario.objects.create(
                producto='Cacao amargo 70%',
                proveedor=p1,
                area='Almacén',
                cantidad=30,
                unidad='kg',
            )
            Inventario.objects.create(
                producto='Queso crema artesanal',
                proveedor=p2,
                area='Refrigeración',
                cantidad=45,
                unidad='piezas',
            )
            Venta.objects.create(
                nombre_cliente='María Fernanda',
                producto='Pastel de chocolate',
                cantidad=1,
                precio=380.0,
                estado='entregado',
            )
            self.stdout.write(self.style.SUCCESS('PostgreSQL: datos iniciales creados.'))
        else:
            self.stdout.write('PostgreSQL: ya contiene registros activos.')

        # 2. MongoDB (NoSQL Documental)
        if not postres_repo.list_items():
            postre = postres_repo.create_item({
                'nombre': 'Cheesecake de Frutos Rojos',
                'categoria': 'Cheesecakes',
                'precio': 295.0,
                'descripcion': 'Base de galleta artesanal con queso crema y coulis de frutos rojos.',
                'ingredientes': ['Queso crema', 'Frambuesa', 'Zarzamora', 'Mantequilla'],
                'etiquetas': ['frio', 'favorito'],
                'disponible': True,
            })
            postres_repo.create_item({
                'nombre': 'Pastel Tres Leches Chocolate',
                'categoria': 'Pasteles',
                'precio': 380.0,
                'descripcion': 'Bizcocho esponjoso bañado en tres leches de cacao.',
                'ingredientes': ['Cacao 70%', 'Leche condensada', 'Crema', 'Huevo'],
                'etiquetas': ['clasico', 'chocolate'],
                'disponible': True,
            })
            if not resenas_repo.list_items():
                resenas_repo.create_item({
                    'cliente': 'Carlos Mendoza',
                    'postre_id': postre['id'],
                    'postre_nombre': postre['nombre'],
                    'calificacion': 5,
                    'comentario': 'Textura suave y nada empalagoso.',
                    'etiquetas': ['recomendado'],
                })
            self.stdout.write(self.style.SUCCESS('MongoDB: colecciones postres y resenas pobladas.'))
        else:
            self.stdout.write('MongoDB: ya contiene registros activos.')

        # 3. Redis (Clave-Valor)
        if not promociones_repo.list_items():
            promociones_repo.create_item({
                'codigo': 'DULCE20',
                'titulo': '20% de descuento en pasteles',
                'descuento_porcentaje': 20,
                'aplica_a': 'Pasteles',
                'vigente_hasta': '2026-12-31',
                'usos_restantes': 100,
            })
            self.stdout.write(self.style.SUCCESS('Redis: promociones pobladas.'))
        else:
            self.stdout.write('Redis (promociones): ya contiene registros activos.')

        if not carritos_repo.list_items():
            carritos_repo.create_item({
                'cliente': 'Laura Jiménez',
                'items': [
                    {'producto': 'Cheesecake de Frutos Rojos', 'cantidad': 1, 'precio_unitario': 295.0},
                    {'producto': 'Cupcakes vainilla', 'cantidad': 4, 'precio_unitario': 40.0},
                ],
                'codigo_promocion': 'DULCE20',
                'notas': 'Entregar con vela de cumpleaños',
            })
            self.stdout.write(self.style.SUCCESS('Redis: carritos poblados.'))
        else:
            self.stdout.write('Redis (carritos): ya contiene registros activos.')
