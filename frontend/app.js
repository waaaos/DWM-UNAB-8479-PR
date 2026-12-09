const API_GATEWAY = 'http://localhost:8000/api';
const API_GRAPHQL = 'http://localhost:4000/graphql';

// Si el Gateway responde 401 a una petición que llevaba token, la sesión venció o es inválida
const fetchOriginal = window.fetch.bind(window);
window.fetch = async (recurso, opciones = {}) => {
    const respuesta = await fetchOriginal(recurso, opciones);
    const llevabaToken = opciones.headers && opciones.headers['Authorization'];
    if (respuesta.status === 401 && llevabaToken && String(recurso).startsWith(API_GATEWAY)) {
        manejarSesionExpirada();
    }
    return respuesta;
};

function manejarSesionExpirada() {
    if (!usuarioLogueado) return;
    ['bb_usuario', 'bb_nombre_usuario', 'bb_token', 'bb_correo', 'bb_rol'].forEach(k => localStorage.removeItem(k));
    usuarioLogueado = false;
    document.querySelectorAll('.btn-staff-nav').forEach(btn => btn.classList.add('d-none'));
    document.querySelectorAll('.btn-login-nav').forEach(btn => {
        btn.innerText = 'Ingresar';
        btn.setAttribute('data-bs-target', '#modalLogin');
    });
    // Pequeña espera para que este aviso sea el último en mostrarse
    setTimeout(() => mostrarAlerta('Tu sesión expiró. Inicia sesión nuevamente para continuar.'), 400);
}

function generarRequestId() {
    return (window.crypto && crypto.randomUUID)
        ? crypto.randomUUID()
        : 'req-' + Date.now() + '-' + Math.random().toString(16).slice(2, 8);
}

let usuarioLogueado = localStorage.getItem('bb_usuario') === 'true';
let carrito = JSON.parse(localStorage.getItem('bb_carrito')) || [];
let misReservas = JSON.parse(localStorage.getItem('bb_reservas')) || [];

document.addEventListener('DOMContentLoaded', () => {

    // Renderizar datos guardados previamente
    if (usuarioLogueado) actualizarUIUsuario();
    actualizarCarritoUI();
    actualizarMisReservasUI();

    // Verificar si venimos de retorno desde Mercado Pago
    verificarRetornoMercadoPago();

    if (document.getElementById('cuerpoResenas')) cargarResenas();

    // Resaltar página actual
    const enlaces = document.querySelectorAll('.nav-link');
    const urlActual = window.location.pathname.split('/').pop() || 'index.php';
    enlaces.forEach(enlace => {
        const href = enlace.getAttribute('href');
        if (href && href.endsWith(urlActual)) {
            enlace.classList.add('text-info');
            enlace.style.fontWeight = 'bold';
        }
    });

    // Formulario de Contacto
    const btnEnviar = document.getElementById('btnEnviar');
    if (btnEnviar) {
        btnEnviar.addEventListener('click', () => {
            const email = document.getElementById('email').value.trim();
            const comentario = document.getElementById('comment').value.trim();
            if (email === '' || comentario === '') {
                mostrarAlerta('Por favor, rellena todos los campos para continuar.');
            } else {
                mostrarAlerta('Mensaje enviado exitosamente!');
                document.getElementById('contactForm').reset();
            }
        });
    }

    // Formulario de Inicio de Sesión
    const formLogin = document.getElementById('formLogin');
    if (formLogin) {
        formLogin.addEventListener('submit', async e => {
            e.preventDefault();
            const correo = document.getElementById('logCorreo').value;
            const password = document.getElementById('logPass').value;

            try {
                const response = await fetch(`${API_GATEWAY}/clients/login`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ correo, password })
                });

                const data = await response.json();
                if (response.ok) {
                    const nombreUsuario = data.usuario || data.nombre || (data.cliente && data.cliente.nombre) || correo.split('@')[0];
                    localStorage.setItem('bb_nombre_usuario', nombreUsuario);
                    localStorage.setItem('bb_correo', correo);
                    localStorage.setItem('bb_token', data.token);
                    localStorage.setItem('bb_rol', data.rol || 'cliente');
                    ejecutarLogin();
                } else {
                    mostrarAlerta("Error: " + (data.detail || "Credenciales inválidas"));
                }
            } catch (error) {
                mostrarAlerta("Error de conexión con el API Gateway.");
            }
        });
    }

    // Formulario de Registro
    const formRegistro = document.getElementById('formRegistro');
    if (formRegistro) {
        formRegistro.addEventListener('submit', async e => {
            e.preventDefault();
            const payload = {
                nombre: document.getElementById('regNombre').value,
                correo: document.getElementById('regCorreo').value,
                password: document.getElementById('regPass').value,
                direccion: document.getElementById('regDireccion').value,
                comuna: document.getElementById('regComuna').value,
                provincia: document.getElementById('regProvincia').value,
                region: document.getElementById('regRegion').value,
                telefono: document.getElementById('regTelefono').value
            };

            try {
                const response = await fetch(`${API_GATEWAY}/clients/register`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                const data = await response.json();
                if (response.ok) {
                    mostrarAlerta("¡Registro exitoso! Ahora puedes iniciar sesión.");
                    document.querySelector('[href="#tabLogin"]').click();
                    formRegistro.reset();
                } else {
                    mostrarAlerta("Error: " + (data.detail || "No se pudo registrar"));
                }
            } catch (error) {
                mostrarAlerta("Error de conexión con el API Gateway.");
            }
        });
    }

    // Formulario de Reserva de Mesa
    const formReserva = document.getElementById('formReserva');
    if (formReserva) {
        formReserva.addEventListener('submit', e => {
            e.preventDefault();
            const sucursalInput = document.getElementById('sucursalOculta');
            const sucursal = sucursalInput ? sucursalInput.value : 'General';
            const nombre = document.getElementById('reservaNombre').value;
            const fecha = document.getElementById('reservaFecha').value;
            const hora = document.getElementById('reservaHora').value;
            const personas = document.getElementById('reservaPersonas').value;

            const localStr = sucursal !== 'General' ? `Big Bite - ${sucursal}` : 'Big Bite';
            mostrarAlerta(`¡Reserva confirmada exitosamente en ${localStr}! Te esperamos.`);

            misReservas.push({ localStr, nombre, fecha, hora, personas });
            localStorage.setItem('bb_reservas', JSON.stringify(misReservas));
            actualizarMisReservasUI();

            const modalEl = document.getElementById('modalReserva');
            if (modalEl) bootstrap.Modal.getOrCreateInstance(modalEl).hide();
            formReserva.reset();
        });
    }

    document.querySelectorAll('.btn-agregar').forEach(boton => {
        boton.addEventListener('click', () => {
            cambiarCantidad(boton.dataset.nombre, 1, parseInt(boton.dataset.precio));
        });
    });
});

