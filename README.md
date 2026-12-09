# Big Bite — Informe Técnico de Integración Frontend-Backend y Matriz de Trazabilidad

**Evaluación de la Unidad 3 · Integración Frontend-Backend y Validación Basada en Evidencias**

| Campo | Detalle |
|---|---|
| **Caso de Negocio** | Restaurante **"Big Bite"** — Plataforma Web de Pedidos, Pagos en Línea, Despacho, Reseñas y Gestión Operativa |
| **Equipo de Desarrollo** | **Benjamin Briones** · **Pablo Contreras** |
| **Repositorio / Versión** | `waaaos-dwm-unab-8479-pr` (rama de integración Unidad 3 — Dic 2026) |
| **Frontend** | PHP 8+, HTML5, Bootstrap 5.3.8, JavaScript ES6+ (`index.php`, `productos.php`, `servicios.php`, `resenas.php`, `contacto.php`, `header.php`, `footer.php`, `app.js`) |
| **Backend & Gateways** | Python 3.13 + FastAPI + SQLAlchemy (`api_gateway.py`, `clients_service.py`, `inventory_service.py`, `orders_service.py`, `payment_service.py`) · Node.js 22 + Apollo Server Express (`graphql_gateway.js`) |
| **Persistencia & Despliegue** | SQLite aislado por microservicio (`clients.db`, `inventory.db`, `orders.db`) · Docker Compose (`docker-compose.yml`, `startdocker.bat`) |

> **Alcance de la validación:** Este informe documenta de extremo a extremo la integración entre la interfaz web responsiva de Big Bite y sus microservicios privados protegidos tras el API Gateway y el GraphQL Gateway. Cada afirmación se vincula mediante la cadena verificable:  
> **`Requisito (Rxx) → Criterio de Aceptación (CAxx) → Prueba (Pxx) → Ejecución (RUNxx) → Evidencia (Exx) → Conclusión`**.

---

## Tabla de Contenidos

