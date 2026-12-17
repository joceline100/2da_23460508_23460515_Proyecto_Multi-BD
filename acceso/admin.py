from django.contrib import admin
from .models import Inventario, Proveedor, Venta


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre', 'producto', 'telefono', 'correo', 'eliminado')
    list_filter = ('eliminado',)
    search_fields = ('nombre', 'producto')


@admin.register(Inventario)
class InventarioAdmin(admin.ModelAdmin):
    list_display = ('id', 'producto', 'proveedor', 'area', 'cantidad', 'unidad', 'eliminado')
    list_filter = ('eliminado', 'area')
    search_fields = ('producto',)


@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre_cliente', 'producto', 'cantidad', 'precio', 'estado', 'eliminado')
    list_filter = ('eliminado', 'estado')
    search_fields = ('nombre_cliente', 'producto')