function ejecutarLogin() {
    direccionesCargadas = false;
    usuarioLogueado = true;
    localStorage.setItem('bb_usuario', 'true');
    
    const modalLoginEl = document.getElementById('modalLogin');
    if (modalLoginEl) bootstrap.Modal.getOrCreateInstance(modalLoginEl).hide();
    
    actualizarUIUsuario();
    mostrarAlerta("Sesión iniciada correctamente. Ya puedes realizar pedidos web.");
}

function actualizarUIUsuario() {
    const nombreCompleto = localStorage.getItem('bb_nombre_usuario') || 'Cliente';
    const primerNombre = nombreCompleto.split(' ')[0];

    document.querySelectorAll('.btn-login-nav').forEach(btn => {
        btn.innerText = `Hola, ${primerNombre}`;
        btn.setAttribute('data-bs-target', '#modalLogout');
    });
    const esStaff = localStorage.getItem('bb_rol') === 'staff';
    document.querySelectorAll('.btn-staff-nav').forEach(btn => btn.classList.toggle('d-none', !esStaff));
}

function cerrarSesion() {
    direccionesGuardadas = [];  // los domicilios son de la cuenta: no deben quedar a la vista del siguiente usuario
    direccionesCargadas = false;
    if (document.getElementById('entregaDireccionSel')) cargarDirecciones();
    localStorage.removeItem('bb_usuario');
    localStorage.removeItem('bb_nombre_usuario');
    localStorage.removeItem('bb_token');
    localStorage.removeItem('bb_correo');
    localStorage.removeItem('bb_rol');
    usuarioLogueado = false;
    document.querySelectorAll('.btn-staff-nav').forEach(btn => btn.classList.add('d-none'));

    const modalLogoutEl = document.getElementById('modalLogout');
    if (modalLogoutEl) bootstrap.Modal.getInstance(modalLogoutEl).hide();

    document.querySelectorAll('.btn-login-nav').forEach(btn => {
        btn.innerText = "Ingresar";
        btn.setAttribute('data-bs-target', '#modalLogin');
    });

    mostrarAlerta("Has cerrado sesión exitosamente.");
}

function cambiarCantidad(nombre, cambio, precioBase = 0) {
    const prod = carrito.find(i => i.nombre === nombre);
    if (prod) {
        prod.cantidad += cambio;
        if (prod.cantidad <= 0) {
            carrito = carrito.filter(i => i.nombre !== nombre);
        }
    } else if (cambio > 0) {
        carrito.push({ nombre, precio: precioBase, cantidad: 1 });
    }
    actualizarCarritoUI();
}

function borrarDelCarrito(nombre) {
    carrito = carrito.filter(i => i.nombre !== nombre);
    actualizarCarritoUI();
}

function vaciarCarrito() {
    carrito = [];
    const retiro = document.getElementById('entregaRetiro');
    if (retiro) { retiro.checked = true; actualizarTipoEntregaUI(); }
    actualizarCarritoUI();
}

function actualizarCarritoUI() {
    localStorage.setItem('bb_carrito', JSON.stringify(carrito));

    const listaCarrito = document.getElementById('lista-carrito');
    if (!listaCarrito) return;

    listaCarrito.innerHTML = '';
    let total = 0, c = 0;

    if (carrito.length === 0) {
        listaCarrito.innerHTML = `
            <li class="list-group-item bg-dark text-light text-center border-0 mt-5 pt-5">
                <img src="pedidovacio.png" alt="Carrito vacío" style="max-width: 150px; margin-bottom: 15px;">
                <p class="fs-5 mb-1 fw-bold text-white">Aún no has pedido nada...</p>
            </li>`;
    } else {
        carrito.forEach(p => {
            const sub = p.precio * p.cantidad; total += sub; c += p.cantidad;
            listaCarrito.innerHTML += `
                <li class="list-group-item bg-dark text-white d-flex flex-column justify-content-center border-secondary px-0 py-3">
                    <div class="d-flex justify-content-between w-100 mb-2">
                        <span class="fw-bold">${p.nombre}</span>
                        <button class="btn btn-sm btn-danger px-2 py-0 fw-bold" onclick="borrarDelCarrito('${p.nombre}')">X</button>
                    </div>
                    <div class="d-flex justify-content-between w-100">
                        <div class="d-flex align-items-center gap-2 bg-secondary rounded p-1">
                            <button class="btn-contador fw-bold" onclick="cambiarCantidad('${p.nombre}', -1)">-</button>
                            <span class="mx-2 fw-bold">${p.cantidad}</span>
                            <button class="btn-contador fw-bold" onclick="cambiarCantidad('${p.nombre}', 1)">+</button>
                        </div>
                        <span class="text-warning fw-bold">$${sub.toLocaleString('es-CL')}</span>
                    </div>
                </li>`;
        });
    }
    document.getElementById('total-carrito').innerText = total.toLocaleString('es-CL');
    document.getElementById('contador-carrito').innerText = c;
}

// ---------- Tipo de entrega (retiro / domicilio) ----------
let direccionesGuardadas = [];
let direccionesCargadas = false;

function actualizarTipoEntregaUI() {
    const domicilio = document.getElementById('entregaDomicilio');
    const caja = document.getElementById('datos-domicilio');
    if (!domicilio || !caja) return;
    caja.classList.toggle('d-none', !domicilio.checked);
    if (domicilio.checked && !direccionesCargadas) cargarDirecciones();
}

async function cargarDirecciones() {
    const token = localStorage.getItem('bb_token');
    const selector = document.getElementById('entregaDireccionSel');
    if (!selector) return;
    direccionesGuardadas = [];
    if (usuarioLogueado && token) {
        try {
            const response = await fetch(`${API_GATEWAY}/clients/direcciones`, { headers: { 'Authorization': `Bearer ${token}` } });
            if (response.ok) {
                direccionesGuardadas = (await response.json()).direcciones || [];
                direccionesCargadas = true;
            }
        } catch (error) { /* sin conexión: queda solo la opción de agregar domicilio */ }
    }
    const elegido = selector.value;
    selector.innerHTML = direccionesGuardadas.map(d =>
        `<option value="${esc(d.id)}">${esc(d.etiqueta)} — ${esc(d.direccion)}, ${esc(d.comuna)}</option>`).join('') +
        '<option value="nuevo">➕ Agregar otro domicilio…</option>';
    const existe = [...selector.options].some(o => o.value === elegido);
    selector.value = existe ? elegido : (direccionesGuardadas.length ? String(direccionesGuardadas[0].id) : 'nuevo');
    actualizarSelectorDomicilio();
}

function actualizarSelectorDomicilio() {
    const selector = document.getElementById('entregaDireccionSel');
    const formulario = document.getElementById('form-nuevo-domicilio');
    const resumen = document.getElementById('domicilio-guardado');
    if (!selector || !formulario || !resumen) return;
    const nuevo = selector.value === 'nuevo';
    formulario.classList.toggle('d-none', !nuevo);
    const d = direccionesGuardadas.find(x => String(x.id) === selector.value);
    resumen.innerHTML = d
        ? `☎ ${esc(d.telefono)} · <button type="button" class="btn btn-link btn-sm text-danger p-0 align-baseline" onclick="eliminarDomicilio(${Number(d.id)})">Eliminar este domicilio</button>`
        : '';
}

