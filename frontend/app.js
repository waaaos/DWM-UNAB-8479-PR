const API_GATEWAY = 'http://localhost:8000/api';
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
                password: document.getElementById('regPass').value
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
}

function cerrarSesion() {
    localStorage.removeItem('bb_usuario');
    localStorage.removeItem('bb_nombre_usuario');
    localStorage.removeItem('bb_token');
    localStorage.removeItem('bb_correo');
    usuarioLogueado = false;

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

async function confirmarCompra() {
    if (carrito.length === 0) return mostrarAlerta("Tu carrito está vacío. ¡Agrega hamburguesas primero!");
    
    const token = localStorage.getItem('bb_token');
    if (!usuarioLogueado || !token) {
        mostrarAlerta("Atención: Debes iniciar sesión para armar un pedido web.");
        const modalLoginEl = document.getElementById('modalLogin');
        if (modalLoginEl) new bootstrap.Modal(modalLoginEl).show();
        return;
    }

    const itemsPedido = [...carrito];
    const totalPedido = itemsPedido.reduce((sum, item) => sum + (item.precio * item.cantidad), 0);
    const correoCliente = localStorage.getItem('bb_correo');

    // Se abre aquí, dentro del clic, para que el navegador no bloquee la pestaña
    const ventanaPago = abrirPestanaPago();

    try {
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
                total: totalPedido
            })
        });

        const data = await response.json();
        if (!response.ok) {
            if (ventanaPago) ventanaPago.close();
            return mostrarAlerta("Error al crear pedido: " + (data.detail || "No autorizado"));
        }

        localStorage.setItem('bb_ultima_venta_id', data.pedido_id);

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
                mostrarAlerta('Completa el pago en la pestaña de Mercado Pago. Luego abre "Mis pedidos" para ver el estado.');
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
                <span class="fs-1 d-block mb-3">🍔</span>
                <p class="text-white fs-5 mb-0 fw-bold">Aún no tienes pedidos registrados...</p>
                <small class="text-light">Tus compras confirmadas aparecerán aquí.</small>`;
            return;
        }

        cuerpo.className = 'modal-body text-start';
        cuerpo.innerHTML = pedidos.map(p => {
            const esPendiente = p.estado === 'pendiente_pago';
            const badgeClass = esPendiente
                ? 'bg-warning text-dark'
                : (p.estado === 'anulado' ? 'bg-danger text-white' : 'bg-success text-white');

            return `
            <div class="card bg-secondary text-white mb-2 border-0">
                <div class="card-body py-2 d-flex justify-content-between align-items-center">
                    <div>
                        <h6 class="card-title text-warning mb-1">Orden #${p.id.slice(0, 8)}...</h6>
                        <p class="card-text small mb-0"><strong>ID completo:</strong> ${p.id}</p>
                        <p class="card-text small mb-0"><strong>Total:</strong> $${Number(p.total).toLocaleString('es-CL')}</p>
                    </div>
                    <div class="d-flex flex-column align-items-end gap-1">
                        <span class="badge ${badgeClass} text-uppercase px-3 py-2">${p.estado.replace('_', ' ')}</span>
                        ${esPendiente ? `
                            <div class="d-flex gap-1 mt-1">
                                <button class="btn btn-success btn-sm fw-bold" onclick="iniciarPagoMercadoPago('${p.id}', [], ${p.total})">Pagar</button>
                                <button class="btn btn-outline-danger btn-sm fw-bold" onclick="anularPedidoPorId('${p.id}')">Anular</button>
                            </div>` : ''}
                    </div>
                </div>
            </div>`;
        }).join('');
    } catch (error) {
        cuerpo.innerHTML = `<p class="text-danger mb-0">Error de conexión con el API Gateway.</p>`;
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