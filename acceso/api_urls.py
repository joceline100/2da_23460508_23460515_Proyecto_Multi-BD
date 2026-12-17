from django.urls import re_path
from . import api_views

urlpatterns = [
    re_path(r'^$', api_views.api_index, name='api_index'),
    re_path(r'^health/?$', api_views.api_health, name='api_health'),

    # Motor Relacional (PostgreSQL)
    re_path(r'^proveedores/?$', api_views.proveedores_collection, name='api_proveedores_list'),
    re_path(r'^proveedores/(?P<id>\d+)/?$', api_views.proveedores_detail, name='api_proveedores_detail'),
    re_path(r'^inventario/?$', api_views.inventario_collection, name='api_inventario_list'),
    re_path(r'^inventario/(?P<id>\d+)/?$', api_views.inventario_detail, name='api_inventario_detail'),
    re_path(r'^ventas/?$', api_views.ventas_collection, name='api_ventas_list'),
    re_path(r'^ventas/(?P<id>\d+)/?$', api_views.ventas_detail, name='api_ventas_detail'),

    # Motor NoSQL Documental (MongoDB)
    re_path(r'^postres/?$', api_views.postres_collection, name='api_postres_list'),
    re_path(r'^postres/(?P<id>[0-9a-fA-F]+)/?$', api_views.postres_detail, name='api_postres_detail'),
    re_path(r'^resenas/?$', api_views.resenas_collection, name='api_resenas_list'),
    re_path(r'^resenas/(?P<id>[0-9a-fA-F]+)/?$', api_views.resenas_detail, name='api_resenas_detail'),

    # Motor Clave-Valor (Redis)
    re_path(r'^promociones/?$', api_views.promociones_collection, name='api_promociones_list'),
    re_path(r'^promociones/(?P<id>[^/]+)/?$', api_views.promociones_detail, name='api_promociones_detail'),
    re_path(r'^carritos/?$', api_views.carritos_collection, name='api_carritos_list'),
    re_path(r'^carritos/(?P<id>[^/]+)/?$', api_views.carritos_detail, name='api_carritos_detail'),
]
