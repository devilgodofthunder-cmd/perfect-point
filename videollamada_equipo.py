import json
import os
import urllib.parse
from datetime import datetime, timedelta, timezone
import streamlit as st

ALERTAS_POR_CUENTA_FILE = "alertas_por_cuenta.json"
REGISTRO_COMPRADORES_FILE = "cuentas_clientes_pp.json"
VIDEOLLAMADA_BASE_URL = "https://devilgodofthunder-cmd.github.io/perfectpoint-videollamadas/"


def _cargar_json_seguro(ruta, default):
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _guardar_json_seguro(ruta, data):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _hora_local_actual():
    offset_min = st.session_state.get("offset_minutos_local")
    if isinstance(offset_min, (int, float)):
        dt_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        return dt_utc - timedelta(minutes=int(offset_min))
    return datetime.now()


def _formato_12h(dt_obj):
    hora24 = dt_obj.hour
    periodo = "PM" if hora24 >= 12 else "AM"
    hora12 = hora24 % 12
    if hora12 == 0:
        hora12 = 12
    return f"{hora12}:{dt_obj.minute:02d} {periodo}"


def _obtener_correos_y_nombre_equipo(id_cuenta, super_admin_correo="contacto@pointgridmx.com"):
    cuentas = _cargar_json_seguro(REGISTRO_COMPRADORES_FILE, [])
    cuenta = next((c for c in cuentas if c.get("id_cuenta") == id_cuenta), None)
    if not cuenta:
        return "Equipo", []

    nombre_equipo = cuenta.get("admin_nombre") or id_cuenta
    correos = []
    for u in cuenta.get("usuarios", []):
        cor = str(u.get("correo", "")).strip()
        if cor and cor.lower() != super_admin_correo.lower() and cor not in correos:
            correos.append(cor)

    admin_cor = str(cuenta.get("admin_correo", "")).strip()
    if admin_cor and admin_cor.lower() != super_admin_correo.lower() and admin_cor not in correos:
        correos.append(admin_cor)

    return nombre_equipo, correos


def notificar_equipo_videollamada(sala_slug, room_url):
    id_cuenta = st.session_state.get("id_cuenta_activa") or "default"
    usuario_actual = st.session_state.get("usuario_activo") or {}
    autor = usuario_actual.get("nombre", "Integrante")
    ahora_loc = _hora_local_actual()

    todas_alertas = _cargar_json_seguro(ALERTAS_POR_CUENTA_FILE, {})
    if id_cuenta not in todas_alertas or not isinstance(todas_alertas[id_cuenta], dict):
        todas_alertas[id_cuenta] = {"activas": [], "archivadas": []}
    todas_alertas[id_cuenta].setdefault("activas", [])
    todas_alertas[id_cuenta].setdefault("archivadas", [])

    alerta_id = f"vid-{int(datetime.now().timestamp() * 1000)}"
    nueva_alerta = {
        "id": alerta_id,
        "nivel": "amarillo",
        "categoria": "Aviso",
        "titulo": f"Videollamada iniciada • Sala {sala_slug}",
        "mensaje": f"{autor} inició una videollamada y te invita a unirte: {room_url}",
        "creado_por": autor,
        "destino_tipo": "equipo",
        "destino_persona": "",
        "destino_etiqueta": "Para todo el equipo",
        "fecha_creacion": f"{ahora_loc.strftime('%Y-%m-%d')} {_formato_12h(ahora_loc)}",
        "programada_para": ahora_loc.strftime("%Y-%m-%d %H:%M"),
        "programada_12h": f"{ahora_loc.strftime('%Y-%m-%d')} {_formato_12h(ahora_loc)}",
    }

    todas_alertas[id_cuenta]["activas"].insert(0, nueva_alerta)
    _guardar_json_seguro(ALERTAS_POR_CUENTA_FILE, todas_alertas)
    st.session_state.notificaciones_disparadas = [
        k for k in st.session_state.get("notificaciones_disparadas", []) if alerta_id not in str(k)
    ]
    st.session_state.modal_alerta_abierto_id = alerta_id


def construir_url_videollamada_equipo(codigo_sala=None):
    codigo_raw = str(codigo_sala or st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO")).strip() or "PP-EQUIPO-INTERNO"
    sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in codigo_raw)
    id_cuenta = st.session_state.get("id_cuenta_activa") or "default"
    nombre_equipo, correos_equipo = _obtener_correos_y_nombre_equipo(id_cuenta)
    usuario_actual = st.session_state.get("usuario_activo") or {}
    participante = usuario_actual.get("nombre", "Integrante")

    query_params = {
        "sala": sala_slug,
        "equipo": nombre_equipo,
        "usuario": participante,
        "correos": ",".join(correos_equipo),
    }
    return sala_slug, f"{VIDEOLLAMADA_BASE_URL}?{urllib.parse.urlencode(query_params)}"


def render_sala_videollamada_equipo():
    with st.expander("📹 Sala Interna de Videollamada de Equipo", expanded=True):
        st.caption("Crea una videollamada con tu equipo de trabajo exclusivo de nuestra app.")
        col_cod, col_usr = st.columns([2.2, 1.8])
        with col_cod:
            nuevo_cod = st.text_input(
                "Código de sala interna del equipo",
                value=st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO"),
                key="mod_input_cod_sala_equipo",
            )
            st.session_state.codigo_sala_equipo = nuevo_cod.strip() or "PP-EQUIPO-INTERNO"
        with col_usr:
            nombre_sala = (st.session_state.get("usuario_activo") or {}).get("nombre", "Integrante")
            st.text_input("Participante conectado", value=nombre_sala, disabled=True)

        sala_slug, room_url = construir_url_videollamada_equipo(st.session_state.codigo_sala_equipo)

        if st.button("📣 Notificar al equipo y abrir sala", key="btn_notificar_y_abrir_sala", use_container_width=True):
            notificar_equipo_videollamada(sala_slug, room_url)
            st.session_state.abrir_sala_url_pendiente = room_url
            st.rerun()

        if st.session_state.get("abrir_sala_url_pendiente"):
            st.success("Notificación enviada a todo el equipo. Abre el enlace de la sala:")
            st.link_button("🚀 Ir a la Videollamada de Equipo", st.session_state["abrir_sala_url_pendiente"], use_container_width=True)
        else:
            st.link_button("🚀 Abrir Videollamada de Equipo", room_url, use_container_width=True)