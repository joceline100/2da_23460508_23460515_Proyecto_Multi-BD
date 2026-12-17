from datetime import date, time
from django.shortcuts import get_object_or_404, redirect, render
from .models import Inventario, Proveedor, Venta


def _parse_optional_date(raw_val):
    if not raw_val:
        return None
    try:
        return date.fromisoformat(raw_val)
    except ValueError:
        return None


def _parse_optional_time(raw_val):
    if not raw_val:
        return None
    try:
        return time.fromisoformat(raw_val)
    except ValueError:
        return None


def inicio(request):
    return render(request, 'inicio.html')


def api_docs(request):
    return render(request, 'api_docs.html')


def cliente_inicio(request):
    return render(request, 'cliente.html')


def trabajador_panel(request):
    ventas = Venta.objects.filter(eliminado=False).order_by('-id')
    return render(request, 'trabajador.html', {'ventas': ventas})


def guardar_venta(request):
    if request.method == 'POST':
        fecha_raw = request.POST.get('fecha_de_entrega') or request.POST.get('fecha de Entrega')
        hora_raw = request.POST.get('hora_de_entrega') or request.POST.get('hora de entrega')
        Venta.objects.create(
            nombre_cliente=request.POST['nombre_cliente'],
            producto=request.POST['producto'],
            cantidad=int(request.POST['cantidad']),
            precio=float(request.POST.get('precio') or 0),
            fecha_entrega=_parse_optional_date(fecha_raw),
            hora_entrega=_parse_optional_time(hora_raw),
        )
        return redirect('postres')
    return redirect('trabajador_panel')


def hacer_pedido(request):
    if request.method == 'POST':
        nombre = request.POST['nombre_cliente']
        Venta.objects.create(
            nombre_cliente=nombre,
            producto=request.POST['producto'],
            cantidad=int(request.POST['cantidad']),
            precio=float(request.POST.get('precio') or 0),
            fecha_entrega=_parse_optional_date(request.POST.get('fecha_de_entrega')),
            hora_entrega=_parse_optional_time(request.POST.get('hora_de_entrega')),
        )
        return redirect(f'/mis_pedidos/?nombre={nombre}')
    return render(request, 'pedido.html')


def mis_pedidos(request):
    nombre = request.GET.get('nombre')
    if not nombre:
        return render(request, 'mis_pedidos.html', {'pedidos': []})
    pedidos = Venta.objects.filter(nombre_cliente__iexact=nombre, eliminado=False).order_by('-id')
    return render(request, 'mis_pedidos.html', {'pedidos': pedidos})


def postres(request):
    ventas = Venta.objects.filter(eliminado=False).order_by('-id')
    return render(request, 'postres.html', {'ventas': ventas})


def proveedores(request):
    if request.method == 'POST':
        Proveedor.objects.create(
            nombre=request.POST['nombre'],
            producto=request.POST.get('producto', ''),
            telefono=request.POST.get('telefono', ''),
            correo=request.POST.get('correo', ''),
        )
        return redirect('proveedores')
    proveedores_qs = Proveedor.objects.filter(eliminado=False).order_by('-id')
    return render(request, 'proveedores.html', {'proveedores': proveedores_qs})


def eliminar_proveedor(request, id):
    proveedor = get_object_or_404(Proveedor, id=id, eliminado=False)
    proveedor.soft_delete()
    return redirect('proveedores')


def inventario(request):
    proveedores_qs = Proveedor.objects.filter(eliminado=False).order_by('nombre')
    inventario_qs = Inventario.objects.select_related('proveedor').filter(eliminado=False).order_by('-id')

    if request.method == 'POST':
        producto = request.POST['producto']
        proveedor_id = request.POST['proveedor']
        area = request.POST['area']
        cantidad = int(request.POST['cantidad'])
        proveedor = get_object_or_404(Proveedor, id=proveedor_id, eliminado=False)
        Inventario.objects.create(
            producto=producto,
            proveedor=proveedor,
            area=area,
            cantidad=cantidad,
        )
        return redirect('inventario')

    return render(request, 'inventario.html', {
        'proveedores': proveedores_qs,
        'inventario': inventario_qs,
    })


def eliminar_inventario(request, id):
    item = get_object_or_404(Inventario, id=id, eliminado=False)
    item.soft_delete()
    return redirect('inventario')