async function eliminarDomicilio(id) {
    const token = localStorage.getItem('bb_token');
    if (!token) return;
    try {
        const response = await fetch(`${API_GATEWAY}/clients/direcciones/${encodeURIComponent(id)}`, {
            method: 'DELETE', headers: { 'Authorization': `Bearer ${token}` }
        });
        if (!response.ok) return mostrarAlerta('No se pudo eliminar el domicilio.');
        document.getElementById('entregaDireccionSel').value = '';
        await cargarDirecciones();
    } catch (error) {
        mostrarAlerta('Error de red al conectar con el API Gateway.');
    }
}

function leerDatosEntrega() {
    const domicilio = document.getElementById('entregaDomicilio');
    if (!domicilio || !domicilio.checked) return { tipo_entrega: 'retiro', direccion: null, telefono: null };

    const seleccion = document.getElementById('entregaDireccionSel').value;
    const guardado = direccionesGuardadas.find(x => String(x.id) === seleccion);
    if (guardado) {
        return { tipo_entrega: 'domicilio', direccion: `${guardado.direccion}, ${guardado.comuna}`, telefono: guardado.telefono };
    }

    // "Agregar otro domicilio": se valida el formulario y, si el cliente quiere, se guarda
    const valor = id => document.getElementById(id).value.trim();
    const nuevo = { etiqueta: valor('entregaEtiqueta'), direccion: valor('entregaDireccion'), comuna: valor('entregaComuna'), telefono: valor('entregaTelefono') };
    if (nuevo.direccion.length < 5) return { error: 'Indica la dirección para la entrega a domicilio.' };
    if (nuevo.comuna.length < 2) return { error: 'Indica la comuna de la entrega.' };
    if (nuevo.telefono.replace(/\D/g, '').length < 8) return { error: 'Indica un teléfono de contacto válido para el repartidor.' };
    return {
        tipo_entrega: 'domicilio', direccion: `${nuevo.direccion}, ${nuevo.comuna}`, telefono: nuevo.telefono,
        nuevoDomicilio: document.getElementById('entregaGuardar').checked ? nuevo : null
    };
}

async function guardarDomicilio(nuevo, token) {
    try {
        const response = await fetch(`${API_GATEWAY}/clients/direcciones`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify(nuevo)
        });
        if (response.ok) {
            ['entregaEtiqueta', 'entregaDireccion', 'entregaComuna', 'entregaTelefono'].forEach(id => document.getElementById(id).value = '');
            const guardada = await response.json();
            await cargarDirecciones();
            document.getElementById('entregaDireccionSel').value = String(guardada.id);
            actualizarSelectorDomicilio();
        }
    } catch (error) { /* guardar es un extra: el pedido sigue igual */ }
}

async function confirmarCompra() {
    if (carrito.length === 0) return mostrarAlerta("Tu carrito está vacío. ¡Agrega hamburguesas primero!");
    
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) {
        mostrarAlerta("Atención: Debes iniciar sesión para armar un pedido web.");
        const modalLoginEl = document.getElementById('modalLogin');
        if (modalLoginEl) new bootstrap.Modal(modalLoginEl).show();
        return;
    }

    const entrega = leerDatosEntrega();
    if (entrega.error) return mostrarAlerta(entrega.error);

    const itemsPedido = [...carrito];
    const totalPedido = itemsPedido.reduce((sum, item) => sum + (item.precio * item.cantidad), 0);
    const correoCliente = localStorage.getItem('bb_correo');

    // Se abre aquí, dentro del clic, para que el navegador no bloquee la pestaña
    const ventanaPago = abrirPestanaPago();

    try {
        if (entrega.nuevoDomicilio) await guardarDomicilio(entrega.nuevoDomicilio, token);

        // Paso 1: Crear orden en Orders Service (estado: pendiente_pago)
        const response = await fetch(`${API_GATEWAY}/orders/pedidos`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({
                cliente_correo: correoCliente,
                items: itemsPedido,
                total: totalPedido,
                tipo_entrega: entrega.tipo_entrega,
                direccion: entrega.direccion,
                telefono: entrega.telefono
            })
        });

        const data = await response.json();
        if (!response.ok) {
            if (ventanaPago) ventanaPago.close();
            return mostrarAlerta("Error al crear pedido: " + (data.detail || "No autorizado"));
        }

        // Si el servicio de pedidos no guardó el domicilio (p. ej. contenedor sin reconstruir), no se sigue al pago
        if (entrega.tipo_entrega === 'domicilio' && data.tipo_entrega !== 'domicilio') {
            if (ventanaPago) ventanaPago.close();
            return mostrarAlerta("El servidor no registró la entrega a domicilio, así que no se cobró nada. Avisa al equipo: el servicio de pedidos está desactualizado.");
        }

        localStorage.setItem('bb_ultima_venta_id', data.pedido_id);
        if (data.minutos_para_pagar) localStorage.setItem('bb_plazo', data.minutos_para_pagar);

        // Paso 2: Generar preferencia en Payments Service y redirigir a Mercado Pago
        await iniciarPagoMercadoPago(data.pedido_id, itemsPedido, totalPedido, ventanaPago);
    } catch (error) {
        if (ventanaPago) ventanaPago.close();
        mostrarAlerta("Error de red al conectar con el API Gateway.");
    }
}

function abrirPestanaPago() {
    const ventana = window.open('', '_blank');
    if (ventana) {
        ventana.opener = null;
        ventana.document.title = 'Mercado Pago';
        ventana.document.body.innerText = 'Conectando con Mercado Pago...';
    }
    return ventana; // null si el navegador bloqueó la ventana emergente
}

async function iniciarPagoMercadoPago(pedidoId, items, total, ventana = null) {
    if (!ventana) ventana = abrirPestanaPago();
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) {
        if (ventana) ventana.close();
        return mostrarAlerta("Debes iniciar sesión para procesar el pago.");
    }

    const backUrl = window.location.href.split('?')[0];

    try {
        const respPago = await fetch(`${API_GATEWAY}/payments/crear-preferencia`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({
                pedido_id: pedidoId,
                items: items,
                total: total,
                back_url: backUrl
            })
        });

        const dataPago = await respPago.json();
        if (respPago.ok && (dataPago.sandbox_init_point || dataPago.init_point)) {
            if (items.length) vaciarCarrito();
            const enlace = dataPago.sandbox_init_point || dataPago.init_point;
            if (ventana) {
                ventana.location.href = enlace;
                const plazo = localStorage.getItem('bb_plazo') || 5;
                mostrarAlerta(`Completa el pago en la pestaña de Mercado Pago. Tienes ${plazo} minutos: si no pagas, el pedido se anula y el stock se devuelve. Luego abre "Mis pedidos" para ver el estado.`);
            } else {
                window.location.href = enlace; // respaldo si se bloqueó la pestaña
            }
        } else {
            if (ventana) ventana.close();
            mostrarAlerta(
                `Orden #${pedidoId.slice(0, 8)} registrada como pendiente, pero falló la pasarela: ` +
                (dataPago.detail || "No se pudo obtener enlace de Mercado Pago")
            );
        }
    } catch (error) {
        if (ventana) ventana.close();
        mostrarAlerta("Error de conexión con el servicio de pagos (Puerto 8004).");
    }
}

