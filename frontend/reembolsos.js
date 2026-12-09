/* BigBite - Reembolsos visibles en "Mis pedidos"
 * Se carga DESPUES de app.js. No modifica app.js: envuelve tarjetaPedido() y reemplaza
 * reembolsarPedido(), asi que respeta cualquier cambio que ya tengas en las tarjetas.
 *
 * Que cambia:
 *  - El boton "Solicitar reembolso" ahora se ve en la tarjeta (antes estaba escondido
 *    dentro de "Ver detalle").
 *  - Se reemplaza el prompt() del navegador por un panel en linea con el motivo.
 *  - Para pedidos pagados se explica la condicion del reembolso.
 */
(function () {
    if (window.__bbReembolsos || typeof tarjetaPedido !== 'function') return;
    window.__bbReembolsos = true;

    const tarjetaOriginal = tarjetaPedido;

    tarjetaPedido = function (p) {
        let html = tarjetaOriginal(p);
        if (p.estado !== 'pagado') return html;

        const id = esc(p.id);
        // Quita el boton escondido en el detalle para no duplicarlo
        html = html.replace(/<button[^>]*reembolsarPedido[\s\S]*?<\/button>/, '');

        return `
        <div class="mb-3" id="reembolso-wrap-${id}">
            ${html.replace('card bg-secondary text-white mb-2', 'card bg-secondary text-white mb-0')}
            <div class="bg-secondary bg-opacity-75 rounded-bottom px-3 py-2 border-top border-dark">
                <div class="d-flex justify-content-between align-items-center flex-wrap gap-2">
                    <span class="small text-light">¿Algún problema con tu pedido?</span>
                    <button type="button" class="btn btn-outline-warning btn-sm fw-bold"
                            onclick="toggleReembolso('${id}')">↩ Solicitar reembolso</button>
                </div>
                <div id="reembolso-panel-${id}" class="d-none mt-2">
                    <label class="form-label small mb-1" for="reemb-motivo-${id}">
                        Cuéntanos el motivo (se devuelve el total, $${Number(p.total).toLocaleString('es-CL')}, a tu medio de pago)
                    </label>
                    <textarea id="reemb-motivo-${id}" rows="2" maxlength="300"
                              class="form-control form-control-sm bg-dark text-white border-secondary mb-2"
                              placeholder="Mínimo 3 caracteres"></textarea>
                    <div class="d-flex gap-2 justify-content-end">
                        <button type="button" class="btn btn-outline-light btn-sm" onclick="toggleReembolso('${id}')">Cancelar</button>
                        <button type="button" id="reemb-btn-${id}" class="btn btn-warning btn-sm fw-bold text-dark"
                                onclick="reembolsarPedido('${id}')">Confirmar reembolso</button>
                    </div>
                </div>
            </div>
        </div>`;
    };

    window.toggleReembolso = function (pedidoId) {
        const panel = document.getElementById(`reembolso-panel-${pedidoId}`);
        if (!panel) return;
        panel.classList.toggle('d-none');
        if (!panel.classList.contains('d-none')) {
            const campo = document.getElementById(`reemb-motivo-${pedidoId}`);
            if (campo) campo.focus();
        }
    };

    window.reembolsarPedido = async function (pedidoId) {
        const token = localStorage.getItem('bb_token');
        if (!usuarioLogueado || !token) return mostrarAlerta('Debes iniciar sesión para solicitar un reembolso.');

        const campo = document.getElementById(`reemb-motivo-${pedidoId}`);
        const motivo = campo ? campo.value.trim() : '';
        if (motivo.length < 3) {
            return mostrarAlerta('El motivo del reembolso debe tener al menos 3 caracteres.');
        }

        const boton = document.getElementById(`reemb-btn-${pedidoId}`);
        if (boton) { boton.disabled = true; boton.textContent = 'Procesando...'; }

        try {
            const response = await fetch(`${API_GATEWAY}/orders/pedidos/${pedidoId}/reembolsar`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                body: JSON.stringify({ motivo })
            });
            const data = await response.json();
            if (response.ok) {
                mostrarAlerta('Reembolso realizado. El dinero vuelve a tu medio de pago.' + (data.aviso ? `\n${data.aviso}` : ''));
                cargarMisPedidos(false);
            } else {
                mostrarAlerta('Error al reembolsar: ' + mensajeError(data, 'No se pudo reembolsar'));
                if (boton) { boton.disabled = false; boton.textContent = 'Confirmar reembolso'; }
            }
        } catch (error) {
            mostrarAlerta('Error de conexión con el API Gateway.');
            if (boton) { boton.disabled = false; boton.textContent = 'Confirmar reembolso'; }
        }
    };
})();