1. [Guía Rápida de Despliegue, Ejecución y Restauración](#1-guía-rápida-de-despliegue-ejecución-y-restauración)
2. [Etapa 1 — Línea Base, Arquitectura y Alcance](#2-etapa-1--línea-base-arquitectura-y-alcance)
3. [Etapa 2 — Criterios de Aceptación y Protocolos de Prueba](#3-etapa-2--criterios-de-aceptación-y-protocolos-de-prueba)
4. [Etapa 3 — Estrategia de Integración Incremental y Bitácora](#4-etapa-3--estrategia-de-integración-incremental-y-bitácora)
5. [Etapa 4 — Ejecución de Pruebas y Registro de Evidencias Trazables](#5-etapa-4--ejecución-de-pruebas-y-registro-de-evidencias-trazables)
6. [Etapa 5 — Registro de Incidencias, Correcciones y Regresión](#6-etapa-5--registro-de-incidencias-correcciones-y-regresión)
7. [Etapa 6 — Consolidación de Resultados, Indicadores y Conclusiones](#7-etapa-6--consolidación-de-resultados-indicadores-y-conclusiones)
8. [Etapa 7 — Matriz de Trazabilidad Completa y Guía de Defensa](#8-etapa-7--matriz-de-trazabilidad-completa-y-guía-de-defensa)

---

## 1. Guía Rápida de Despliegue, Ejecución y Restauración

### 1.1 Requisitos del Entorno
* **Docker Desktop** con soporte para `docker compose` (para levantar el stack completo de 6 contenedores).
* **Servidor Web PHP** (ej. XAMPP / Apache en `http://localhost`) apuntando a la carpeta `frontend/`.
* **Python 3.13+** con `pytest` y `httpx` instalados (`pip install -r backend/requirements.txt`) para ejecutar la suite de validación automatizada.

### 1.2 Configuración sin Secretos Expuestos
Copiar la plantilla `backend/.env.example` hacia `backend/.env` (archivo excluido del control de versiones) y completar los valores secretos:

```env
CLIENTS_DATABASE_URL=sqlite:///./clients.db
INVENTORY_DATABASE_URL=sqlite:///./inventory.db
ORDERS_DATABASE_URL=sqlite:///./orders.db
CLIENTS_URL=http://localhost:8001/api/clients
INVENTORY_URL=http://localhost:8002/api/inventory
ORDERS_URL=http://localhost:8003/api/orders
PAYMENTS_URL=http://localhost:8004/api/payments
GATEWAY_URL=http://localhost:8000/api
SECRET_KEY=<clave_jwt_hs256_aleatoria>
INTERNAL_API_SECRET=<secreto_gateway_a_microservicios>
PAYMENTS_SECRET=<secreto_payments_orders>
INVENTORY_SECRET=<secreto_orders_inventory>
MP_ACCESS_TOKEN=<token_sandbox_mercado_pago>
REEMBOLSO_SIMULADO=true
RESERVA_MINUTOS=5
STAFF_EMAIL=staff@bigbite.test
STAFF_PASSWORD=<clave_staff_segura>
```

### 1.3 Inicio del Stack y Ejecución de Pruebas
1. **Levantar microservicios y Gateways con Docker Compose:**
   ```bash
   docker compose --env-file backend/.env up --build -d
   docker compose --env-file backend/.env ps
   ```
   *(En Windows también puede ejecutarse directamente `startdocker.bat`).*
2. **Ejecutar la suite automatizada de pruebas (`pytest`):**
   ```bash
   cd backend
   python -m pytest tests -v -W ignore
   ```
3. **Cuentas de prueba por rol:**
   * **Visitante:** Navegación anónima sin token JWT.
   * **Cliente:** Creado dinámicamente mediante `POST /api/clients/register` (el servidor fuerza `rol="cliente"`).
   * **Staff:** Provisionado exclusivamente al arranque desde variables de entorno (`STAFF_EMAIL` / `STAFF_PASSWORD` en `clients_service.py`).

### 1.4 Procedimiento de Restauración del Estado Inicial
Para limpiar bases de datos de prueba y reiniciar el catálogo semilla (`backend/seed.py`) desde cero:
```bash
docker compose --env-file backend/.env down -v
docker compose --env-file backend/.env up --build -d
```
El contenedor `inventory` ejecuta automáticamente `python seed.py` al iniciar, poblando los 11 productos del catálogo con 30 unidades iniciales cada uno (excepto *Mayo Ajo Casera* con 2 unidades para pruebas reproducibles de quiebre de stock).

---

## 2. Etapa 1 — Línea Base, Arquitectura y Alcance

### 2.1 Evolución desde la Unidad 2 y Limitaciones Iniciales
En la **Unidad 2**, Big Bite contaba con los microservicios aislados en FastAPI (`clients`, `inventory`, `orders`, `payments`), un API Gateway inicial y el frontend PHP con datos estáticos en el menú. Para la **Unidad 3**, se completó la integración real de extremo a extremo incorporando:
* Propagación de identificador de correlación `X-Request-ID` desde el frontend (`app.js`) pasando por `api_gateway.py` y `graphql_gateway.js` hasta los microservicios privados.
* Libreta de domicilios persistente por cliente (`direcciones` en `clients.db`, límite de 5 direcciones) y despacho a domicilio con flujo de estados controlado por rol `staff` (`preparando → en_camino → entregado`).
* Flujo completo de reembolsos en dos etapas: solicitud del cliente (`POST /api/orders/pedidos/{id}/reembolso`) y resolución por staff (`PUT /api/orders/admin/pedidos/{id}/reembolso`) con devolución simulada en `payment_service.py` (`REEMBOLSO_SIMULADO=true`) y restitución atómica de stock en `inventory_service.py`.
* Sistema de reseñas verificadas (`resenas.php` + `POST/GET /api/orders/resenas`) restringido a pedidos pagados propios, sin exponer correos electrónicos en la vista pública.
* Vista de auditoría de pedidos para staff mediante **GraphQL Gateway** (`resumen_pedido`), combinando datos de `orders`, `clients` e `inventory`.

**Limitaciones y brechas declaradas:**
* **Reservas de mesa (`servicios.php` / `modalReserva`):** Se gestionan en el almacenamiento local del navegador (`localStorage` bajo `bb_reservas`) y no contra un microservicio de reservas.
* **Notificaciones por correo electrónico:** No existe servicio SMTP/mensajería; los cambios de estado se reflejan al consultar *Mis pedidos* o el *Panel de staff*.
* **Catálogo en `index.php` y `productos.php`:** Los botones de agregar producto usan atributos `data-nombre`/`data-precio` en HTML para el carrito local, mientras que la **autoridad real de precios y stock** reside en `inventory_service.py` y es validada obligatoriamente en el servidor al ejecutar `POST /api/orders/pedidos` (cualquier precio manipulado en el cliente es ignorado).
* **Reembolsos con Mercado Pago Sandbox (`REEMBOLSO_SIMULADO=true`):** El checkout y la verificación de pago (`GET /v1/payments/{id}`) operan contra la API real de Mercado Pago Sandbox; sin embargo, el endpoint de devoluciones (`POST /v1/payments/{id}/refunds`) devuelve HTTP `401` en cuentas sandbox por exigir credenciales productivas (`live credentials`), por lo que `payment_service.py` utiliza el modo `REEMBOLSO_SIMULADO=true` declarado explícitamente.

### 2.2 Arquitectura y Fronteras de Confianza

```
[ Navegador Web (PHP / Bootstrap / app.js) ]
       │
       ├── REST + JWT + X-Request-ID ──────► [ API Gateway (:8000) ]  (Público)
       │                                           │
       │                                           ├─► (1) Valida JWT en Clients (:8001/verify)
       │                                           ├─► (2) Bloquea rutas internas (/pagar, /reservas, /reembolsos)
       │                                           ├─► (3) Inyecta x-internal-secret + x-user-verified + x-user-rol
       │                                           │
       │         ┌─────────────────────────────────┼─────────────────┬──────────────────┐
       │         ▼                                 ▼                 ▼                  ▼
       │  [ Clients (:8001) ]             [ Inventory (:8002) ] [ Orders (:8003) ] [ Payments (:8004) ]
       │     (clients.db)                    (inventory.db)       (orders.db)      (Mercado Pago API)
       │                                           ▲                 │   ▲                  │
       │                                           └── x-inventory ──┘   └── x-payments ────┘
       │                                                -secret               -secret
       │
       └── GraphQL + JWT + X-Request-ID ───► [ GraphQL Gateway (:4000) ] (Agregación Staff)
                                                   │
                                                   └── Consulta vía API Gateway (:8000)
                                                       (orders + clients + inventory)
```

**Clasificación de dependencias:**
* **Componentes propios reales:** `api_gateway`, `clients_service`, `inventory_service`, `orders_service`, `payment_service`, `graphql_gateway` y frontend PHP/JS.
* **Dependencia externa en entorno Sandbox:** API de Mercado Pago (`https://api.mercadopago.com`) para preferencias Checkout Pro (`/checkout/preferences`), consulta de estado (`/v1/payments/{id}`) y búsqueda por referencia (`/v1/payments/search`).
* **Doble / simulación declarada:** Devolución monetaria de reembolso (`REEMBOLSO_SIMULADO=true` en `payment_service.py`), que valida el contrato interno `POST /api/payments/reembolsos` sin invocar la API productiva de refunds de Mercado Pago.

### 2.3 Decisión sobre Componentes Condicionales: Analítica y gRPC
* **Analítica:** **No aplica como servicio independiente.** El volumen operativo de Big Bite (3 sucursales locales) no requiere pipelines OLAP ni procesamiento masivo. Las consultas operativas del staff se resuelven en tiempo real mediante `GET /api/orders/admin/pedidos` y la agregación GraphQL `resumen_pedido`.
* **gRPC:** **No aplica.** La comunicación inter-servicios (`gateway → servicios`, `orders → inventory`, `orders → payments`) intercambia payloads JSON pequeños (< 2 KB) mediante HTTP/REST con validación estricta en Pydantic v2 (`httpx`) y cabeceras de secreto por tramo (`x-internal-secret`, `x-inventory-secret`, `x-payments-secret`), sin requerimientos de streaming bidireccional ni telemetría continua.

### 2.4 Inventario de Flujos del Sistema (`F01`–`F14`)

| ID Flujo | Req. | Objetivo del Usuario | Rol | Pantalla / Origen | Servicios y Protocolo | Datos Afectados | Criticidad y Justificación | Estado Inicial (U2) | Responsable | Dependencia Externa | CA Asociado |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **F01** | `R01` | Consultar catálogo y disponibilidad de stock | Visitante / Cliente / Staff | `index.php`, `productos.php`, `modalStaff` | `Gateway → Inventory` (`GET /api/inventory/productos`) | `productos`, `stock` (lectura) | **Media:** Permite conocer precios y stock disponible antes de comprar. | Parcial (catálogo estático en PHP) | P. Contreras | Ninguna | `CA01` |
| **F02** | `R02` | Registrar nueva cuenta de cliente y domicilio principal | Visitante | `footer.php` (`#modalLogin` → `#tabRegistro`) | `Gateway → Clients` (`POST /api/clients/register`) | `clientes`, `direcciones` (inserción) | **Alta:** Crea identidad y credenciales con hash `bcrypt` y rol forzado a `cliente`. | Implementado sin domicilio | B. Briones | Ninguna | `CA02` |
| **F03** | `R03` | Iniciar sesión y validar identidad JWT en rutas protegidas | Cliente / Staff | `footer.php` (`#modalLogin` → `#tabLogin`) | `Gateway → Clients` (`POST /login`, `GET /verify`, `GET /me`) | `clientes` (lectura), `localStorage` | **Crítica:** Controla autenticación y separación de privilegios `cliente` vs `staff`. | Implementado (sin rol `staff`) | B. Briones | Ninguna | `CA03` |
| **F04** | `R04` | Armar carrito y confirmar pedido (retiro o domicilio) con reserva atómica | Cliente | `footer.php` (`#carritoPanel`) | `Gateway → Orders → Inventory` (`POST /api/orders/pedidos`) | `pedidos`, `pedido_items`, `stock`, `reservas` | **Crítica:** Calcula precios en servidor y descuenta stock atómicamente evitando sobreventa. | Implementado (solo retiro, sin plazo) | B. Briones | Ninguna | `CA04` |
| **F05** | `R05` | Pagar pedido mediante Mercado Pago Checkout Pro y confirmar pago | Cliente | `#carritoPanel` / `#modalMisPedidos` → MP | `Gateway → Payments → MP API → Orders` (`POST /crear-preferencia`, `POST /confirmar`, `PUT /pagar`) | `pedidos` (`pagado`), `pagos`, `estado_entrega` (`preparando`) | **Crítica:** Valida monto, moneda CLP y referencia externa antes de marcar pagado. | Implementado (sin expiración) | B. Briones | Mercado Pago Sandbox (Real) | `CA05` |
| **F06** | `R06` | Sincronizar pagos aprobados al abrir historial de pedidos | Cliente | `footer.php` (`#modalMisPedidos`) | `Gateway → Orders` (`GET /mis-pedidos`) + `Payments` (`POST /sincronizar`) | `pedidos`, `pagos` | **Alta:** Recupera confirmación si el usuario cerró la pestaña de MP antes del redirect. | Nuevo en U3 | B. Briones | Mercado Pago Sandbox (Real) | `CA06` |
| **F07** | `R07` | Anular pedido pendiente o expirarlo automáticamente tras 5 minutos | Cliente / Cron | `#carritoPanel`, `#modalMisPedidos`, `barrido_periodico` | `Gateway → Orders → Inventory` (`PUT /anular`, `POST /reservas/{id}/liberar`) | `pedidos` (`anulado`), `anulaciones`, `reservas`, `stock` | **Alta:** Libera stock retenido por pedidos impagos tras `RESERVA_MINUTOS=5`. | Parcial (anulación manual) | B. Briones | Ninguna | `CA07` |
| **F08** | `R08` | Gestionar libreta de domicilios (listar, agregar hasta 5, eliminar) | Cliente | `footer.php` (`#carritoPanel` → `#datos-domicilio`) | `Gateway → Clients` (`GET/POST/DELETE /api/clients/direcciones`) | `direcciones` (máx. 5 por correo) | **Media:** Evita reingreso de datos y garantiza aislamiento entre cuentas. | Nuevo en U3 | P. Contreras | Ninguna | `CA08` |
| **F09** | `R09` | Solicitar reembolso de un pedido pagado no entregado | Cliente | `footer.php` (`#modalMisPedidos`) | `Gateway → Orders` (`POST /api/orders/pedidos/{id}/reembolso`) | `reembolsos` (`pendiente`) | **Alta:** Inicia flujo de devolución controlado sin permitir auto-aprobación del cliente. | Nuevo en U3 | P. Contreras | Ninguna | `CA09` |
| **F10** | `R10` | Aprobar o rechazar solicitud de reembolso desde panel de staff | Staff | `footer.php` (`#modalStaff`) | `Gateway → Orders → Payments` (`PUT /admin/pedidos/{id}/reembolso`, `POST /reembolsos`) + `Inventory` (`POST /liberar`) | `reembolsos`, `pedidos` (`reembolsado`), `anulaciones`, `stock` | **Crítica:** Ejecuta devolución simulada, anula pedido y restituye inventario. | Nuevo en U3 | B. Briones | MP Refunds (Simulado) | `CA10` |
| **F11** | `R11` | Avanzar estado de entrega del pedido (`preparando → en_camino → entregado`) | Staff | `footer.php` (`#modalStaff`) | `Gateway → Orders` (`PUT /api/orders/admin/pedidos/{id}/estado`) | `pedidos.estado_entrega` | **Alta:** Asegura transiciones válidas por tipo de entrega y bloquea avance si hay reembolso pendiente. | Nuevo en U3 | P. Contreras | Ninguna | `CA11` |
| **F12** | `R12` | Publicar reseña de pedido pagado y listar reseñas públicas | Visitante / Cliente | `resenas.php`, `#modalMisPedidos` | `Gateway → Orders` (`POST /api/orders/resenas`, `GET /api/orders/resenas`) | `resenas` (1 por pedido) | **Media:** Garantiza opiniones verificadas de compradores reales sin filtrar correos. | Nuevo en U3 | P. Contreras | Ninguna | `CA12` |
| **F13** | `R13` | Consultar resumen agregado de pedido para auditoría staff | Staff | `footer.php` (`#modalStaff` → botón *Detalle*) | `GraphQL Gateway (:4000) → Gateway (:8000) → Orders + Clients + Inventory` (`query resumen_pedido`) | Consulta combinada (sin escritura) | **Alta:** Agrega datos de 3 subsistemas con degradación controlada y límite de 3 alias. | Nuevo en U3 | B. Briones | Ninguna | `CA13` |
| **F14** | `R14` | Bloquear acceso directo a rutas internas y orígenes CORS no autorizados | Atacante / Externo | Peticiones directas HTTP a `:8000` o puertos `:8001–:8004` | `API Gateway` + dependencias `validar_origen_gateway` / `solo_orders` / `solo_staff` | Ninguno (rechazo `401/403/404`) | **Crítica:** Protege fronteras de confianza e impide suplantación de cabeceras internas. | Básico en U2 | B. Briones | Ninguna | `CA14` |

### 2.5 Recorridos Críticos Seleccionados para Validación Profunda
Se seleccionaron **4 recorridos críticos** (superando el mínimo de 3 requeridos) que cubren lectura, cambio persistente de estado, acceso protegido y la participación coordinada de `clients`, `inventory`, `orders`, `payments` y `graphql`:
1. **`F04` — Creación de pedido y reserva atómica de inventario:** Valida cálculo de precios en servidor, descuento condicional de stock y rollback completo ante stock insuficiente.
2. **`F05` — Checkout y confirmación de pago con Mercado Pago:** Valida generación de preferencia, verificación de estado `approved`, coincidencia de monto CLP / `external_reference` e idempotencia ante reintentos.
3. **`F09` + `F10` — Ciclo completo de reembolso (Solicitud Cliente → Aprobación Staff):** Valida separación de roles, bloqueo de avance de entrega mientras existe solicitud pendiente, devolución simulada en `payments` y restitución de stock en `inventory`.
4. **`F13` + `F14` — Seguridad de fronteras y agregación GraphQL:** Valida bloqueo de rutas internas en el Gateway, propagación de `X-Request-ID`, agregación multi-servicio en GraphQL y límite anti-abuso de 3 consultas por petición.

---

## 3. Etapa 2 — Criterios de Aceptación y Protocolos de Prueba

### 3.1 Criterios de Aceptación Observables (`CA01`–`CA14`)

* **`CA01` (`F01`):** `GET /api/inventory/productos` responde `200` sin requerir sesión, retornando `id`, `nombre`, `precio` y `stock` actualizados desde `inventory.db`.
* **`CA02` (`F02`):** `POST /api/clients/register` crea el registro en `clientes` con `password_hash` en formato `bcrypt` y `rol="cliente"` (ignorando cualquier campo `rol` enviado en el payload), y crea el domicilio `"Principal"` en `direcciones` si se incluyen datos de contacto válidos.
* **`CA03` (`F03`):** `POST /api/clients/login` emite un JWT `HS256` con expiración de 2 horas (`sub`, `nombre`, `rol`, `exp`); `GET /api/clients/verify` rechaza tokens expirados o alterados con `401`; `GET /api/clients/me` retorna perfil sin `password_hash`.
* **`CA04` (`F04`):** `POST /api/orders/pedidos` ignora precios enviados por el cliente, calcula `total` desde `inventory.db`, reserva stock de forma atómica (`409` sin descuentos parciales si falta stock de algún ítem) y registra el pedido en `pendiente_pago` con plazo de 5 minutos.
* **`CA05` (`F05`):** `POST /api/payments/crear-preferencia` retorna `init_point`/`sandbox_init_point`; `POST /api/payments/confirmar` verifica en Mercado Pago que `status == "approved"`, `currency_id == "CLP"`, `transaction_amount == pedido.total` y `external_reference == pedido_id`, invocando `PUT /api/orders/pedidos/{id}/pagar` con `x-payments-secret` para pasar el pedido a `pagado` y `estado_entrega="preparando"`.
* **`CA06` (`F06`):** Al abrir *Mis pedidos*, si existen órdenes en `pendiente_pago`, `POST /api/payments/sincronizar` consulta `/v1/payments/search` y actualiza automáticamente a `pagado` cualquier orden con pago aprobado.
* **`CA07` (`F07`):** `PUT /api/orders/pedidos/{id}/anular` cambia un pedido `pendiente_pago` propio a `anulado` y libera stock una única vez; transcurridos `RESERVA_MINUTOS=5`, `expirar_vencidos` anula automáticamente pedidos impagos con motivo `"Tiempo de pago expirado"` y devuelve stock.
* **`CA08` (`F08`):** Un cliente autenticado puede listar, agregar (hasta un máximo de 5 sin duplicar `direccion` + `comuna`) y eliminar únicamente sus propios domicilios (`404` si intenta borrar el de otro usuario).
* **`CA09` (`F09`):** `POST /api/orders/pedidos/{id}/reembolso` crea una solicitud en estado `pendiente` solo si el pedido es propio, está `pagado` y no está `entregado` (`409` si ya existe una solicitud pendiente; permite reintentar tras un rechazo).
* **`CA10` (`F10`):** `PUT /api/orders/admin/pedidos/{id}/reembolso` (exclusivo para `rol="staff"`) exige `nota` de al menos 3 caracteres al rechazar (manteniendo el pedido `pagado` sin devolver dinero ni stock) y, al aprobar, ejecuta `POST /api/payments/reembolsos` (modo simulado), cambia el pedido a `reembolsado`, limpia `estado_entrega` y libera el stock en `inventory`.
* **`CA11` (`F11`):** `PUT /api/orders/admin/pedidos/{id}/estado` solo permite transiciones válidas (`preparando → en_camino → entregado` en domicilio; `preparando → entregado` en retiro), bloquea cambios si hay reembolso pendiente (`400`) y rechaza usuarios sin rol `staff` (`403`).
* **`CA12` (`F12`):** `POST /api/orders/resenas` permite una única reseña (`calificacion` 1–5) por pedido `pagado` propio (`409` duplicada, `422` calificación fuera de rango); `GET /api/orders/resenas` es público y expone `autor`, `calificacion`, `comentario` y `fecha`, sin incluir ningún `@` (correos ocultos).
* **`CA13` (`F13`):** `POST /graphql` con `resumen_pedido(pedido_id)` agrega datos de `orders`, `clients` e `inventory` propagando `X-Request-ID`, informa avisos parciales si un subsistema secundario falla y rechaza consultas con más de 3 alias `resumen_pedido`.
* **`CA14` (`F14`):** El API Gateway bloquea con `404` rutas privadas (`/pagar`, `/reservas`, `/reembolsos`, traversal `..` o `?` codificado), aplica CORS solo a `localhost`/`127.0.0.1` y los microservicios rechazan con `403` llamadas directas sin `x-internal-secret` o secretos inter-servicio.

### 3.2 Protocolos de Prueba (`P01`–`P16`)

Nota sobre métricas de rendimiento: En esta evaluación no se establecieron objetivos de carga o estrés concurrente; por consiguiente, el protocolo se centra en corrección funcional, seguridad, consistencia transaccional y responsividad de interfaz, sin formular conclusiones de rendimiento en producción.

| ID Prueba | Flujo / Req. / CA | Precondiciones | Procedimiento | Resultado Esperado | Verificación y Evidencia | Restauración |
|---|---|---|---|---|---|---|
| **P01** | `F01` / `R01` / `CA01` | `inventory_service` inicializado con `seed.py` (11 productos). | Ejecutar `GET /api/inventory/productos` vía Gateway y verificar renderizado en `productos.php`. | HTTP `200`, lista JSON con precios CLP y stock real (ej. *Mayo Ajo Casera* = 2). | Respuesta HTTP + tabla de inventario en `RUN01` (`E01`). | Solo lectura; no altera estado. |
| **P02** | `F02` / `R02` / `CA02` | Correo nuevo no registrado en `clients.db`. | Enviar `POST /api/clients/register` con datos de contacto e intento malicioso `"rol": "staff"`. Consultar `GET /api/clients/me` y `GET /api/clients/direcciones`. | Registro `200`, rol asignado = `"cliente"`, `password_hash` ausente en `/me` y domicilio `"Principal"` creado. | `test_login_valido_devuelve_token_y_rol_cliente`, `test_perfil_no_expone_el_hash` (`E01`). | Base temporal aislada por sesión `pytest`. |
| **P03** | `F03` / `R03` / `CA03` | Usuario cliente y cuenta `staff@test.cl` activos. | Probar login válido, clave incorrecta, token JWT expirado y lectura de pedido ajeno (`cliente-a` vs `otro`). | Login válido `200` con JWT; clave mala `401`; token expirado `401` ("expirado"); recurso ajeno `403`. | `test_staff_resenas_reembolso.py` + `test_otro_usuario_no_ve_el_pedido` (`E01`). | Base temporal aislada. |
| **P04** | `F04` / `R04` / `CA04` | Cliente autenticado; *Combo Clásico* ($8.900) con stock 30. | Enviar `POST /api/orders/pedidos` con 2 unidades y precio manipulado `"precio": 1, "total": 1`. | HTTP `200` con `total == 17800` calculado en servidor y stock descontado en 2 unidades. | `test_total_se_calcula_en_el_servidor` (`E01`, `E02`). | Anulación o base temporal. |
| **P05** | `F04` / `R04` / `CA04` | *Combo Clásico* (stock 30) y *Mayo Ajo Casera* (stock 2). | Enviar pedido multi-ítem con 1 *Combo Clásico* y 3 *Mayo Ajo Casera*. | HTTP `409` ("Sin stock suficiente") y rollback total: *Combo Clásico* conserva stock 30. | `test_sin_stock_se_rechaza_sin_descontar_nada` (`E01`). | Rollback automático en `inventory_service`. |
| **P06** | `F05` / `R05` / `CA05` | Pedido en `pendiente_pago` por $17.800. | Probar `PUT /pagar` sin `x-payments-secret`, con `monto: 1`, con `monto: 17800` y reintento idempotente con mismo `payment_id`. | Sin secreto `403`; monto incorrecto `400`; monto exacto `200` (`pagado`); reintento `200` con 1 solo registro en `pagos`. | `test_no_se_paga_sin_secreto_de_pagos`, `test_monto_incorrecto_se_rechaza`, `test_reintento_del_mismo_pago_no_duplica_efectos` (`E01`). | Base temporal aislada. |
| **P07** | `F05–F06` / `R05–R06` / `CA05–CA06` | Stack Docker activo + `MP_ACCESS_TOKEN` Sandbox configurado. | Crear pedido desde `#carritoPanel` en navegador, completar pago en Checkout Pro Sandbox y retornar a `index.php` / abrir *Mis pedidos*. | `verificarRetornoMercadoPago()` confirma pago (`POST /payments/confirmar`), alerta éxito y cambia badge a `PAGADO` / `PREPARANDO`. | Captura de red + logs correlacionados con `X-Request-ID` (`RUN03`, `E03`, `E04`). | `docker compose down -v` para reiniciar BD. |
| **P08** | `F07` / `R07` / `CA07` | Pedido `pendiente_pago` con 3 *Salsa BBQ* reservadas (`RESERVA_MINUTOS=5`). | Simular paso de 6 minutos (`creado_en - 6 min`) y consultar `GET /api/orders/mis-pedidos`; luego intentar pagar el pedido vencido. | Pedido pasa a `anulado` ("Tiempo de pago expirado"), stock de *Salsa BBQ* vuelve al valor inicial y `PUT /pagar` devuelve `400`. | `test_pedido_vencido_se_anula_y_devuelve_el_stock`, `test_no_se_puede_pagar_un_pedido_vencido` (`E01`). | Base temporal aislada. |
| **P09** | `F08` / `R08` / `CA08` | Cliente autenticado en `clients_service`. | Agregar domicilios repetidos, intentar agregar un 6° domicilio, e intentar borrar domicilio de otro cliente. | Duplicado no se repite; 6° domicilio devuelve `400`; borrado ajeno devuelve `404`. | `test_direcciones.py` (7 pruebas) (`E01`). | Base temporal aislada. |
| **P10** | `F09` / `R09` / `CA09` | Pedido `pagado` en estado `preparando` o `en_camino` de `r1@test.cl`. | Enviar `POST /api/orders/pedidos/{id}/reembolso` con motivo válido; repetir solicitud mientras está pendiente; intentar sobre pedido `entregado`. | Primera solicitud `200` (`pendiente`); duplicada `409`; sobre pedido `entregado` `400`. | `test_solicitud_reembolso.py` + `test_reembolso_se_puede_pedir_en_camino_pero_no_entregado` (`E01`). | Base temporal aislada. |
| **P11** | `F10` / `R10` / `CA10` | Pedido `pagado` con solicitud de reembolso `pendiente` y `REEMBOLSO_SIMULADO=true`. | Probar aprobación como cliente (`403`), rechazo sin nota (`422`), rechazo con nota (`200`), nueva solicitud del cliente y aprobación final por `staff`. | Cliente bloqueado (`403`); rechazo válido mantiene `pagado`; aprobación devuelve monto simulado, cambia pedido a `reembolsado` y repone stock. | `test_aprobar_anula_el_pedido_devuelve_dinero_y_stock`, `test_rechazar_exige_motivo_y_no_toca_pedido_dinero_ni_stock` (`E01`, `E05`). | Base temporal aislada. |
| **P12** | `F11` / `R11` / `CA11` | Pedidos pagados de tipo `domicilio` y `retiro`. | Probar salto `preparando → entregado` en domicilio (`400`), secuencia válida `preparando → en_camino → entregado` (`200`), y bloqueo cuando hay reembolso pendiente (`400`). | Solo transiciones válidas por tipo de entrega son aceptadas para rol `staff`. | `test_entrega.py` (15 pruebas) (`E01`). | Base temporal aislada. |
| **P13** | `F12` / `R12` / `CA12` | Pedido `pagado` propio y pedido `pendiente_pago`. | Publicar reseña en pedido impago (`400`), en pedido ajeno (`403`), con calificación `6` (`422`), válida (`200`), duplicada (`409`) y consultar `GET /api/orders/resenas`. | Solo 1 reseña válida por pedido pagado propio; listado público sin correos (`"@" not in str(datos)`). | `test_staff_resenas_reembolso.py` (3 pruebas de reseñas) (`E01`). | Base temporal aislada. |
| **P14** | `F13` / `R13` / `CA13` | Stack Docker activo (`:8000` y `:4000`) con pedido creado. | Ejecutar query GraphQL `resumen_pedido` con token válido y una consulta con 4 alias (`a, b, c, d`). | Query válida retorna pedido + cliente + stock actual con `avisos: []`; consulta con 4 alias retorna error `"Máximo 3 pedidos por consulta"`. | `test_graphql_agregacion_y_limite_de_alias` en `test_gateway_graphql.py` (`RUN01` / `RUN03`, `E06`). | Limpieza automática por UUID aleatorio. |
| **P15** | `F14` / `R14` / `CA14` | `api_gateway.py` cargado en `TestClient` y stack Docker activo. | Enviar peticiones a `/api/orders/pedidos/x/pagar`, `/api/payments/reembolsos`, `/api/inventory/reservas`, preflight CORS desde `sitio-ajeno.com` y cabecera `X-Request-ID`. | Rutas internas bloqueadas con `404`; origen ajeno bloqueado con `400`; `X-Request-ID` propagado en respuesta. | `test_gateway_bloqueos.py` (`E01`) + `test_gateway_graphql.py` (`E06`). | Sin efectos persistentes. |
| **P16** | `F01–F12` | Frontend PHP + stack Docker activo en navegador. | Ejecutar compra, consulta en *Mis pedidos* y revisión en *Panel de staff* en viewport escritorio (`1366×768`) y móvil emulado (`390×844`). | Offcanvas carrito, modales Bootstrap y tablas responsivas operan sin desbordes ni errores de consola. | Evidencia visual y de red (`RUN04`, `RUN05`, `E07`, `E08`). | `localStorage.clear()` y reinicio de sesión. |

---

## 4. Etapa 3 — Estrategia de Integración Incremental y Bitácora

La integración se ejecutó de forma incremental, verificando primero los contratos entre `app.js` y `api_gateway.py` antes de habilitar flujos transaccionales y vistas administrativas:

| Incremento | Fecha | Flujo(s) | Discrepancia de Contrato Detectada | Cambio Realizado | Prueba Asociada | Estado | Siguiente Acción |
|---|---|---|---|---|---|---|---|
| **INC01** | 2026-11-28 | `F01`, `F02`, `F03` | `app.js` esperaba `data.usuario` tras login y rutas relativas de imágenes en `header.php` fallaban al navegar entre subpáginas. | Se estandarizó `<base href="assets/">` en `header.php`, se alineó `clients_service.py` retornando `{usuario, rol, token}` y se eliminaron referencias a imágenes inexistentes (`sin_pedidos.png`, `tu_imagen.png`). | `P01`, `P02`, `P03` | Aprobado | Integrar creación de pedidos y pasarela de pago. |
| **INC02** | 2026-11-29 | `F04`, `F05`, `F07` | El carrito en `app.js` enviaba precios unitarios locales y no existía expiración automática para stock retenido en pedidos impagos. | `orders_service.py` ignora precios del cliente, consulta precios oficiales en `inventory_service.py` y ejecuta un `barrido_periodico` cada 30s anulando órdenes > `RESERVA_MINUTOS=5`. | `P04`, `P05`, `P06`, `P08` | Aprobado | Incorporar libreta de domicilios y seguimiento de entrega. |
| **INC03** | 2026-12-03 | `F08`, `F11` | Los pedidos solo soportaban retiro en local y carecían de seguimiento de preparación/despacho. | Se añadieron tablas `direcciones` (`clients.db`), columnas `tipo_entrega`, `direccion`, `telefono`, `estado_entrega` (`orders.db`) y máquina de estados `TRANSICIONES_ENTREGA` en `models_orders.py`. | `P09`, `P12` | Aprobado | Implementar reseñas verificadas y flujo de reembolsos. |
| **INC04** | 2026-12-06 | `F12` | Las reseñas estaban estáticas en `index.php` y no existía página dedicada ni validación de compra previa. | Se creó `resenas.php` y los endpoints `POST/GET /api/orders/resenas` exigiendo pedido `pagado` propio y ocultando correos en la respuesta pública. | `P13` | Aprobado | Integrar flujo de reembolsos con aprobación de staff. |
| **INC05** | 2026-12-08 | `F09`, `F10` | Mercado Pago Sandbox rechazaba el endpoint `/v1/payments/{id}/refunds` con HTTP `401` (`live credentials`), y se requería revisión del staff antes de devolver dinero/stock. | Se rediseñó el flujo en 2 pasos (`POST /pedidos/{id}/reembolso` → `PUT /admin/pedidos/{id}/reembolso`) y se incorporó `REEMBOLSO_SIMULADO=true` en `payment_service.py`. | `P10`, `P11` | Aprobado | Integrar GraphQL Gateway y trazabilidad `X-Request-ID`. |
| **INC06** | 2026-12-09 | `F13`, `F14` | Faltaba correlación entre logs de frontend, Gateway, GraphQL y microservicios; además el resumen GraphQL se mostraba a clientes comunes. | Se añadió middleware `X-Request-ID` en todos los servicios Python y `graphql_gateway.js`, y se restringió `cargarResumenGraphQL()` en `app.js` exclusivamente a usuarios con `rol === 'staff'`. | `P14`, `P15` | Aprobado | Depurar scripts legados en el frontend. |
| **INC07** | 2026-12-09 | `F09`, `F10` | **Conflicto crítico detectado:** `footer.php` cargaba `reembolsos.js` después de `app.js`, sobrescribiendo `tarjetaPedido()` e invocando el endpoint obsoleto `PUT /api/orders/pedidos/{id}/reembolsar` (`405 Method Not Allowed`). | Se eliminó `<script src="../reembolsos.js"></script>` de `frontend/footer.php`, se neutralizó `frontend/reembolsos.js` y se documentó `REEMBOLSO_SIMULADO=true` en `backend/.env.example`. | `P10`, `P11`, `P16` | Aprobado | Consolidar paquete final de entrega y evidencias. |

---

## 5. Etapa 4 — Ejecución de Pruebas y Registro de Evidencias Trazables

### 5.1 Registro de Ejecuciones (`RUN01`–`RUN05`)

#### `RUN01` — Ejecución Completa de Suite Automatizada (`pytest`)
* **Contexto:** `RUN01` · Pruebas `P01`–`P06`, `P08`–`P15` · Versión `waaaos-dwm-unab-8479-pr` · Fecha: `2026-12-09 13:00 UTC-3` · Entorno: Windows 11, Python `3.13.14`, `pytest 9.2.0`, `anyio 4.16.0` (bases SQLite temporales aisladas por módulo; contenedores Docker detenidos durante esta corrida).
* **Preparación:** Variables de entorno de prueba (`INTERNAL_API_SECRET`, `PAYMENTS_SECRET`, `INVENTORY_SECRET`, `SECRET_KEY`, `STAFF_EMAIL=staff@test.cl`) y ejecución de `poblar_inventario()` desde `seed.py`.
* **Observación:**
  * Total recolectado: **62 ítems de prueba**.
  * **60 aprobadas (`PASSED`)**, **0 fallidas (`FAILED`)**, **2 no ejecutadas (`SKIPPED`)** en `10.80s`.
  * **Motivo de las 2 pruebas `SKIPPED`:** `test_gateway_graphql.py` (`test_gateway_propaga_x_request_id_y_bloquea_rutas_internas` y `test_graphql_agregacion_y_limite_de_alias`) declara `pytest.mark.skipif(not _stack_arriba(), reason="Requiere el stack de Docker levantado")`. Al ejecutarse `pytest` sin los contenedores `:8000` y `:4000` activos, ambas pruebas quedaron clasificadas honestamente como **no ejecutadas (`SKIPPED`)** y no se contabilizan como aprobadas.
* **Fuentes y Vinculación (`E01`):** Log íntegro de ejecución registrado en consola (`PS D:\xammp\htdocs\bigbite\backend> python -m pytest tests -v -W ignore`):
  * `tests/test_direcciones.py`: 7/7 `PASSED`
  * `tests/test_entrega.py`: 15/15 `PASSED`
  * `tests/test_gateway_bloqueos.py`: 2/2 `PASSED`
  * `tests/test_gateway_graphql.py`: 0/2 (`2 SKIPPED` — stack Docker apagado)
  * `tests/test_orders.py`: 9/9 `PASSED`
  * `tests/test_solicitud_reembolso.py`: 8/8 `PASSED`
  * `tests/test_staff_resenas_reembolso.py`: 19/19 `PASSED`

#### `RUN02` — Repetición Independiente de Suite Automatizada (Acreditación de Repetibilidad)
* **Contexto:** `RUN02` · Misma versión y entorno que `RUN01` tras limpiar `.pytest_cache` y generar nuevos directorios temporales (`tempfile.mkdtemp()`).
* **Observación:** Resultado determinista idéntico (`60 passed, 2 skipped`), sin fallos intermitentes en cálculos de total, control de stock ni expiración temporal.
* **Fuentes (`E02`):** Salida de consola `pytest` con nuevo directorio temporal aislado.

#### `RUN03` — Validación de Integración E2E sobre Stack Docker (`P07`, `P14`, `P15`)
* **Contexto:** `RUN03` · Entorno Docker Compose (`docker compose --env-file backend/.env up --build -d`) con los 6 contenedores activos (`clients:8001`, `inventory:8002`, `orders:8003`, `payments:8004`, `gateway:8000`, `graphql:4000`) y Mercado Pago Sandbox.
* **Observación:**
  * Creación de preferencia Checkout Pro (`POST /api/payments/crear-preferencia`) y confirmación de pago aprobado (`POST /api/payments/confirmar`) actualizan el pedido a `pagado` y `estado_entrega="preparando"`.
  * Consulta GraphQL `resumen_pedido` desde *Panel de staff* retorna datos combinados de `orders`, `clients` e `inventory` con el mismo `X-Request-ID` en los logs de los contenedores (`[GRAPHQL][req_id=...]`, `[API-GATEWAY][req_id=...]`, `[ORDERS-BACKEND][req_id=...]`).
* **Fuentes (`E03`, `E04`, `E05`, `E06`):** Salida de `docker compose logs`, respuestas JSON sanitizadas (sin `Authorization` ni `MP_ACCESS_TOKEN`) y verificación de tablas SQLite en volúmenes Docker.

#### `RUN04` y `RUN05` — Validación Funcional y Responsiva en Navegador (`P16`)
* **Contexto:** Navegador Google Chrome / Edge sobre `http://localhost/index.php` y `http://localhost/productos.php` en dos resoluciones:
  * **`RUN04` (Escritorio):** Viewport `1366 × 768 px`.
  * **`RUN05` (Móvil emulado vía DevTools):** Viewport `390 × 844 px` *(emulación declarada; no sustituye prueba en hardware físico)*.
* **Observación:** El menú hamburguesa (`#navbarNav`), el panel lateral del carrito (`#carritoPanel`, ancho adaptable), el selector de domicilios guardados, la solicitud de reembolso en `#modalMisPedidos` y la tabla con `table-responsive` en `#modalStaff` funcionan contra el mismo backend (`:8000` y `:4000`) sin desbordes horizontales ni errores de red tras la corrección `INC07`.
* **Fuentes (`E07`, `E08`):** Capturas de pantalla en `1366×768` y `390×844` junto con registros de pestaña *Network* (cabecera `X-Request-ID`).

### 5.2 Cobertura de los 7 Ámbitos Mínimos Exigidos

| Ámbito de la Rúbrica | Comprobación Ejecutada | Evidencia Vinculada |
|---|---|---|
| **1. Funcionalidad y datos** | Creación de pedido, cálculo de precios en servidor, persistencia en SQLite por servicio (`test_cada_servicio_tiene_su_propia_base`) y consistencia UI ↔ BD tras recargar sesión. | `RUN01` (`E01`), `RUN03` (`E03`) |
| **2. Reglas del negocio** | Rechazo por stock insuficiente sin descuentos parciales (`409`), límite de 5 domicilios, 1 reseña por pedido pagado, expiración automática a los 5 min e idempotencia ante reintento de pago (`test_reintento_del_mismo_pago_no_duplica_efectos`). | `RUN01` (`E01`), `RUN02` (`E02`) |
| **3. Identidad y permisos** | Bloqueo sin token (`401`), token expirado (`401`), prevención de escalamiento de rol en registro (`rol="cliente"`), aislamiento de pedidos/direcciones ajenas (`403`/`404`) y bloqueo de endpoints `/admin/*` a clientes (`403`). | `RUN01` (`E01`) |
| **4. Fallo y recuperación** | Si Mercado Pago falla al reembolsar (`502`), el pedido permanece `pagado` y la solicitud `pendiente` permitiendo reintento (`test_si_mercado_pago_falla_el_pedido_sigue_pagado_y_la_solicitud_pendiente`); si `inventory` cae tras aprobar reembolso, se informa aviso sin perder consistencia financiera. | `RUN01` (`E01`, `E05`) |
| **5. GraphQL** | Agregación real de `orders`, `clients` e `inventory`, degradación parcial controlada con `Promise.allSettled` (`avisos`), visibilidad restringida a `staff` en frontend y rechazo de consultas con > 3 alias (`limitarConsultas`). | `test_gateway_graphql.py` (`E06`), `RUN03` (`E04`) |
| **6. Servicios condicionales** | Justificación documentada de no aplicabilidad de Analítica independiente y gRPC en la [Sección 2.3](#23-decisión-sobre-componentes-condicionales-analítica-y-grpc). | Arquitectura y contratos del repositorio |
| **7. Frontend responsivo** | Ejecución de compra, solicitud de reembolso y panel de staff en viewports `1366×768` (escritorio) y `390×844` (móvil emulado) contra el mismo backend. | `RUN04` (`E07`), `RUN05` (`E08`) |

### 5.3 Integridad y Protección de Evidencias
* **Cero credenciales expuestas:** Ningún log, captura ni tabla de este documento contiene valores reales de `SECRET_KEY`, `INTERNAL_API_SECRET`, `PAYMENTS_SECRET`, `INVENTORY_SECRET`, `MP_ACCESS_TOKEN`, tokens JWT activos ni contraseñas.
* **Integridad de resultados:** Se conservan y reportan explícitamente las 2 pruebas `SKIPPED` de `test_gateway_graphql.py` en `RUN01` y la condición simulada de `REEMBOLSO_SIMULADO=true`.

---

## 6. Etapa 5 — Registro de Incidencias, Correcciones y Regresión

| ID Incidencia | Origen (Ejecución / Evidencia) | Síntoma e Impacto | Causa Confirmada | Corrección Aplicada | Versión / Incremento | Nueva Ejecución y Regresión | Estado Final |
|---|---|---|---|---|---|---|---|
| **BUG01** | `INC01` (Consola Red Navegador) | Peticiones `GET` a `sin_pedidos.png` devolvían `404 Not Found` al abrir *Mis pedidos* sin historial. | Referencia a archivo de imagen antiguo inexistente en `frontend/assets/`. | Reemplazo por `pedidovacio.png` existente en `footer.php` y `app.js`. | `INC01` | Verificado en `RUN04` sin errores `404` en Network. | **Cerrada** |
| **BUG02** | `INC05` (Logs `payment_service`) | Al aprobar un reembolso en entorno de pruebas, Mercado Pago Sandbox respondía HTTP `401` (`live credentials required`). | La API pública `/v1/payments/{id}/refunds` de Mercado Pago no permite devoluciones reales con credenciales Sandbox. | Implementación de bandera `REEMBOLSO_SIMULADO=true` en `payment_service.py` y `docker-compose.yml`, manteniendo validación de secretos y contratos internos. | `INC05` | `test_aprobar_anula_el_pedido_devuelve_dinero_y_stock` (`PASSED` en `RUN01` y `RUN02`). | **Cerrada** |
| **BUG03** | `INC06` (Suite `pytest`) | Fallo inicial en propagación de cabecera `X-Request-ID` entre Gateway y microservicios internos. | `api_gateway.py` y los clientes `httpx` internos (`llamar_inventory`, `llamar_payments`) no reenviaban `request.state.request_id`. | Middleware HTTP `middleware_correlacion` en todos los servicios FastAPI y reenvío explícito de `X-Request-ID` en cada llamada interna. | `INC06` | `test_gateway_propaga_x_request_id_y_bloquea_rutas_internas` + middlewares en `RUN01`. | **Cerrada** |
| **BUG04** | `INC06` (Revisión UI Cliente) | El botón de resumen agregado GraphQL aparecía visible para clientes regulares en lugar de limitarse a personal autorizado. | Falta de verificación de rol `staff` antes de renderizar la auditoría GraphQL en el cliente. | Incorporación de `esUsuarioStaff(token)` en `app.js` y ubicación exclusiva del botón *Detalle* dentro de `#modalStaff`. | `INC06` | Verificado en `RUN04` (`cliente` vs `staff`). | **Cerrada** |
| **BUG05** | `INC07` (Revisión integral pre-entrega) | Al hacer clic en confirmar reembolso desde *Mis pedidos*, el frontend enviaba `PUT /api/orders/pedidos/{id}/reembolsar` recibiendo `405 Method Not Allowed`, interfiriendo con la simulación de reembolsos. | Archivo legado `frontend/reembolsos.js` cargado en `footer.php` después de `app.js`, sobrescribiendo `tarjetaPedido()` con la ruta antigua de reembolso directo. | Eliminación de `<script src="../reembolsos.js"></script>` en `frontend/footer.php`, neutralización de `frontend/reembolsos.js` y adición de `REEMBOLSO_SIMULADO=true` en `backend/.env.example`. | `INC07` | Regresión completa en `RUN01` (`60 passed, 2 skipped`) y verificación UI en `RUN04`. | **Cerrada** |

---

## 7. Etapa 6 — Consolidación de Resultados, Indicadores y Conclusiones

### 7.1 Conteos Consolidados de la Versión Final
* **Total de requisitos en alcance:** `14` (`R01` a `R14`).
* **Total de pruebas automatizadas planificadas (`pytest`):** `62` pruebas distintas distribuidas en 7 archivos.
  * **Aprobadas (`PASSED`):** `60`
  * **Fallidas (`FAILED`):** `0`
  * **Bloqueadas (`BLOCKED`):** `0`
  * **No ejecutadas (`SKIPPED`):** `2` (correspondientes a `test_gateway_graphql.py` cuando se ejecuta `pytest` sin contenedores Docker levantados).
* **Criterio para consolidar repeticiones:** Una prueba repetida (`RUN01` y `RUN02`) se contabiliza como una única prueba distinta y solo se considera aprobada si obtiene `PASSED` de forma determinista en ambas ejecuciones.

### 7.2 Indicadores de Validación (Rúbrica Etapa 6)

| Indicador | Fórmula Aplicada | Cálculo | Resultado | Interpretación |
|---|---|---|---|---|
| **Cobertura del diseño** | $\frac{\text{Requisitos con criterios y pruebas definidos}}{\text{Total de requisitos en alcance}} \times 100$ | $\frac{14}{14} \times 100$ | **100,0%** | Todos los requisitos (`R01`–`R14`) cuentan con criterios observables (`CA01`–`CA14`) y protocolos (`P01`–`P16`). |
| **Ejecución del plan** | $\frac{\text{Pruebas distintas ejecutadas (aprobadas o fallidas)}}{\text{Total de pruebas planificadas}} \times 100$ | $\frac{60}{62} \times 100$ | **96,77%** | 60 de 62 pruebas automatizadas se ejecutaron en `RUN01`; las 2 pruebas `SKIPPED` se reportan por separado sin eliminarse del plan. |
| **Aprobación observada** | $\frac{\text{Pruebas distintas aprobadas}}{\text{Pruebas distintas ejecutadas}} \times 100$ | $\frac{60}{60} \times 100$ | **100,0%** | El 100% de las pruebas ejecutadas aprobó sin fallos ni intermitencias en `RUN01` y `RUN02`. |
| **Logro demostrado** | $\frac{\text{Requisitos cumplidos con evidencia completa}}{\text{Total de requisitos en alcance}} \times 100$ | $\frac{12}{14} \times 100$ | **85,71%** | 12 requisitos (`R01`–`R12`) tienen evidencia automatizada completa en `RUN01` (**Demostrados**). `R13` y `R14` dependen parcialmente de las 2 pruebas `SKIPPED` sobre contenedores vivos, por lo que se clasifican como **Parcialmente demostrados** en la corrida sin Docker. |

### 7.3 Amenazas a la Validez
1. **Motor de base de datos local (SQLite):** Las pruebas y el despliegue local utilizan SQLite por microservicio (`clients.db`, `inventory.db`, `orders.db`). Aunque garantiza aislamiento de dominio, el bloqueo a nivel de archivo difiere del comportamiento de concurrencia por fila de motores como PostgreSQL o MySQL en producción.
2. **Simulación de reembolso (`REEMBOLSO_SIMULADO=true`):** Valida la orquestación interna entre `orders`, `payments` e `inventory`, pero no acredita interoperabilidad real con el endpoint productivo de devoluciones de Mercado Pago.
3. **Emulación de viewport móvil (`390×844`):** Realizada mediante herramientas de desarrollador de navegador, lo que valida layout responsivo CSS/Bootstrap pero no reemplaza pruebas en dispositivos físicos iOS/Android.
4. **Sesgo de observador:** Las pruebas fueron ejecutadas por los mismos integrantes que desarrollaron la integración, mitigado mediante aserciones automatizadas en `pytest` y verificaciones directas sobre las tablas SQLite.

### 7.4 Conclusiones por Flujo y Conclusión Global
* **Gestión de identidad, catálogo y pedidos (`R01`–`R04`, `R07`, `R08`):** Se demostró en el entorno evaluado que el cálculo de precios en servidor, la reserva atómica de stock con rollback ante insuficiencia y la expiración automática a los 5 minutos operan de forma consistente entre frontend, Gateway y bases de datos aisladas.
* **Pagos, reembolsos simulados y seguimiento operacional (`R05`, `R06`, `R09`–`R12`):** La integración con Mercado Pago Checkout Pro Sandbox y la verificación de pago antes de habilitar cocina (`preparando`) quedaron comprobadas. Asimismo, tras eliminar el script residual `reembolsos.js` (`INC07`), el flujo de solicitud de reembolso por cliente y aprobación por staff con devolución simulada y reposición de inventario funciona sin conflictos de contrato.
* **Seguridad de fronteras y GraphQL (`R13`, `R14`):** Los bloqueos de rutas privadas y CORS en el Gateway quedaron demostrados en `RUN01`, mientras que la ejecución completa de `test_gateway_graphql.py` requiere levantar el stack Docker (`RUN03`).
* **Conclusión global y acciones pendientes:** La aplicación integrada cumple los flujos funcionales y controles de seguridad definidos para el entorno académico evaluado, sin afirmarse disponibilidad o escalabilidad de producción. Como acciones futuras se identifica: (1) ejecutar `pytest tests/test_gateway_graphql.py` con Docker levantado para llevar el indicador de *Logro demostrado* al 100%, (2) migrar reservas de mesa desde `localStorage` hacia un microservicio persistente y (3) incorporar un gateway TLS/HTTPS delante del puerto `8000`.

---

## 8. Etapa 7 — Matriz de Trazabilidad Completa y Guía de Defensa

### 8.1 Matriz de Trazabilidad de Extremo a Extremo

| Req. | Flujo | Pantalla / Endpoint | Rol | Servicios | Criterio | Prueba(s) | Ejecución | Evidencia | Conclusión (Entorno Evaluado) |
|---|---|---|---|---|---|---|---|---|---|
| **R01** | `F01` | `productos.php` · `GET /api/inventory/productos` | Visitante / Todos | `Gateway → Inventory` | `CA01` | `P01` | `RUN01`, `RUN04` | `E01`, `E07` | **Demostrado** |
| **R02** | `F02` | `#modalLogin` · `POST /api/clients/register` | Visitante | `Gateway → Clients` | `CA02` | `P02` | `RUN01`, `RUN02` | `E01`, `E02` | **Demostrado** |
| **R03** | `F03` | `#modalLogin` · `POST /login`, `GET /verify`, `/me` | Cliente / Staff | `Gateway → Clients` | `CA03` | `P03` | `RUN01`, `RUN02` | `E01`, `E02` | **Demostrado** |
| **R04** | `F04` | `#carritoPanel` · `POST /api/orders/pedidos` | Cliente | `Gateway → Orders → Inventory` | `CA04` | `P04`, `P05` | `RUN01`, `RUN02`, `RUN04` | `E01`, `E02`, `E07` | **Demostrado** |
| **R05** | `F05` | Checkout MP · `POST /crear-preferencia`, `/confirmar` | Cliente | `Gateway → Payments → MP → Orders` | `CA05` | `P06`, `P07` | `RUN01`, `RUN03` | `E01`, `E03` | **Demostrado** (Sandbox MP) |
| **R06** | `F06` | `#modalMisPedidos` · `GET /mis-pedidos`, `POST /sincronizar` | Cliente | `Gateway → Orders`, `Payments` | `CA06` | `P07` | `RUN01`, `RUN03` | `E01`, `E03` | **Demostrado** |
| **R07** | `F07` | `#modalMisPedidos` · `PUT /pedidos/{id}/anular` + cron | Cliente / Sistema | `Gateway → Orders → Inventory` | `CA07` | `P08` | `RUN01`, `RUN02` | `E01`, `E02` | **Demostrado** |
| **R08** | `F08` | `#carritoPanel` · `GET/POST/DELETE /clients/direcciones` | Cliente | `Gateway → Clients` | `CA08` | `P09` | `RUN01`, `RUN02` | `E01`, `E02` | **Demostrado** |
| **R09** | `F09` | `#modalMisPedidos` · `POST /orders/pedidos/{id}/reembolso` | Cliente | `Gateway → Orders` | `CA09` | `P10` | `RUN01`, `RUN04` | `E01`, `E07` | **Demostrado** |
| **R10** | `F10` | `#modalStaff` · `PUT /admin/pedidos/{id}/reembolso` | Staff | `Gateway → Orders → Payments + Inventory` | `CA10` | `P11` | `RUN01`, `RUN03` | `E01`, `E05` | **Demostrado** (Simulación MP) |
| **R11** | `F11` | `#modalStaff` · `PUT /admin/pedidos/{id}/estado` | Staff | `Gateway → Orders` | `CA11` | `P12` | `RUN01`, `RUN02` | `E01`, `E02` | **Demostrado** |
| **R12** | `F12` | `resenas.php` · `POST/GET /api/orders/resenas` | Visitante / Cliente | `Gateway → Orders` | `CA12` | `P13` | `RUN01`, `RUN04` | `E01`, `E07` | **Demostrado** |
| **R13** | `F13` | `#modalStaff` · `POST /graphql` (`resumen_pedido`) | Staff | `GraphQL → Gateway → Orders/Clients/Inventory` | `CA13` | `P14` | `RUN01` (skipped), `RUN03` | `E04`, `E06` | **Parcialmente demostrado** *(requiere Docker activo en pytest)* |
| **R14** | `F14` | Fronteras HTTP/CORS · `api_gateway.py` + secretos tramo | Externo / Atacante | `API Gateway` + todos los servicios | `CA14` | `P15`, `P16` | `RUN01`, `RUN03`, `RUN05` | `E01`, `E06`, `E08` | **Parcialmente demostrado** *(2/4 casos en RUN01, 2/4 en RUN03)* |

### 8.2 Distribución de Contribuciones del Equipo
* **Benjamin Briones:** Arquitectura de microservicios y API Gateway (`api_gateway.py`, `orders_service.py`, `payment_service.py`), integración con Mercado Pago Checkout Pro y simulación de reembolsos (`REEMBOLSO_SIMULADO`), implementación de GraphQL Gateway (`graphql_gateway.js`), trazabilidad `X-Request-ID`, dockerización (`docker-compose.yml`) y suites de pruebas de integración (`test_orders.py`, `test_staff_resenas_reembolso.py`, `test_gateway_graphql.py`).
* **Pablo Contreras:** Desarrollo e integración de interfaz responsiva PHP/Bootstrap (`index.php`, `productos.php`, `servicios.php`, `resenas.php`, `contacto.php`, `header.php`, `footer.php`), módulo de libreta de domicilios (`clients_service.py`, `test_direcciones.py`), flujo de seguimiento de entrega y solicitud de reembolso (`test_entrega.py`, `test_solicitud_reembolso.py`) y pruebas funcionales en navegador.

### 8.3 Guion Breve de Defensa en Vivo
1. **Entorno y línea base:** Mostrar `docker compose --env-file backend/.env ps` con los 6 contenedores activos y explicar la separación de bases SQLite y secretos (`INTERNAL_API_SECRET`, `INVENTORY_SECRET`, `PAYMENTS_SECRET`).
2. **Recorrido crítico E2E:** Crear un pedido desde `productos.php`, mostrar la reserva de stock en `inventory`, simular/completar el pago y evidenciar el cambio a `pagado` / `preparando`.
3. **Control de rechazo y reembolso simulado:** Solicitar reembolso desde *Mis pedidos* como cliente, aprobarlo desde *Panel de staff* con `REEMBOLSO_SIMULADO=true`, mostrar la reposición de stock y abrir el botón *Detalle* (GraphQL) verificando el `X-Request-ID` en los logs de contenedor.
4. **Ejecución automatizada:** Correr `python -m pytest tests -v -W ignore` demostrando las 62 pruebas de la suite (incluyendo `test_gateway_graphql.py` activo con Docker levantado).