async function verificarRetornoMercadoPago() {
    const params = new URLSearchParams(window.location.search);
    const paymentId = params.get('payment_id') || params.get('collection_id');
    const status = params.get('status') || params.get('collection_status');
    const pedidoId = params.get('external_reference') || localStorage.getItem('bb_ultima_venta_id');

    if (!params.has('status') && !params.has('collection_status')) return;
    if (!pedidoId) return;
    if (!paymentId || paymentId === 'null') {
        window.history.replaceState({}, document.title, window.location.pathname);
        return mostrarAlerta('El pago no se completó. Puedes reintentarlo desde "Mis pedidos".');
    }

    // Limpiar parámetros de la URL para evitar re-ejecución al recargar
    window.history.replaceState({}, document.title, window.location.pathname);

    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) return;

    if (status === 'approved') {
        try {
            const response = await fetch(`${API_GATEWAY}/payments/confirmar`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    pedido_id: pedidoId,
                    payment_id: paymentId,
                    status: status
                })
            });

            const data = await response.json();
            if (response.ok) {
                if (localStorage.getItem('bb_ultima_venta_id') === pedidoId) {
                    localStorage.removeItem('bb_ultima_venta_id');
                }
                mostrarAlerta(`¡Pago aprobado por Mercado Pago! (ID Pago: ${paymentId})\nOrden #${pedidoId.slice(0, 8)} actualizada a PAGADO.`);
                cargarMisPedidos();
            } else {
                mostrarAlerta("Aviso de verificación: " + (data.detail || "No se pudo confirmar el pago"));
            }
        } catch (error) {
            mostrarAlerta("Error de conexión al verificar el pago con el backend.");
        }
    } else if (status === 'pending' || status === 'in_process') {
        mostrarAlerta("Tu pago está en proceso en Mercado Pago. El pedido permanece pendiente de pago.");
    } else {
        mostrarAlerta(`El pago no fue aprobado (${status || 'cancelado'}). Puedes reintentarlo desde "Mis pedidos".`);
    }
}

async function anularCompra() {
    const ultimaVentaId = localStorage.getItem('bb_ultima_venta_id');
    if (!ultimaVentaId) {
        return mostrarAlerta("No tienes un pedido reciente registrado para anular.");
    }
    await anularPedidoPorId(ultimaVentaId);
}

async function anularPedidoPorId(pedidoId) {
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) {
        return mostrarAlerta("Debes iniciar sesión para anular un pedido.");
    }

    const motivo = prompt("Anulación de pedido. Indique el motivo:");
    if (!motivo || motivo.trim().length < 3) {
        return mostrarAlerta("Operación cancelada. El motivo debe tener al menos 3 caracteres.");
    }

    try {
        const response = await fetch(`${API_GATEWAY}/orders/pedidos/${pedidoId}/anular`, {
            method: 'PUT',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ motivo: motivo.trim() })
        });

        const data = await response.json();
        if (response.ok) {
            if (localStorage.getItem('bb_ultima_venta_id') === pedidoId) {
                localStorage.removeItem('bb_ultima_venta_id');
            }
            mostrarAlerta(`Pedido anulado exitosamente.\nMotivo registrado: ${motivo}`);
            cargarMisPedidos();
        } else {
            const detalle = Array.isArray(data.detail)
                ? data.detail.map(d => d.msg).join(", ")
                : data.detail;
            mostrarAlerta("Error al anular: " + (detalle || "No se pudo anular el pedido"));
        }
    } catch (error) {
        mostrarAlerta("Error de conexión con el API Gateway.");
    }
}

async function cargarMisPedidos(sincronizar = true) {
    const cuerpo = document.getElementById('cuerpoMisPedidos');
    if (!cuerpo) return;

    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) {
        cuerpo.className = 'modal-body text-center py-5';
        cuerpo.innerHTML = `
            <span class="fs-1 d-block mb-3">🔒</span>
            <p class="text-white fs-5 mb-0 fw-bold">Inicia sesión para ver tus pedidos</p>
            <small class="text-light">Necesitas estar autenticado para consultar tu historial.</small>`;
        return;
    }

    cuerpo.className = 'modal-body text-center py-4';
    cuerpo.innerHTML = `<p class="text-warning mb-0">Cargando tus pedidos...</p>`;

    try {
        const response = await fetch(`${API_GATEWAY}/orders/mis-pedidos`, {
            headers: { 'Authorization': `Bearer ${token}` }
        });

        const data = await response.json();
        if (!response.ok) {
            cuerpo.innerHTML = `<p class="text-danger mb-0">${data.detail || 'Error al cargar pedidos'}</p>`;
            return;
        }

        const pedidos = data.pedidos || [];

        const pendientes = pedidos.filter(p => p.estado === 'pendiente_pago');
        if (sincronizar && pendientes.length) {
            await Promise.all(pendientes.map(p =>
                fetch(`${API_GATEWAY}/payments/sincronizar`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
                    body: JSON.stringify({ pedido_id: p.id })
                }).catch(() => null)
            ));
            return cargarMisPedidos(false);
        }
        if (pedidos.length === 0) {
            cuerpo.className = 'modal-body text-center py-5';
            cuerpo.innerHTML = `
                <img src="pedidovacio.png" alt="Sin pedidos registrados" class="img-fluid mb-3" style="max-width: 150px;">
                <p class="text-white fs-5 mb-0 fw-bold">Aún no tienes pedidos registrados...</p>
                <small class="text-light">Tus compras confirmadas aparecerán aquí.</small>`;
            return;
        }

        cuerpo.className = 'modal-body text-start';
        cuerpo.innerHTML = pedidos.map(tarjetaPedido).join('');
        iniciarCuentasRegresivas();
    } catch (error) {
        cuerpo.innerHTML = `<p class="text-danger mb-0">Error de conexión con el API Gateway.</p>`;
    }
}


