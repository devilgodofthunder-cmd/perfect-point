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


def _obtener_correos_y_nombre_equipo(id_cuenta):
    cuentas = _cargar_json_seguro(REGISTRO_COMPRADORES_FILE, [])
    candidatos = [id_cuenta]
    if id_cuenta in ("super-admin-global", "cta-super-admin-equipo"):
        candidatos = ["cta-super-admin-equipo", "super-admin-global"]

    cuenta = next((c for c in cuentas if c.get("id_cuenta") in candidatos), None)
    usuario_actual = st.session_state.get("usuario_activo") or {}

    correos = []

    def _agregar_correo(val):
        limpio = str(val or "").strip()
        if limpio and limpio.lower() not in [x.lower() for x in correos]:
            correos.append(limpio)

    # Incluir siempre el correo del usuario activo y del administrador/integrantes de la cuenta
    _agregar_correo(usuario_actual.get("correo"))

    if cuenta:
        nombre_equipo = cuenta.get("admin_nombre") or id_cuenta
        _agregar_correo(cuenta.get("admin_correo"))
        for u in cuenta.get("usuarios", []):
            _agregar_correo(u.get("correo"))
    else:
        nombre_equipo = usuario_actual.get("nombre") or id_cuenta

    if not nombre_equipo:
        nombre_equipo = "Equipo"

    return nombre_equipo, correos


def usuario_puede_convocar_videollamada(usuario_actual=None):
    # App exclusiva de PERFECT POINT: todos los miembros del equipo pueden entrar y convocar sin bloqueos
    return True


def obtener_texto_invitacion_reunion():
    marca_actual = str(
        st.session_state.get("marca_activa")
        or (st.session_state.get("db") or {}).get("marca_activa")
        or "PERFECT POINT"
    ).strip()
    return f"Invitación a reunión en PERFECT POINT con {marca_actual}"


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
    marca_actual = str(
        st.session_state.get("marca_activa")
        or (st.session_state.get("db") or {}).get("marca_activa")
        or "PERFECT POINT"
    ).strip()

    query_params = {
        "sala": sala_slug,
        "equipo": nombre_equipo,
        "marca": marca_actual,
        "usuario": participante,
        "correos": ",".join(correos_equipo),
        "cam_inicial": "off",
        "mic_inicial": "off",
        "antesala": "1",
        "acceso_libre": "1",
    }
    return sala_slug, f"{VIDEOLLAMADA_BASE_URL}?{urllib.parse.urlencode(query_params)}"


def convocar_videollamada_equipo():
    """Convoca al resto del equipo sin notificar al convocante y abre la sala al convocante."""
    usuario_actual = st.session_state.get("usuario_activo") or {}
    clave = _clave_cuenta_vid()
    autor = usuario_actual.get("nombre", "Integrante")
    ahora_loc = _hora_local_actual()
    sala_slug, room_url = construir_url_videollamada_equipo()
    texto_inv = obtener_texto_invitacion_reunion()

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
        "texto_invitacion": texto_inv,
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
        "invitacion": texto_inv,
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
            if info_vid.get("invitacion"):
                st.caption(info_vid["invitacion"])
        with c_btn:
            st.link_button("🚀 Unirse", info_vid.get("url", VIDEOLLAMADA_BASE_URL), use_container_width=True)
        with c_x:
            if st.button("✖", key="btn_cerrar_aviso_vid_centro", use_container_width=True):
                st.session_state.aviso_videollamada_centro = None
                st.rerun()