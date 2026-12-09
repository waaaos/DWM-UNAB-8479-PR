<?php $titulo = "BIG BITE - Reseñas"; include 'header.php'; ?>

<div class="container flex-grow-1 mt-4 mb-5">
    <div class="row justify-content-center">
        <div class="col-md-9 col-lg-8">
            <div class="section-box">
                <div class="d-flex flex-wrap justify-content-between align-items-center border-bottom border-secondary pb-3 mb-4 gap-2">
                    <div>
                        <h3 class="mb-1 text-warning fw-bold">RESEÑAS DE CLIENTES</h3>
                        <small class="text-light">Opiniones verificadas de quienes ya pidieron en Big Bite.</small>
                    </div>
                    <div class="d-flex gap-2">
                        <button type="button" class="btn btn-warning btn-sm fw-bold text-dark" data-bs-toggle="modal" data-bs-target="#modalMisPedidos" onclick="cargarMisPedidos()">
                            Calificar un pedido
                        </button>
                        <a href="../index.php" class="btn btn-outline-light btn-sm fw-bold">Volver</a>
                    </div>
                </div>

                <div id="cuerpoResenas">
                    <p class="text-warning text-center mb-0">Cargando reseñas...</p>
                </div>
            </div>
        </div>
    </div>
</div>

<?php include 'footer.php'; ?>