// ---------- Utilidades ----------
function esc(valor) {
    return String(valor ?? '').replace(/[&<>"']/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
}

function formatoFecha(iso) {
    return iso ? new Date(iso).toLocaleString('es-CL', { dateStyle: 'short', timeStyle: 'short' }) : '—';
}

function estrellas(n) {
    return '★'.repeat(n) + '☆'.repeat(5 - n);
}

const ETIQUETAS_ESTADO = {
    pendiente_pago: ['bg-warning text-dark', 'pendiente de pago'],
    pagado: ['bg-success text-white', 'pagado'],
    anulado: ['bg-danger text-white', 'anulado'],
    reembolsado: ['bg-info text-dark', 'reembolsado']
};

const ETIQUETAS_ENTREGA = {
    preparando: ['bg-warning text-dark', '👨‍🍳 preparando'],
    en_camino: ['bg-primary text-white', '🛵 en camino'],
    entregado: ['bg-success text-white', '✅ entregado']
};

function badgeEntrega(estado) {
    const [clase, texto] = ETIQUETAS_ENTREGA[estado] || ['bg-secondary text-white', estado];
    return `<span class="badge ${clase} text-uppercase px-3 py-2">${esc(texto)}</span>`;
}

function textoTipoEntrega(p) {
    return p.tipo_entrega === 'domicilio' ? '🛵 Domicilio' : '🏪 Retiro en local';
}

function badgeEstado(estado) {
    const [clase, texto] = ETIQUETAS_ESTADO[estado] || ['bg-secondary text-white', estado];
    return `<span class="badge ${clase} text-uppercase px-3 py-2">${esc(texto)}</span>`;
}

function listaItems(items) {
    if (!items || !items.length) return '<li class="text-light">Pedido sin detalle</li>';
    return items.map(i => `
        <li class="d-flex justify-content-between">
            <span>${esc(i.cantidad)} × ${esc(i.nombre)}</span>
            <span>$${Number(i.precio * i.cantidad).toLocaleString('es-CL')}</span>
        </li>`).join('');
}

// ---------- Mis pedidos: tarjeta con desplegable ----------
function tarjetaPedido(p) {
    const esPendiente = p.estado === 'pendiente_pago';
    const esPagado = p.estado === 'pagado';
    const unidades = (p.items || []).reduce((suma, i) => suma + i.cantidad, 0);

    let acciones = '';
    if (esPendiente) {
        acciones = `
            <div class="d-flex gap-1 mt-2">
                <button class="btn btn-success btn-sm fw-bold" onclick="iniciarPagoMercadoPago('${esc(p.id)}', [], ${Number(p.total)})">Pagar</button>
                <button class="btn btn-outline-danger btn-sm fw-bold" onclick="anularPedidoPorId('${esc(p.id)}')">Anular</button>
            </div>`;
    } else if (esPagado && p.estado_entrega !== 'entregado' && !(p.reembolso && p.reembolso.estado === 'pendiente')) {
        const reintento = p.reembolso && p.reembolso.estado === 'rechazado';
        acciones = `
            <button class="btn btn-outline-warning btn-sm fw-bold mt-2" onclick="solicitarReembolso('${esc(p.id)}')">${reintento ? 'Volver a solicitar reembolso' : 'Solicitar reembolso'}</button>`;
    }

    let extra = '';
    if (esPendiente && p.expira_en) {
        extra = `<p class="small mb-2 text-warning">⏱ Tiempo para pagar: <strong class="cuenta-regresiva" data-expira="${esc(p.expira_en)}">--:--</strong></p>`;
    }
    extra += `<p class="small mb-2"><strong>Entrega:</strong> ${textoTipoEntrega(p)}` +
        (p.tipo_entrega === 'domicilio' && p.direccion ? ` · ${esc(p.direccion)}` : '') + `</p>`;
    if (esPagado && p.estado_entrega) {
        extra += `<p class="small mb-2"><strong>Seguimiento:</strong> ${badgeEntrega(p.estado_entrega)}</p>`;
    }
    if (p.reembolso && p.reembolso.estado === 'pendiente') {
        extra += `<p class="small mb-2 text-warning">⏳ <strong>Reembolso solicitado:</strong> el local lo está revisando. Motivo: ${esc(p.reembolso.motivo)}</p>`;
    } else if (p.reembolso && p.reembolso.estado === 'rechazado') {
        extra += `<p class="small mb-2 text-danger">❌ <strong>Reembolso rechazado:</strong> ${esc(p.reembolso.nota)}</p>`;
    } else if (p.reembolso && p.reembolso.estado === 'aprobado' && p.reembolso.nota) {
        extra += `<p class="small mb-2"><strong>Nota del local:</strong> ${esc(p.reembolso.nota)}</p>`;
    }
    if (p.motivo && (p.estado === 'anulado' || p.estado === 'reembolsado')) {
        extra += `<p class="small mb-2"><strong>Motivo:</strong> ${esc(p.motivo)}</p>`;
    }

    let resena = '';
    if (esPagado && p.resena) {
        resena = `<div class="mt-2 small"><strong>Tu reseña:</strong> <span class="text-warning">${estrellas(p.resena.calificacion)}</span> ${esc(p.resena.comentario)}</div>`;
    } else if (esPagado) {
        resena = `
            <div class="mt-3 border-top border-secondary pt-2">
                <label class="form-label small mb-1" for="res-cal-${esc(p.id)}">Deja tu reseña</label>
                <div class="d-flex gap-2 mb-2">
                    <select id="res-cal-${esc(p.id)}" class="form-select form-select-sm bg-dark text-white border-secondary w-auto">
                        <option value="5">★★★★★ (5)</option><option value="4">★★★★ (4)</option>
                        <option value="3">★★★ (3)</option><option value="2">★★ (2)</option><option value="1">★ (1)</option>
                    </select>
                    <input id="res-com-${esc(p.id)}" maxlength="300" class="form-control form-control-sm bg-dark text-white border-secondary" placeholder="Cuéntanos cómo estuvo (opcional)">
                    <button class="btn btn-warning btn-sm fw-bold text-dark" onclick="enviarResena('${esc(p.id)}')">Publicar</button>
                </div>
            </div>`;
    }

    return `
    <div class="card bg-secondary text-white mb-2 border-0">
        <div class="card-body py-2">
            <div class="d-flex justify-content-between align-items-center">
                <div>
                    <h6 class="card-title text-warning mb-1">Orden #${esc(p.id.slice(0, 8))}...</h6>
                    <p class="card-text small mb-0"><strong>Total:</strong> $${Number(p.total).toLocaleString('es-CL')} · ${unidades} producto(s)</p>
                    <p class="card-text small mb-0">${formatoFecha(p.creado_en)}</p>
                </div>
                <div class="d-flex flex-column align-items-end">
                    ${badgeEstado(p.estado)}
                    ${esPagado && p.estado_entrega ? `<span class="mt-1">${badgeEntrega(p.estado_entrega)}</span>` : ''}
                    ${p.reembolso && p.reembolso.estado === 'pendiente' ? '<span class="badge bg-info text-dark text-uppercase px-3 py-2 mt-1">reembolso en revisión</span>' : ''}
                    <button class="btn btn-link btn-sm text-white p-0 mt-1" type="button"
                         data-bs-toggle="collapse" data-bs-target="#detalle-${esc(p.id)}" aria-expanded="false">
                     Ver detalle ▾
                 </button>
             </div>
         </div>
         <div class="collapse mt-2" id="detalle-${esc(p.id)}">
             <div class="border-top border-light pt-2">
                 <p class="small mb-1"><strong>ID completo:</strong> ${esc(p.id)}</p>
                 <ul class="list-unstyled small mb-2">${listaItems(p.items)}</ul>
                 ${extra}
                 ${acciones}
                 ${resena}
             </div>
         </div>
    </div>`;
}

let temporizadorPedidos = null;
function iniciarCuentasRegresivas() {
    clearInterval(temporizadorPedidos);
    const actualizar = () => {
        const cuentas = document.querySelectorAll('.cuenta-regresiva');
        let vencido = false;
        cuentas.forEach(el => {
            const falta = Math.floor((new Date(el.dataset.expira) - Date.now()) / 1000);
            if (falta <= 0) { vencido = true; return; }
            el.innerText = `${String(Math.floor(falta / 60)).padStart(2, '0')}:${String(falta % 60).padStart(2, '0')}`;
        });
        if (vencido) {
            clearInterval(temporizadorPedidos);
            setTimeout(() => cargarMisPedidos(false), 1500); // el servidor anula y devuelve el stock
        }
    };
    actualizar();
    if (document.querySelector('.cuenta-regresiva')) temporizadorPedidos = setInterval(actualizar, 1000);
}

function mensajeError(data, porDefecto) {
    if (Array.isArray(data.detail)) return data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join(', ');
    return data.detail || porDefecto;
}

async function solicitarReembolso(pedidoId) {
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) return mostrarAlerta("Debes iniciar sesión para solicitar un reembolso.");
    const motivo = prompt("Solicitud de reembolso. Cuéntanos el motivo:");
    if (!motivo || motivo.trim().length < 3) {
        return mostrarAlerta("Operación cancelada. El motivo debe tener al menos 3 caracteres.");
    }
    try {
        const response = await fetch(`${API_GATEWAY}/orders/pedidos/${encodeURIComponent(pedidoId)}/reembolso`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ motivo: motivo.trim() })
        });
        const data = await response.json();
        if (response.ok) {
            mostrarAlerta("Solicitud enviada. El local la revisará y verás la respuesta en \"Mis pedidos\".");
            cargarMisPedidos(false);
        } else {
            mostrarAlerta("No se pudo solicitar el reembolso: " + mensajeError(data, "Error desconocido"));
        }
    } catch (error) {
        mostrarAlerta("Error de conexión con el API Gateway.");
    }
}

