<!-- Modal Reserva -->
<div class="modal fade" id="modalReserva" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold" id="reservaLabel">Reserva tu mesa</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <form id="formReserva">
                    <input type="hidden" id="sucursalOculta" value="General">
                    <div class="mb-3"><label class="form-label">A nombre de:</label><input type="text" class="form-control bg-dark text-white border-secondary" id="reservaNombre" required></div>
                    <div class="row">
                        <div class="col-6 mb-3"><label class="form-label">Fecha:</label><input type="date" class="form-control bg-dark text-white border-secondary" id="reservaFecha" required></div>
                        <div class="col-6 mb-3"><label class="form-label">Hora:</label><input type="time" class="form-control bg-dark text-white border-secondary" id="reservaHora" required></div>
                    </div>
                    <div class="mb-4"><label class="form-label">Personas:</label><input type="number" class="form-control bg-dark text-white border-secondary" id="reservaPersonas" min="1" value="2" required></div>
                    <button type="submit" class="btn btn-warning w-100 fw-bold">Confirmar Reserva</button>
                </form>
            </div>
        </div>
    </div>
</div>

<!-- Modal Mis Reservas -->
<div class="modal fade" id="modalMisReservas" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary"><h5 class="modal-title text-warning fw-bold">Mis Reservas</h5><button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button></div>
            <div class="modal-body text-center py-5" id="cuerpoMisReservas">
                <span class="fs-1 d-block mb-3 text-secondary">📅</span>
                <p class="text-muted fs-5 mb-0">Aún no tienes reservas activas...</p>
                <small class="text-secondary">Tus próximas visitas aparecerán aquí.</small>
            </div>
        </div>
    </div>
</div>

<!-- Modal Login / Registro -->
<div class="modal fade" id="modalLogin" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered modal-lg">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary"><h5 class="modal-title text-warning fw-bold">👤 Acceso y Registro</h5><button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button></div>
            <div class="modal-body">
                <ul class="nav nav-tabs mb-3 border-secondary">
                    <li class="nav-item"><a class="nav-link active text-warning bg-dark border-secondary" data-bs-toggle="tab" href="#tabLogin">Iniciar Sesión</a></li>
                    <li class="nav-item"><a class="nav-link text-light border-secondary" data-bs-toggle="tab" href="#tabRegistro">Nuevo Registro</a></li>
                </ul>
                <div class="tab-content">
                    <!-- Login -->
                    <div class="tab-pane fade show active" id="tabLogin">
                        <form id="formLogin">
                            <div class="mb-3"><label class="form-label">Correo Electrónico:</label><input type="email" id="logCorreo" class="form-control bg-dark text-white border-secondary" required></div>
                            <div class="mb-3"><label class="form-label">Contraseña:</label><input type="password" id="logPass" class="form-control bg-dark text-white border-secondary" required></div>
                            <button type="submit" class="btn btn-warning w-100 fw-bold">Ingresar</button>
                        </form>
                    </div>
                    <!-- Registro -->
                    <div class="tab-pane fade" id="tabRegistro">
                        <form id="formRegistro">
                            <div class="row">
                                <div class="col-md-12 mb-2"><label class="form-label small">Nombre Completo:</label><input type="text" id="regNombre" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-12 mb-2"><label class="form-label small">Dirección Exacta:</label><input type="text" id="regDireccion" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Comuna:</label><input type="text" id="regComuna" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Provincia:</label><input type="text" id="regProvincia" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Región:</label><input type="text" id="regRegion" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Fecha Nacimiento:</label><input type="date" id="regFechaNac" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Sexo:</label><select id="regSexo" class="form-select form-select-sm bg-dark text-white border-secondary"><option>Masculino</option><option>Femenino</option><option>Otro</option></select></div>
                                <div class="col-md-4 mb-2"><label class="form-label small">Teléfono:</label><input type="tel" id="regTelefono" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-6 mb-3"><label class="form-label small text-warning">Correo:</label><input type="email" id="regCorreo" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                                <div class="col-md-6 mb-3"><label class="form-label small text-warning">Contraseña:</label><input type="password" id="regPass" class="form-control form-control-sm bg-dark text-white border-secondary" required></div>
                            </div>
                            <button type="submit" class="btn btn-info w-100 fw-bold text-dark">Crear Cuenta</button>
                        </form>
                    </div>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- Modal Cerrar Sesión -->
<div class="modal fade" id="modalLogout" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold">Cerrar Sesión</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body text-center py-4">
                <p class="fs-5 mb-4">¿Estás seguro de que deseas cerrar sesion?</p>
                <button type="button" class="btn btn-outline-secondary px-4 me-2 fw-bold" data-bs-dismiss="modal">Cancelar</button>
                <button type="button" class="btn btn-danger px-4 fw-bold" onclick="cerrarSesion()">Sí, cerrar sesión</button>
            </div>
        </div>
    </div>
