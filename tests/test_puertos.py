import pytest

from transporte.puertos import PresupuestoSimple, RelojSimple


def test_reloj_dispara_en_orden_de_tiempo_y_luego_de_insercion():
    reloj, salida = RelojSimple(), []
    reloj.programar(5, lambda: salida.append("c"))
    reloj.programar(2, lambda: salida.append("a"))
    reloj.programar(2, lambda: salida.append("b"))
    reloj.avanzar_hasta(5)
    assert salida == ["a", "b", "c"] and reloj.ahora == 5


def test_reloj_rechaza_pasado_y_retroceso():
    reloj = RelojSimple()
    reloj.avanzar_hasta(3)
    with pytest.raises(ValueError):
        reloj.programar(2, lambda: None)
    with pytest.raises(ValueError):
        reloj.avanzar_hasta(1)


def test_presupuesto_distingue_disponible_y_reservado():
    p = PresupuestoSimple(100)
    t = p.reservar(60)
    assert (p.disponible, p.reservado) == (40, 60)
    p.liberar(t)
    assert (p.disponible, p.reservado) == (100, 0)
    t = p.reservar(30)
    p.confirmar(t)
    assert (p.disponible, p.reservado) == (70, 0)


def test_presupuesto_nunca_queda_negativo():
    p = PresupuestoSimple(50)
    with pytest.raises(ValueError):
        p.reservar(51)
    assert (p.disponible, p.reservado) == (50, 0)
    with pytest.raises(ValueError):
        p.confirmar(99)
