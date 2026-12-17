from django.db import models
from django.utils import timezone


class SoftDeleteModel(models.Model):
    """Modelo base abstracto con campos de auditoría y borrado lógico."""

    eliminado = models.BooleanField(default=False, db_index=True)
    fecha_eliminacion = models.DateTimeField(null=True, blank=True)
    creado_en = models.DateTimeField(default=timezone.now)
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

    def soft_delete(self):
        """Marca el registro como eliminado sin borrarlo físicamente."""
        self.eliminado = True
        self.fecha_eliminacion = timezone.now()
        self.save(update_fields=['eliminado', 'fecha_eliminacion', 'actualizado_en'])


class Proveedor(SoftDeleteModel):
    nombre = models.CharField(max_length=100)
    producto = models.CharField(max_length=120, default='')
    telefono = models.CharField(max_length=25, default='')
    correo = models.EmailField(blank=True, default='')

    def __str__(self):
        return self.nombre

    def to_dict(self):
        return {
            'id': self.id,
            'nombre': self.nombre,
            'producto': self.producto,
            'telefono': self.telefono,
            'correo': self.correo,
            'eliminado': self.eliminado,
            'fecha_eliminacion': self.fecha_eliminacion.isoformat() if self.fecha_eliminacion else None,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None,
            'actualizado_en': self.actualizado_en.isoformat() if self.actualizado_en else None,
            'motor': 'PostgreSQL',
        }


class Inventario(SoftDeleteModel):
    producto = models.CharField(max_length=100)
    proveedor = models.ForeignKey(
        Proveedor,
        on_delete=models.PROTECT,
        related_name='inventarios',
    )
    area = models.CharField(max_length=100)
    cantidad = models.IntegerField()
    unidad = models.CharField(max_length=30, default='unidades')

    def __str__(self):
        return f'{self.producto} ({self.cantidad} {self.unidad})'

    def to_dict(self):
        return {
            'id': self.id,
            'producto': self.producto,
            'proveedor_id': self.proveedor_id,
            'proveedor_nombre': self.proveedor.nombre if self.proveedor_id else None,
            'area': self.area,
            'cantidad': self.cantidad,
            'unidad': self.unidad,
            'eliminado': self.eliminado,
            'fecha_eliminacion': self.fecha_eliminacion.isoformat() if self.fecha_eliminacion else None,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None,
            'actualizado_en': self.actualizado_en.isoformat() if self.actualizado_en else None,
            'motor': 'PostgreSQL',
        }


class Venta(SoftDeleteModel):
    nombre_cliente = models.CharField(max_length=100)
    producto = models.CharField(max_length=100)
    cantidad = models.IntegerField()
    precio = models.FloatField()
    fecha_entrega = models.DateField(null=True, blank=True)
    hora_entrega = models.TimeField(null=True, blank=True)
    estado = models.CharField(max_length=30, default='pendiente')
    fecha = models.DateTimeField(auto_now_add=True)

    def total(self):
        return round(self.cantidad * self.precio, 2)

    @property
    def fechaEntrega(self):
        return self.fecha_entrega

    @property
    def horaEntrega(self):
        return self.hora_entrega

    @property
    def entrega(self):
        return self.fecha_entrega

    @property
    def horario(self):
        return self.hora_entrega

    def __str__(self):
        return f'{self.nombre_cliente} - {self.producto}'

    def to_dict(self):
        return {
            'id': self.id,
            'nombre_cliente': self.nombre_cliente,
            'producto': self.producto,
            'cantidad': self.cantidad,
            'precio': self.precio,
            'total': self.total(),
            'fecha_entrega': self.fecha_entrega.isoformat() if self.fecha_entrega else None,
            'hora_entrega': self.hora_entrega.isoformat() if self.hora_entrega else None,
            'estado': self.estado,
            'fecha': self.fecha.isoformat() if self.fecha else None,
            'eliminado': self.eliminado,
            'fecha_eliminacion': self.fecha_eliminacion.isoformat() if self.fecha_eliminacion else None,
            'creado_en': self.creado_en.isoformat() if self.creado_en else None,
            'actualizado_en': self.actualizado_en.isoformat() if self.actualizado_en else None,
            'motor': 'PostgreSQL',
        }