</div>

<!-- Panel Carrito -->
<div class="offcanvas offcanvas-end bg-dark text-white" tabindex="-1" id="carritoPanel" style="width: 400px;">
    <div class="offcanvas-header border-bottom border-secondary">
        <h5 class="offcanvas-title fw-bold">Tu Pedido</h5>
        <button type="button" class="btn-close btn-close-white" data-bs-dismiss="offcanvas"></button>
    </div>
    <div class="offcanvas-body d-flex flex-column">
        <ul id="lista-carrito" class="list-group list-group-flush mb-auto">
            <li class="list-group-item bg-dark text-muted text-center border-0 mt-5 pt-5">
                <p class="fs-5 mb-1 fw-bold text-white">Aún no has pedido nada...</p>
                <small class="text-light">¡Anímate a probar nuestras monstruosas hamburguesas!</small>
            </li>
        </ul>
        <div class="mt-3 border-top border-secondary pt-3" id="bloque-entrega">
            <p class="fw-bold mb-2">¿Cómo recibes tu pedido?</p>
            <div class="btn-group w-100 mb-2" role="group" aria-label="Tipo de entrega">
                <input type="radio" class="btn-check" name="tipoEntrega" id="entregaRetiro" value="retiro" autocomplete="off" checked onchange="actualizarTipoEntregaUI()">
                <label class="btn btn-outline-warning btn-sm fw-bold" for="entregaRetiro">🏪 Retiro en local</label>
                <input type="radio" class="btn-check" name="tipoEntrega" id="entregaDomicilio" value="domicilio" autocomplete="off" onchange="actualizarTipoEntregaUI()">
                <label class="btn btn-outline-warning btn-sm fw-bold" for="entregaDomicilio">🛵 A domicilio</label>
            </div>
            <div id="datos-domicilio" class="d-none">
                <style>#datos-domicilio .form-control::placeholder { color: #adb5bd; opacity: 1; }</style>
                <label for="entregaDireccionSel" class="form-label small fw-bold mb-1">Domicilio de entrega</label>
                <select id="entregaDireccionSel" class="form-select form-select-sm bg-dark text-white border-secondary mb-1" onchange="actualizarSelectorDomicilio()"></select>
                <div id="domicilio-guardado" class="small text-light mb-2"></div>
                <div id="form-nuevo-domicilio" class="d-none">
                    <label for="entregaEtiqueta" class="form-label small fw-bold mb-1">Nombre del domicilio (opcional)</label>
                    <input id="entregaEtiqueta" type="text" maxlength="40" class="form-control form-control-sm bg-dark text-white border-secondary mb-2" placeholder="Ej: Casa de mi mamá, Trabajo">
                    <label for="entregaDireccion" class="form-label small fw-bold mb-1">Dirección</label>
                    <input id="entregaDireccion" type="text" maxlength="200" class="form-control form-control-sm bg-dark text-white border-secondary mb-2" placeholder="Ej: Av. Providencia 1234, depto 56" autocomplete="street-address">
                    <label for="entregaComuna" class="form-label small fw-bold mb-1">Comuna</label>
                    <input id="entregaComuna" type="text" maxlength="80" class="form-control form-control-sm bg-dark text-white border-secondary mb-2" placeholder="Ej: Providencia">
                    <label for="entregaTelefono" class="form-label small fw-bold mb-1">Teléfono de contacto</label>
                    <input id="entregaTelefono" type="tel" maxlength="20" class="form-control form-control-sm bg-dark text-white border-secondary mb-2" placeholder="Ej: +56 9 1234 5678" autocomplete="tel">
                    <div class="form-check mb-1">
                        <input class="form-check-input" type="checkbox" id="entregaGuardar" checked>
                        <label class="form-check-label small" for="entregaGuardar">Guardar este domicilio para próximas compras</label>
                    </div>
                </div>
                <div class="form-text text-light small">El repartidor te llamará al teléfono del domicilio elegido.</div>
            </div>
        </div>
        <div class="mt-3 border-top border-secondary pt-3">
            <h4 class="d-flex justify-content-between"><span>Total:</span><span class="text-warning">$<span id="total-carrito">0</span></span></h4>
            <div class="d-flex flex-column gap-2 mt-3">
                <div class="d-flex gap-2">
                    <button class="btn btn-outline-danger w-50 fw-bold py-2" onclick="vaciarCarrito()">Vaciar Todo</button>
                    <button class="btn btn-success w-50 fw-bold py-2" onclick="confirmarCompra()">Pagar Pedido</button>
                </div>
                <button class="btn btn-outline-secondary w-100 fw-bold py-2" onclick="anularCompra()">Anular Compra</button>
            </div>
        </div>
    </div>
</div>

