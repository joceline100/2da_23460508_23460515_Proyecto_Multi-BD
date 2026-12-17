from django.urls import path
from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('api-docs/', views.api_docs, name='api_docs'),
    path('trabajador/', views.trabajador_panel, name='trabajador_panel'),
    path('cliente/', views.cliente_inicio, name='cliente_inicio'),
    path('guardar/', views.guardar_venta, name='guardar_venta'),
    path('pedido/', views.hacer_pedido, name='pedido'),
    path('mis_pedidos/', views.mis_pedidos, name='mis_pedidos'),
    path('proveedores/', views.proveedores, name='proveedores'),
    path('inventario/', views.inventario, name='inventario'),
    path('postres/', views.postres, name='postres'),
    path('eliminar_proveedor/<int:id>/', views.eliminar_proveedor, name='eliminar_proveedor'),
    path('eliminar_inventario/<int:id>/', views.eliminar_inventario, name='eliminar_inventario'),
]
