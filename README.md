# Dulce Pecado — Web Service Multibase de Datos

Aplicación web y **Web Service RESTful** para la repostería **Dulce Pecado**, construida con **Django 4.2** y conectada simultáneamente a **tres motores de base de datos**:

1. **Relacional:** PostgreSQL 16 (ORM de Django)
2. **NoSQL Documental:** MongoDB 7 (`pymongo`)
3. **Clave-Valor:** Redis 7 (`redis-py`)

Todos los recursos implementan los métodos **GET**, **POST**, **PATCH** y **DELETE** con **borrado lógico** (`eliminado = true` y `fecha_eliminacion`), sin eliminar físicamente los registros de ninguna base de datos.

---

## Arquitectura y Recursos (7 recursos en 3 motores)

| # | Recurso | Endpoint Base | Motor | Tipo | Métodos |
|---|---------|---------------|-------|------|---------|
| 1 | Proveedores | `/api/proveedores/` | PostgreSQL | Relacional | `GET`, `POST`, `PATCH`, `DELETE` |
| 2 | Inventario | `/api/inventario/` | PostgreSQL | Relacional | `GET`, `POST`, `PATCH`, `DELETE` |
| 3 | Ventas | `/api/ventas/` | PostgreSQL | Relacional | `GET`, `POST`, `PATCH`, `DELETE` |
| 4 | Postres | `/api/postres/` | MongoDB | NoSQL Documental | `GET`, `POST`, `PATCH`, `DELETE` |
| 5 | Reseñas | `/api/resenas/` | MongoDB | NoSQL Documental | `GET`, `POST`, `PATCH`, `DELETE` |
| 6 | Promociones | `/api/promociones/` | Redis | Clave-Valor | `GET`, `POST`, `PATCH`, `DELETE` |
| 7 | Carritos | `/api/carritos/` | Redis | Clave-Valor | `GET`, `POST`, `PATCH`, `DELETE` |

Endpoints de diagnóstico y documentación:
- `GET /api/` — Catálogo general del Web Service.
- `GET /api/health/` — Verificación en vivo de conexión con PostgreSQL, MongoDB y Redis.
- `GET /api-docs/` — Explorador y probador interactivo en el navegador.

### Funcionamiento del Borrado Lógico

- Al enviar `DELETE /api/<recurso>/<id>/`, el registro **no se elimina físicamente**: se actualiza `eliminado = true` y se guarda `fecha_eliminacion`.
- Las consultas normales `GET /api/<recurso>/` filtran y devuelven únicamente los registros activos (`eliminado = false`).
- Para auditar y comprobar que los registros siguen almacenados tras un `DELETE`, agrega `?incluir_eliminados=true` a cualquier petición `GET`.

---

## Requisitos Previos

- **Python 3.10+** (probado en Python 3.14)
- **Docker Desktop** (para levantar PostgreSQL, MongoDB y Redis)
- **Git**

---

## Instalación y Ejecución

### 1. Clonar el repositorio

```bash
git clone <URL_DE_TU_REPOSITORIO>
cd DulcePecado
```

### 2. Crear archivo de variables de entorno

Copia `.env.example` a `.env`:

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**Linux / macOS:**
```bash
cp .env.example .env
```

> Nota: Por defecto se usan los puertos `5433` (PostgreSQL), `27018` (MongoDB) y `6380` (Redis) para evitar conflictos con instalaciones locales previas. Puedes ajustarlos en `.env`.

### 3. Levantar los tres motores de base de datos con Docker

```bash
docker compose up -d
```

Verifica que los 3 contenedores estén activos:

```bash
docker compose ps
```

### 4. Crear entorno virtual e instalar dependencias de Python

**Windows (PowerShell):**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Linux / macOS:**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 5. Aplicar migraciones y cargar datos iniciales

```bash
python manage.py migrate
python manage.py seed_multidb
```

### 6. Ejecutar el servidor

```bash
python manage.py runserver 8001
```

Abre en tu navegador:
- Inicio de la aplicación: `http://127.0.0.1:8001/`
- Probador interactivo de la API: `http://127.0.0.1:8001/api-docs/`
- Estado de las 3 bases de datos: `http://127.0.0.1:8001/api/health/`

---

## Pruebas Automatizadas

Ejecuta la suite de pruebas que valida `GET`, `POST`, `PATCH` y `DELETE` (borrado lógico) en los 7 recursos y los 3 motores:

```bash
python manage.py test acceso -v 2
```

---

## Ejemplos rápidos con cURL

```bash
# Crear un postre en MongoDB (POST)
curl -X POST http://127.0.0.1:8001/api/postres/ ^
  -H "Content-Type: application/json" ^
  -d "{\"nombre\":\"Pay de Limón\",\"categoria\":\"Pays\",\"precio\":210}"

# Listar postres activos (GET)
curl http://127.0.0.1:8001/api/postres/

# Actualizar parcialmente en MongoDB (PATCH)
curl -X PATCH http://127.0.0.1:8001/api/postres/<ID>/ ^
  -H "Content-Type: application/json" ^
  -d "{\"precio\":230}"

# Borrado lógico (DELETE)
curl -X DELETE http://127.0.0.1:8001/api/postres/<ID>/

# Confirmar que sigue existiendo marcado como eliminado
curl "http://127.0.0.1:8001/api/postres/?incluir_eliminados=true"
```

---

## Flujo de Trabajo en Git para el Equipo

Para que el historial del repositorio refleje los commits de todos los integrantes del equipo:

1. Cada integrante configura su identidad local antes de hacer commits:
   ```bash
   git config user.name "Nombre Apellido"
   git config user.email "correo@ejemplo.com"
   ```
2. Cada integrante clona el repositorio y trabaja en su propia rama:
   ```bash
   git checkout -b feature/nombre-integrante
   ```
3. Realiza cambios, guarda y sube su rama:
   ```bash
   git add .
   git commit -m "Descripción clara del cambio"
   git push -u origin feature/nombre-integrante
   ```
4. En GitHub se abre un **Pull Request** hacia `main` y se hace merge sin squash (para conservar los commits individuales de cada integrante).