<!-- Modal Sucursales -->
<div class="modal fade" id="modalSucursales" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold">Nuestras Sucursales</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body">
                <div class="d-grid gap-3">
                    <button class="btn btn-outline-warning text-start fs-5" onclick="abrirReservaDesdeSucursal('Providencia', 'disponible')">📍 Big Bite - Providencia <span class="badge bg-success float-end mt-1">Disponible</span></button>
                    <button class="btn btn-outline-danger text-start fs-5" onclick="abrirReservaDesdeSucursal('Ñuñoa', 'lleno')">📍 Big Bite - Ñuñoa <span class="badge bg-danger float-end mt-1">Lleno</span></button>
                    <button class="btn btn-outline-warning text-start fs-5" onclick="abrirReservaDesdeSucursal('Santiago Centro', 'disponible')">📍 Big Bite - Santiago Centro <span class="badge bg-success float-end mt-1">Disponible</span></button>
                </div>
            </div>
        </div>
    </div>
</div>

<!-- Modal de Alerta Personalizado -->
<div class="modal fade" id="modalAlerta" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered">
        <div class="modal-content bg-dark text-white border-secondary shadow-lg">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold">Big Bite - Aviso</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body text-center py-4">
                <p id="textoAlerta" class="fs-5 mb-0 text-light"></p>
            </div>
            <div class="modal-footer border-top border-secondary justify-content-center">
                <button type="button" class="btn btn-warning px-4 fw-bold text-dark" data-bs-dismiss="modal">Aceptar</button>
            </div>
        </div>
    </div>
</div>

<!-- Modal Mis Pedidos -->
<div class="modal fade" id="modalMisPedidos" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered modal-lg">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold">Mis Pedidos</h5>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body text-center py-5" id="cuerpoMisPedidos">
                <img src="pedidovacio.png" alt="Sin pedidos registrados" class="img-fluid mb-3" style="max-width: 150px;">
                <p class="text-white fs-5 mb-0 fw-bold">Aún no tienes pedidos registrados...</p>
                <small class="text-light">Tus compras confirmadas aparecerán aquí.</small>
            </div>
        </div>
    </div>
</div>

<!-- Modal Panel de Staff -->
<div class="modal fade" id="modalStaff" tabindex="-1" aria-hidden="true">
    <div class="modal-dialog modal-dialog-centered modal-xl">
        <div class="modal-content bg-dark text-white border-secondary">
            <div class="modal-header border-bottom border-secondary">
                <h5 class="modal-title text-warning fw-bold">Panel de staff</h5>
                <select id="filtroEstadoStaff" class="form-select form-select-sm bg-dark text-white border-secondary w-auto ms-auto me-3" onchange="cargarPanelStaff()">
                    <option value="">Todos los estados</option>
                    <option value="pendiente_pago">Pendiente de pago</option>
                    <option value="pagado">Pagado</option>
                    <option value="entrega:preparando">Por preparar</option>
                    <option value="entrega:en_camino">En camino</option>
                    <option value="entrega:entregado">Entregados</option>
                    <option value="reembolso:pendiente">Reembolsos por revisar</option>
                    <option value="anulado">Anulado</option>
                    <option value="reembolsado">Reembolsado</option>
                </select>
                <button type="button" class="btn-close btn-close-white" data-bs-dismiss="modal"></button>
            </div>
            <div class="modal-body" id="cuerpoStaff"></div>
        </div>
    </div>
</div>

<!-- FOOTER GLOBAL -->
<footer class="bg-brown text-white py-4 mt-auto">
    <div class="container text-center text-md-start">
        <div class="row align-items-center">
            <div class="col-md-4 text-center mb-3 mb-md-0">
                <span class="d-block mb-2 small text-uppercase fw-bold text-warning">Síguenos en</span>
                <a href="https://www.instagram.com/" target="_blank" class="text-white mx-2 fs-4 redes-link"><i class="bi bi-instagram"></i></a>
                <a href="https://www.facebook.com/" target="_blank" class="text-white mx-2 fs-4 redes-link"><i class="bi bi-facebook"></i></a>
                <a href="https://x.com/" target="_blank" class="text-white mx-2 fs-4 redes-link"><i class="bi bi-twitter-x"></i></a>
                <a href="https://tiktok.com/" target="_blank" class="text-white mx-2 fs-4 redes-link"><i class="bi bi-tiktok"></i></a>
            </div>
            <div class="col-md-4 text-center small mb-3 mb-md-0"><p class="mb-0">Términos y Condiciones<br>Benjamin Briones & Pablo Contreras<br></p></div>
            <div class="col-md-4 text-center small mb-3 mb-md-0"><p class="mb-0">Big Bite © 2026</p></div>
            <div class="col-md-4 text-center"><a href="../contacto.php" class="text-white fw-bold">CONTACTO</a></div>
        </div>
    </div>
</footer>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js"></script>
<script src="../app.js"></script>
<script src="../reembolsos.js"></script>
</body>
</html>