"""Filtros con subcategorías (Lisas / Con dorsal dentro de Versión jugador y Retro) y modelos que no van al mayorista.

Las subcategorías de Tiendanube se nombran «PADRE › HIJA», porque «CON DORSAL» existe dentro de Versión
jugador y dentro de Retro. Un modelo excluido no se ve en la web, no entra solo y el agente no lo ofrece.
"""

from __future__ import annotations

import json
from pathlib import Path

from test_mayorista_admin import H, sesion, cliente, tienda, memoria, alm, invalidaciones, agente, avisador  # noqa: F401  (fixtures)

import admin  # noqa: E402

JUGADOR, RETRO = {"id": 1, "name": {"es": "VERSION JUGADOR"}, "parent": None}, {"id": 2, "name": {"es": "RETRO"}, "parent": None}


def sub(id, nombre, padre):
    return {"id": id, "name": {"es": nombre}, "parent": padre}


def modelo(*cats):
    return {"id": 99, "categories": list(cats)}


NEGOCIO = json.loads((Path(__file__).resolve().parents[1] / "mayorista" / "negocio.json").read_text(encoding="utf-8"))


def test_la_misma_subcategoria_va_al_filtro_de_su_categoria():
    dorsal_jugador = modelo(JUGADOR, sub(10, "CON DORSAL", 1))
    lisa_retro = modelo(RETRO, sub(20, "LISAS", 2))

    assert admin.categorias_del_producto(dorsal_jugador, NEGOCIO["categorias"]) == ["jugador", "jugador-dorsal"]
    assert admin.categorias_del_producto(lisa_retro, NEGOCIO["categorias"]) == ["retro", "retro-lisa"]


def test_un_filtro_viejo_con_el_nombre_solo_sigue_andando():
    viejo = [{"id": "dorsal", "nombre": "Con dorsal", "tiendanube": ["CON DORSAL"]}]

    assert admin.categorias_del_producto(modelo(RETRO, sub(21, "CON DORSAL", 2)), viejo) == ["dorsal"]


def test_negocio_trae_las_subcategorias_y_los_siete_excluidos():
    subs = {c["id"]: c["padre"] for c in NEGOCIO["categorias"] if c.get("padre")}

    assert subs == {"jugador-lisa": "jugador", "jugador-dorsal": "jugador", "retro-lisa": "retro", "retro-dorsal": "retro"}
    assert len(NEGOCIO["noVanAlMayorista"]) == 7
    # Los precios no cambian: lisa 35.000 / 30.000 desde 12; con dorsal 45.000 / 42.000 desde 12.
    lineas = {l["id"]: {t["desde"]: t["precio"] for t in l["tramos"]} for l in NEGOCIO["lineas"]}
    assert lineas["top"] == {6: 35000, 12: 30000} and lineas["top_pers"] == {6: 45000, 12: 42000}


def test_filtros_dentro_de_otros_se_guardan(sesion):
    filtros = [
        {"id": "jugador", "nombre": "Versión jugador", "tiendanube": ["VERSION JUGADOR"]},
        {"id": "jugador-lisa", "nombre": "Lisas", "padre": "jugador", "tiendanube": ["VERSION JUGADOR › LISAS"]},
        {"id": "retro", "nombre": "Retro", "tiendanube": ["RETRO"]},
        {"id": "retro-lisa", "nombre": "Lisas", "padre": "retro", "tiendanube": ["RETRO › LISAS"]},
    ]

    assert sesion.put("/admin/api/tienda/categorias", json={"categorias": filtros}, headers=H).status_code == 200, "«Lisas» se repite en filtros distintos"
    assert sesion.get("/admin/api/tienda/categorias").json()["categorias"] == filtros


def test_un_solo_nivel_y_el_de_arriba_tiene_que_existir(sesion):
    dos_niveles = [{"id": "a", "nombre": "A"}, {"id": "b", "nombre": "B", "padre": "a"}, {"id": "c", "nombre": "C", "padre": "b"}]
    sin_padre = [{"id": "b", "nombre": "B", "padre": "nada"}]

    assert sesion.put("/admin/api/tienda/categorias", json={"categorias": dos_niveles}, headers=H).status_code == 422
    assert sesion.put("/admin/api/tienda/categorias", json={"categorias": sin_padre}, headers=H).status_code == 422


def test_excluir_y_volver_a_incluir(sesion, alm):
    sesion.post("/admin/api/tienda/ignorar", json={"producto": 3}, headers=H)
    m = {x["id"]: x for x in sesion.get("/admin/api/tienda/modelos").json()["modelos"]}
    assert m[3]["excluido"] and not m[3]["incluido"]
    assert 5 not in m, "los ocultos que nunca entraron no se listan"

    sesion.post("/admin/api/tienda/restaurar", json={"producto": 3}, headers=H)

    assert not {x["id"]: x for x in sesion.get("/admin/api/tienda/modelos").json()["modelos"]}[3]["excluido"]


# -- La web y el arranque del servidor ---------------------------------------------

from test_mayorista import servidor, producto, propio, cache_limpia, negocio_de_ejemplo  # noqa: E402,F401
from test_mayorista import cliente as web  # noqa: E402,F401


def test_un_modelo_excluido_no_se_ve_en_la_web(web, monkeypatch, propio):
    monkeypatch.setattr(servidor, "_traer_productos", lambda: [producto(id=1), producto(id=2, nombre="River Plate - Titular")])
    propio.cargar([(1, "M", 3), (2, "M", 4)])
    propio.ignorar(2, "River Plate - Titular")

    assert [p["id"] for p in web.get("/api/catalogo").json()["productos"]] == [1]


def test_la_web_recibe_de_que_filtro_cuelga_cada_subcategoria(web, monkeypatch):
    monkeypatch.setattr(servidor, "CATEGORIAS", NEGOCIO["categorias"])
    monkeypatch.setattr(servidor, "_traer_productos", lambda: [producto()])

    cats = {c["id"]: c.get("padre") for c in web.get("/api/catalogo").json()["categorias"]}

    assert cats["jugador"] is None and cats["jugador-dorsal"] == "jugador" and cats["retro-lisa"] == "retro"


def test_al_arrancar_se_excluyen_los_de_negocio_una_sola_vez(monkeypatch, propio):
    monkeypatch.setattr(servidor, "NEGOCIO", {**NEGOCIO})
    servidor._ajustes_iniciales()
    assert {i["producto_id"] for i in propio.ignorados()} == {m["id"] for m in NEGOCIO["noVanAlMayorista"]}

    propio.designorar(385072401)  # alguien lo destilda en el panel
    servidor._ajustes_iniciales()

    assert 385072401 not in {i["producto_id"] for i in propio.ignorados()}, "no se vuelve a tildar solo"


def test_los_filtros_viejos_guardados_pasan_a_los_nuevos_pero_no_los_tocados(monkeypatch, propio):
    monkeypatch.setattr(servidor, "CATEGORIAS", NEGOCIO["categorias"])
    viejos = [{"id": i, "nombre": i, "tiendanube": []} for i in ("jugador", "g5", "fan", "retro", "shorts", "original", "dorsal")]
    propio.guardar_config("categorias", viejos)

    servidor._ajustes_iniciales()

    assert propio.config("categorias") == NEGOCIO["categorias"]
    otros = [{"id": "mios", "nombre": "Míos", "tiendanube": []}]
    propio.guardar_config("categorias", otros)
    propio.guardar_config("ajustes_iniciales", {})
    servidor._ajustes_iniciales()
    assert propio.config("categorias") == otros