async function enviarResena(pedidoId) {
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) return mostrarAlerta("Debes iniciar sesión para publicar una reseña.");
    const calificacion = Number(document.getElementById(`res-cal-${pedidoId}`).value);
    const comentario = document.getElementById(`res-com-${pedidoId}`).value.trim();
    try {
        const response = await fetch(`${API_GATEWAY}/orders/resenas`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ pedido_id: pedidoId, calificacion, comentario })
        });
        const data = await response.json();
        if (response.ok) {
            mostrarAlerta("¡Gracias! Tu reseña fue publicada.");
            cargarMisPedidos(false);
        } else {
            mostrarAlerta("No se pudo publicar la reseña: " + mensajeError(data, "error desconocido"));
        }
    } catch (error) {
        mostrarAlerta("Error de conexión con el API Gateway.");
    }
}

// ---------- Reseñas ----------
async function cargarResenas() {
    const cuerpo = document.getElementById('cuerpoResenas');
    if (!cuerpo) return;
    cuerpo.innerHTML = '<p class="text-warning text-center mb-0">Cargando reseñas...</p>';
    try {
        const response = await fetch(`${API_GATEWAY}/orders/resenas`);
        const data = await response.json();
        if (!response.ok) {
            cuerpo.innerHTML = `<p class="text-danger mb-0">${esc(mensajeError(data, 'Error al cargar reseñas'))}</p>`;
            return;
        }
        if (!data.total) {
            cuerpo.innerHTML = `
                <div class="text-center py-4">
                    <p class="fs-5 text-white fw-bold mb-1">Aún no hay reseñas publicadas</p>
                    <small class="text-light">¡Sé el primero en dejar tu opinión tras completar una compra!</small>
                </div>`;
            return;
        }
        cuerpo.innerHTML = `
            <div class="bg-dark border border-secondary rounded p-3 mb-4 text-center">
                <span class="text-warning fs-4 me-2">${estrellas(Math.round(data.promedio))}</span>
                <strong class="fs-4 text-white">${data.promedio}</strong> <span class="text-light">/ 5</span>
                <div class="small text-light mt-1">Basado en ${data.total} reseña(s) verificada(s)</div>
            </div>
            ${data.resenas.map(r => `
                <div class="card bg-dark text-white border-secondary mb-3">
                    <div class="card-body py-3">
                        <div class="d-flex justify-content-between align-items-center mb-1">
                            <strong class="text-warning">${esc(r.autor)}</strong>
                            <span class="text-warning">${estrellas(r.calificacion)}</span>
                        </div>
                        <p class="mb-1">${esc(r.comentario) || '<em class="text-secondary">Sin comentario adicional</em>'}</p>
                        <small class="text-secondary">${formatoFecha(r.fecha)}</small>
                    </div>
                </div>`).join('')}`;
    } catch (error) {
        cuerpo.innerHTML = '<p class="text-danger mb-0">Error de conexión con el API Gateway.</p>';
    }
}

// ---------- Panel de staff ----------
// Siguiente paso del seguimiento según el tipo de entrega (el servidor valida lo mismo)
function accionesEntregaStaff(p) {
    if (p.estado !== 'pagado' || !p.estado_entrega) {
        const motivo = p.reembolso && p.reembolso.estado === 'aprobado' ? `<div class="small text-info">Reembolso aprobado</div>` : '';
        return `<span class="small text-muted">—</span>${motivo}`;
    }
    if (p.reembolso && p.reembolso.estado === 'pendiente') {
        // Mientras se decide el reembolso no se avanza la entrega
        return `${badgeEntrega(p.estado_entrega)}
            <div class="small text-warning mt-1">💬 <strong>Pide reembolso:</strong> ${esc(p.reembolso.motivo)}</div>
            <div class="d-flex gap-1 mt-1">
                <button class="btn btn-success btn-sm fw-bold py-0" type="button" onclick="resolverReembolso('${esc(p.id)}', 'aprobar')">Aprobar</button>
                <button class="btn btn-outline-danger btn-sm fw-bold py-0" type="button" onclick="resolverReembolso('${esc(p.id)}', 'rechazar')">Rechazar</button>
            </div>`;
    }
    const siguiente = p.estado_entrega === 'preparando'
        ? (p.tipo_entrega === 'domicilio' ? ['en_camino', 'Marcar en camino'] : ['entregado', 'Marcar entregado'])
        : p.estado_entrega === 'en_camino' ? ['entregado', 'Marcar entregado'] : null;
    const boton = siguiente
        ? `<button class="btn btn-warning btn-sm fw-bold text-dark mt-1" type="button"
               onclick="actualizarEstadoEntrega('${esc(p.id)}', '${siguiente[0]}')">${siguiente[1]}</button>`
        : '';
    return `${badgeEntrega(p.estado_entrega)}<br>${boton}`;
}

