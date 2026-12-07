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


def _clave_cuenta_vid(id_cuenta=None):
    cta_id = id_cuenta or st.session_state.get("id_cuenta_activa")
    if cta_id:
        return cta_id
    if st.session_state.get("es_super_admin_plataforma"):
        return "cta-super-admin-equipo"
    return "default"


def _obtener_correos_y_nombre_equipo(id_cuenta, super_admin_correo="contacto@pointgridmx.com"):
    cuentas = _cargar_json_seguro(REGISTRO_COMPRADORES_FILE, [])
    candidatos = [id_cuenta]
    if id_cuenta in ("super-admin-global", "cta-super-admin-equipo"):
        candidatos = ["cta-super-admin-equipo", "super-admin-global"]

    cuenta = next((c for c in cuentas if c.get("id_cuenta") in candidatos), None)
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


def usuario_puede_convocar_videollamada(usuario_actual=None):
    usr = usuario_actual if usuario_actual is not None else (st.session_state.get("usuario_activo") or {})
    if st.session_state.get("es_super_admin_plataforma"):
        return True
    rol = str(usr.get("rol", "")).strip().lower()
    if rol in ("administrador", "admin", "superadministrador", "líder", "lider"):
        return True
    if "puede_videollamada" in usr:
        return bool(usr.get("puede_videollamada"))
    permisos = usr.get("permisos") or []
    return "📹 videollamada" in permisos or "videollamada" in permisos


def construir_url_videollamada_equipo(codigo_sala=None):
    codigo_raw = (
        str(codigo_sala or st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO")).strip()
        or "PP-EQUIPO-INTERNO"
    )
    sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in codigo_raw)
    clave = _clave_cuenta_vid()
    nombre_equipo, correos_equipo = _obtener_correos_y_nombre_equipo(clave)
    usuario_actual = st.session_state.get("usuario_activo") or {}
    participante = usuario_actual.get("nombre", "Integrante")

    query_params = {
        "sala": sala_slug,
        "equipo": nombre_equipo,
        "usuario": participante,
        "correos": ",".join(correos_equipo),
    }
    return sala_slug, f"{VIDEOLLAMADA_BASE_URL}?{urllib.parse.urlencode(query_params)}"


def convocar_videollamada_equipo():
    """Convoca al resto del equipo sin notificar al convocante y abre la sala al líder."""
    usuario_actual = st.session_state.get("usuario_activo") or {}
    if not usuario_puede_convocar_videollamada(usuario_actual):
        st.warning("No tienes permiso para convocar videollamadas en este equipo.")
        return None

    clave = _clave_cuenta_vid()
    autor = usuario_actual.get("nombre", "Integrante")
    ahora_loc = _hora_local_actual()
    sala_slug, room_url = construir_url_videollamada_equipo()

    todas_alertas = _cargar_json_seguro(ALERTAS_POR_CUENTA_FILE, {})
    if not isinstance(todas_alertas, dict):
        todas_alertas = {}
    if clave not in todas_alertas or not isinstance(todas_alertas[clave], dict):
        todas_alertas[clave] = {"activas": [], "archivadas": []}
    todas_alertas[clave].setdefault("activas", [])
    todas_alertas[clave].setdefault("archivadas", [])

    alerta_id = f"vid-{int(datetime.now().timestamp() * 1000)}"
    nueva_alerta = {
        "id": alerta_id,
        "nivel": "amarillo",
        "categoria": "Aviso",
        "tipo_aviso": "videollamada",
        "url_videollamada": room_url,
        "excluir_creador": True,
        "titulo": f"Se convoca a una videollamada • {sala_slug}",
        "mensaje": f"{autor} convocó al equipo a una videollamada.",
        "creado_por": autor,
        "destino_tipo": "equipo",
        "destino_persona": "",
        "destino_etiqueta": "Para el equipo",
        "fecha_creacion": f"{ahora_loc.strftime('%Y-%m-%d')} {_formato_12h(ahora_loc)}",
        "programada_para": ahora_loc.strftime("%Y-%m-%d %H:%M"),
        "programada_12h": f"{ahora_loc.strftime('%Y-%m-%d')} {_formato_12h(ahora_loc)}",
    }

    todas_alertas[clave]["activas"].insert(0, nueva_alerta)
    _guardar_json_seguro(ALERTAS_POR_CUENTA_FILE, todas_alertas)

    st.session_state.aviso_lateral_activo = None
    st.session_state.aviso_videollamada_centro = {
        "sala": sala_slug,
        "url": room_url,
        "autor": autor,
    }
    return room_url


def render_aviso_centro_videollamada():
    info_vid = st.session_state.get("aviso_videollamada_centro")
    if not info_vid:
        return
    with st.container(border=True):
        c_txt, c_btn, c_x = st.columns([4.2, 1.8, 0.8], gap="small")
        with c_txt:
            st.markdown(
                f"📹 **Sala de videollamada lista** • **{info_vid.get('autor', '')}** convocó al equipo (`{info_vid.get('sala', '')}`)."
            )
        with c_btn:
            if usuario_puede_convocar_videollamada():
                st.link_button("🚀 Unirse", info_vid.get("url", VIDEOLLAMADA_BASE_URL), use_container_width=True)
            else:
                st.button("🔒 Unirse", key="btn_unir_centro_lock", disabled=True, use_container_width=True)
        with c_x:
            if st.button("✖", key="btn_cerrar_aviso_vid_centro", use_container_width=True):
                st.session_state.aviso_videollamada_centro = None
                st.rerun()