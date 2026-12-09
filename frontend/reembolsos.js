/* BigBite - Módulo de reembolsos unificado en app.js
 * Archivo legado neutralizado: el flujo vigente de solicitud de reembolso
 * (POST /api/orders/pedidos/{id}/reembolso) y aprobación por staff
 * (PUT /api/orders/admin/pedidos/{id}/reembolso con REEMBOLSO_SIMULADO=true)
 * se gestiona directamente en app.js (solicitarReembolso / resolverReembolso).
 */