async function resolverReembolso(pedidoId, accion) {
    const token = localStorage.getItem('bb_token');
    if (!token) return mostrarAlerta('Debes iniciar sesión como staff.');
    let nota = null;
    if (accion === 'aprobar') {
        if (!confirm('¿Aprobar el reembolso? Se devuelve el dinero por Mercado Pago, el pedido queda anulado y los productos vuelven al stock.')) return;
    } else {
        nota = prompt('Motivo del rechazo (lo verá el cliente):');
        if (!nota || nota.trim().length < 3) return mostrarAlerta('El rechazo necesita un motivo de al menos 3 caracteres.');
        nota = nota.trim();
    }
    try {
        const response = await fetch(`${API_GATEWAY}/orders/admin/pedidos/${encodeURIComponent(pedidoId)}/reembolso`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ accion, nota })
        });
        const data = await response.json();
        if (!response.ok) return mostrarAlerta('No se pudo resolver la solicitud: ' + mensajeError(data, 'Error desconocido'));
        mostrarAlerta(accion === 'aprobar'
            ? 'Reembolso aprobado: pedido anulado, dinero devuelto y stock repuesto.' + (data.aviso ? `\n${data.aviso}` : '')
            : 'Solicitud rechazada. El cliente verá el motivo.');
        cargarPanelStaff();
    } catch (error) {
        mostrarAlerta('Error de red al conectar con el API Gateway.');
    }
}

async function actualizarEstadoEntrega(pedidoId, estado) {
    const token = localStorage.getItem('bb_token');
    if (!token) return mostrarAlerta('Debes iniciar sesión como staff.');
    try {
        const response = await fetch(`${API_GATEWAY}/orders/admin/pedidos/${encodeURIComponent(pedidoId)}/estado`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json', 'Authorization': `Bearer ${token}` },
            body: JSON.stringify({ estado })
        });
        const data = await response.json();
        if (!response.ok) return mostrarAlerta('No se pudo actualizar: ' + mensajeError(data, 'Error desconocido'));
        cargarPanelStaff();
    } catch (error) {
        mostrarAlerta('Error de red al conectar con el API Gateway.');
    }
}

async function cargarPanelStaff() {
    const cuerpo = document.getElementById('cuerpoStaff');
    if (!cuerpo) return;
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token || localStorage.getItem('bb_rol') !== 'staff') {
        cuerpo.innerHTML = '<p class="text-danger mb-0">Esta sección es solo para el personal.</p>';
        return;
    }
    const filtro = document.getElementById('filtroEstadoStaff');
    const valorFiltro = filtro ? filtro.value : '';
    // "entrega:<estado>" filtra por seguimiento de entrega (solo existe en pedidos pagados)
    const filtroEntrega = valorFiltro.startsWith('entrega:') ? valorFiltro.slice(8) : '';
    const filtroReembolso = valorFiltro === 'reembolso:pendiente';  // solicitudes por revisar
    const estado = (filtroEntrega || filtroReembolso) ? 'pagado' : valorFiltro;
    cuerpo.innerHTML = '<p class="text-warning text-center mb-0">Cargando...</p>';
    try {
        const cabeceras = { 'Authorization': `Bearer ${token}` };
        const [respPedidos, respStock] = await Promise.all([
            fetch(`${API_GATEWAY}/orders/admin/pedidos${estado ? `?estado=${encodeURIComponent(estado)}` : ''}`, { headers: cabeceras }),
            fetch(`${API_GATEWAY}/inventory/productos`)
        ]);
        const pedidos = await respPedidos.json();
        const stock = await respStock.json();
        if (!respPedidos.ok) {
            cuerpo.innerHTML = `<p class="text-danger mb-0">${esc(mensajeError(pedidos, 'No autorizado'))}</p>`;
            return;
        }
        const listaPedidos = pedidos.pedidos.filter(p =>
            (!filtroEntrega || p.estado_entrega === filtroEntrega) &&
            (!filtroReembolso || (p.reembolso && p.reembolso.estado === 'pendiente')));
        const filas = listaPedidos.map(p => `
            <tr>
                <td class="small text-break">${esc(p.id)}</td>
                <td class="small">${esc(p.cliente_correo)}</td>
                <td>${badgeEstado(p.estado)}</td>
                <td class="small">${textoTipoEntrega(p)}${p.tipo_entrega === 'domicilio' ? `<br>${esc(p.direccion)}<br>☎ ${esc(p.telefono)}` : ''}</td>
                <td>${accionesEntregaStaff(p)}</td>
                <td class="text-end">$${Number(p.total).toLocaleString('es-CL')}</td>
                <td class="small">${formatoFecha(p.creado_en)}</td>
                <td class="small">${(p.items || []).map(i => `${esc(i.cantidad)}× ${esc(i.nombre)}`).join('<br>')}</td>
                <td class="text-end">
                    <button class="btn btn-outline-warning btn-sm py-0 px-2" type="button"
                        data-bs-toggle="collapse" data-bs-target="#staff-gql-row-${esc(p.id)}"
                        onclick="cargarResumenGraphQL('${esc(p.id)}', 'gql-resumen-staff-${esc(p.id)}')">
                        Detalle
                    </button>
                </td>
            </tr>
            <tr class="collapse" id="staff-gql-row-${esc(p.id)}">
                <td colspan="9" class="p-2 border-0">
                    <div id="gql-resumen-staff-${esc(p.id)}"></div>
                </td>
            </tr>`).join('');
        const filasStock = (stock.productos || []).map(pr => `
            <tr><td>${esc(pr.nombre)}</td><td class="text-end ${pr.stock <= 3 ? 'text-danger fw-bold' : ''}">${esc(pr.stock)}</td></tr>`).join('');
        cuerpo.innerHTML = `
            <h6 class="text-warning">Pedidos (${listaPedidos.length})</h6>
            <div class="table-responsive mb-4" style="max-height: 320px; overflow-y: auto;">
                <table class="table table-dark table-sm align-middle mb-0">
                    <thead><tr><th>ID</th><th>Cliente</th><th>Pago</th><th>Entrega</th><th>Seguimiento</th><th class="text-end">Total</th><th>Fecha</th><th>Detalle</th><th class="text-end">Auditoría</th></tr></thead>
                    <tbody>${filas || '<tr><td colspan="9" class="text-center">Sin pedidos</td></tr>'}</tbody>
                </table>
            </div>
            <h6 class="text-warning">Stock del inventario</h6>
            <div class="table-responsive" style="max-height: 240px; overflow-y: auto;">
                <table class="table table-dark table-sm mb-0">
                    <thead><tr><th>Producto</th><th class="text-end">Stock</th></tr></thead>
                    <tbody>${filasStock}</tbody>
                </table>
            </div>`;
    } catch (error) {
        cuerpo.innerHTML = '<p class="text-danger mb-0">Error de conexión con el API Gateway.</p>';
    }
}

