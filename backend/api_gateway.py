from fastapi import FastAPI, Request, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import httpx
import os
import uuid
from urllib.parse import quote
from config import requerida

INTERNAL_SECRET = requerida("INTERNAL_API_SECRET")

app = FastAPI(title="API Gateway - Big Bite")



@app.middleware("http")
async def middleware_correlacion(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = req_id
    print(f"[API-GATEWAY][req_id={req_id}] {request.method} {request.url.path}")
    response = await call_next(request)
    response.headers["X-Request-ID"] = req_id
    return response

ALLOWED_ORIGINS = [
    "http://localhost",
    "http://127.0.0.1",
    "http://localhost:80",
    "http://127.0.0.1:80",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^http://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)

SERVICIOS_PRIVADOS = {
    "clients": os.getenv("CLIENTS_URL"),
    "inventory": os.getenv("INVENTORY_URL"),
    "orders": os.getenv("ORDERS_URL"),
    "payments": os.getenv("PAYMENTS_URL"),
}

RUTAS_PUBLICAS = ["clients/login", "clients/register", "inventory/productos"]
RUTAS_PUBLICAS_GET = ["orders/resenas"]  # leer reseñas es público; publicar exige sesión

@app.api_route("/api/{service}/{path:path}", methods=["GET", "POST", "PUT", "DELETE"])
async def gateway_enrutador(service: str, path: str, request: Request):
    ruta_completa = f"{service}/{path}"
    print(f"\n[API-GATEWAY] Petición entrante: {request.method} /api/{ruta_completa}")

    # Rutas internas y caracteres que alterarían la URL de destino
    if any(c in path for c in ("?", "#", "..")) or (service == "orders" and path.rstrip("/").endswith("/pagar")):
        raise HTTPException(status_code=404, detail="Ruta no autorizada en el Gateway")

    if (service == "inventory" and path.startswith("reservas")) or (service == "payments" and path.startswith("reembolsos")):
        raise HTTPException(status_code=404, detail="Ruta no autorizada en el Gateway")

    if service not in SERVICIOS_PRIVADOS:
        print(f"[API-GATEWAY][ERROR] Servicio desconocido: {service}")
        raise HTTPException(status_code=404, detail="Ruta no autorizada en el Gateway")

    # 1. Obtener secreto interno desde Secret Manager (.env)
    secreto_interno = INTERNAL_SECRET
    print("[API-GATEWAY][SECRET-MANAGER] Secreto interno de comunicación recuperado correctamente.")

    headers_reenvio = {
        "content-type": "application/json",
        "x-internal-secret": secreto_interno,
        "X-Request-ID": getattr(request.state, "request_id", ""),
    }

    # 2. Si no es ruta pública, validar identidad con Auth Service
    es_publica = ruta_completa in RUTAS_PUBLICAS or (request.method == "GET" and ruta_completa in RUTAS_PUBLICAS_GET)
    if not es_publica:
        auth_header = request.headers.get("authorization")
        print("[API-GATEWAY] Ruta protegida. Solicitando validación a Auth Service...")
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                resp_auth = await client.get(
                    f"{SERVICIOS_PRIVADOS['clients']}/verify",
                    headers={"Authorization": auth_header or ""}
                )
            except httpx.RequestError:
                raise HTTPException(status_code=503, detail="Auth Service no disponible")
            if resp_auth.status_code != 200:
                print("[API-GATEWAY][BLOQUEADO] Auth Service rechazó la solicitud.")
                return JSONResponse(
                    content={"detail": "No autorizado por Auth Service"},
                    status_code=401
                )
            
            datos_usuario = resp_auth.json()
            if service == "orders" and path.startswith("admin") and datos_usuario.get("rol") != "staff":
                print("[API-GATEWAY][BLOQUEADO] Ruta de staff solicitada por un usuario sin ese rol.")
                return JSONResponse(content={"detail": "Solo el personal autorizado puede ver esto"}, status_code=403)
            headers_reenvio["x-user-verified"] = datos_usuario["correo"]
            headers_reenvio["x-user-rol"] = datos_usuario.get("rol", "cliente")
            headers_reenvio["x-user-nombre"] = quote(datos_usuario.get("nombre", ""))
            print(f"[API-GATEWAY] Identidad verificada ({datos_usuario['correo']}).")

    # 3. Enrutar al microservicio destino
    url_destino = f"{SERVICIOS_PRIVADOS[service]}/{path}"
    body = await request.body()
    print(f"[API-GATEWAY][ENRUTAMIENTO] Redirigiendo petición hacia -> {url_destino}")

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.request(
                method=request.method,
                url=url_destino,
                headers=headers_reenvio,
                content=body,
                params=request.query_params
            )
            return JSONResponse(
                content=response.json(),
                status_code=response.status_code
            )
        except httpx.RequestError:
            print(f"[API-GATEWAY][ERROR] Fallo de conexión con {url_destino}")
            raise HTTPException(status_code=503, detail="Subsistema interno no disponible")
