from tests.simulacion_comun import ejecutar
from transporte.invariantes import verificar_invariantes


def _revisar(t, presupuesto):
    fallos = verificar_invariantes(t, presupuesto)
    assert not fallos, fallos


def test_escenarios_aleatorios_no_violan_invariantes_tras_cada_evento():
    for semilla in range(150):
        ejecutar(semilla, despues_de_cada_evento=_revisar)


def test_el_verificador_detecta_una_torre_sobreocupada():
    from tests.conftest import grafo_basico
    from transporte.puertos import RelojSimple
    from transporte.servicio import Transporte

    t = Transporte(grafo_basico(), RelojSimple(), ["T1"])
    for i in (1, 2, 3, 4):
        t.torres["T1"]._ocupantes.add(i)  # break the rule on purpose
    assert any("supera 3" in f for f in verificar_invariantes(t))


def test_el_verificador_detecta_un_puente_incoherente():
    from tests.conftest import grafo_basico
    from transporte.puertos import RelojSimple
    from transporte.servicio import Transporte

    t = Transporte(grafo_basico(), RelojSimple(), ["T1"])
    t.ge._caminos["p1"] = t.ge.caminos["p1"]._replace(habilitado=False)
    assert any("p1" in f for f in verificar_invariantes(t))