function actualizarMisReservasUI() {
    const cuerpoMisReservas = document.getElementById('cuerpoMisReservas');
    if (!cuerpoMisReservas) return;

    if (misReservas.length === 0) {
        cuerpoMisReservas.innerHTML = `
            <span class="fs-1 d-block mb-3">📅</span>
            <p class="text-white fs-5 mb-0 fw-bold">Aún no tienes reservas activas...</p>
            <small class="text-light">Tus próximas visitas aparecerán aquí.</small>`;
        cuerpoMisReservas.classList.add('py-5', 'text-center');
        cuerpoMisReservas.classList.remove('text-start');
    } else {
        cuerpoMisReservas.innerHTML = '';
        cuerpoMisReservas.classList.remove('py-5', 'text-center');
        cuerpoMisReservas.classList.add('text-start');
        
        misReservas.forEach((r, index) => {
            cuerpoMisReservas.innerHTML += `
                <div class="card bg-secondary text-white mb-2 border-0">
                    <div class="card-body py-2 d-flex justify-content-between align-items-center">
                        <div>
                            <h6 class="card-title text-warning mb-1">${r.localStr}</h6>
                            <p class="card-text small mb-0"><strong>A nombre de:</strong> ${r.nombre}</p>
                            <p class="card-text small mb-0"><strong>Fecha:</strong> ${r.fecha} a las ${r.hora}</p>
                            <p class="card-text small mb-0"><strong>Personas:</strong> ${r.personas}</p>
                        </div>
                        <button class="btn btn-outline-danger btn-sm fw-bold px-3 py-2 ms-2" onclick="eliminarReserva(${index})">Eliminar</button>
                    </div>
                </div>`;
        });
    }
}

function eliminarReserva(index) {
    misReservas.splice(index, 1);
    localStorage.setItem('bb_reservas', JSON.stringify(misReservas));
    actualizarMisReservasUI();
}

function abrirReservaDesdeSucursal(nombreSucursal, estado) {
    if (estado === 'lleno') {
        mostrarAlerta("Lo sentimos, no hay mesas disponibles.");
        return;
    }
    const modalSucursalesEl = document.getElementById('modalSucursales');
    if (modalSucursalesEl) bootstrap.Modal.getInstance(modalSucursalesEl).hide();
    document.getElementById('reservaLabel').innerText = `Reserva en Big Bite - ${nombreSucursal}`;
    document.getElementById('sucursalOculta').value = nombreSucursal;
    new bootstrap.Modal(document.getElementById('modalReserva')).show();
}

function mostrarAlerta(mensaje) {
    const textoElemento = document.getElementById('textoAlerta');
    if (textoElemento) {
        textoElemento.innerText = mensaje;
        const modalEl = document.getElementById('modalAlerta');
        if (modalEl) {
            modalEl.style.zIndex = '1080';
            const modalInstance = bootstrap.Modal.getOrCreateInstance(modalEl);
            modalInstance.show();

            setTimeout(() => {
                const backdrops = document.querySelectorAll('.modal-backdrop');
                if (backdrops.length > 1) {
                    backdrops[backdrops.length - 1].style.zIndex = '1075';
                }
            }, 10);
            return;
        }
    }
    alert(mensaje);
}

function esUsuarioStaff(token) {
    if (localStorage.getItem('bb_rol') === 'staff') return true;
    try {
        const payload = JSON.parse(atob(token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/')));
        return payload.rol === 'staff';
    } catch {
        return false;
    }
}

async function cargarResumenGraphQL(pedidoId, contenedorId = `gql-resumen-${pedidoId}`) {
    const contenedor = document.getElementById(contenedorId);
    const token = localStorage.getItem('bb_token');
    if (!contenedor || !token) return;

    if (!esUsuarioStaff(token)) {
        contenedor.innerHTML = '';
        return;
    }

    const reqId = generarRequestId();
    contenedor.innerHTML = `<div class="small text-warning">Consultando resumen agregado (GraphQL)...</div>`;

    const query = `
        query ResumenPedido($id: String!) {
            resumen_pedido(pedido_id: $id) {
                pedido_id
                estado
                total
                cliente { nombre correo }
                productos_detalle { nombre cantidad precio precio_actual stock_actual }
                avisos
            }
        }`;

    try {
        const response = await fetch(API_GRAPHQL, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`,
                'X-Request-ID': reqId
            },
            body: JSON.stringify({ query, variables: { id: pedidoId } })
        });

        const json = await response.json();
        if (json.errors && (!json.data || !json.data.resumen_pedido)) {
            contenedor.innerHTML = `<div class="alert alert-danger py-1 px-2 small mb-2">${esc(json.errors[0].message)}</div>`;
            return;
        }

        const res = json.data.resumen_pedido;
        const avisosHtml = (res.avisos && res.avisos.length)
            ? `<div class="alert alert-warning py-1 px-2 small mb-2 text-dark fw-bold">⚠️ Información parcial: ${res.avisos.map(esc).join(' · ')}</div>`
            : '';

        const clienteHtml = res.cliente
            ? `<div class="small mb-1"><strong>Titular:</strong> ${res.cliente.nombre === 'No disponible' ? '' : esc(res.cliente.nombre) + ' '}(${esc(res.cliente.correo)})</div>`
            : '';

        const detalleStockHtml = (res.productos_detalle || []).map(item => `
            <li class="d-flex justify-content-between text-light">
                <span>${esc(item.nombre)}</span>
                <span>Precio catálogo: ${item.precio_actual !== null ? '$' + Number(item.precio_actual).toLocaleString('es-CL') : 'N/D'} · Stock actual: ${item.stock_actual !== null ? esc(item.stock_actual) : 'N/D'}</span>
            </li>`).join('');

        contenedor.innerHTML = `
            <div class="bg-dark border border-warning rounded p-2 mb-2">
                <div class="d-flex justify-content-between align-items-center mb-1">
                    <span class="small fw-bold text-warning">Resumen agregado (GraphQL)</span>
                    <span class="badge bg-secondary" style="font-size: 0.7rem;">ID corr: ${esc(reqId.slice(0, 8))}</span>
                </div>
                ${avisosHtml}
                ${clienteHtml}
                <ul class="list-unstyled small mb-0">${detalleStockHtml}</ul>
            </div>`;
    } catch (error) {
        contenedor.innerHTML = `<div class="small text-danger mb-2">GraphQL Gateway no disponible.</div>`;
    }
}

document.addEventListener('DOMContentLoaded', () => {
    const panel = document.getElementById('carritoPanel');
    if (panel) panel.addEventListener('show.bs.offcanvas', () => {
        if (document.getElementById('entregaDomicilio')?.checked) cargarDirecciones();
    });
});
