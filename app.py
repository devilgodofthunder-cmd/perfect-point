import base64
import json
import os
import urllib.parse
from datetime import datetime, timedelta, timezone
import streamlit as st
import streamlit.components.v1 as components

from admin_cuentas import render_seccion_admin_cuentas
from equipo_permisos import render_seccion_equipo_permisos

st.set_page_config(
    page_title="PERFECT POINT | Point Grid Media Agency",
    page_icon="🎯",
    layout="wide",
    initial_sidebar_state="collapsed",
)

REGISTRO_COMPRADORES_FILE = "cuentas_clientes_pp.json"
ALERTAS_POR_CUENTA_FILE = "alertas_por_cuenta.json"
DATOS_MARKETING_FILE = "datos_marketing.json"
MAX_USUARIOS_PLAN_BASICO = 3

SOPORTE_WHATSAPP_NUMERO = "525667462837"
SOPORTE_WHATSAPP_MENSAJE = "hola necesito soporte para perfet point"
VIDEOLLAMADA_BASE_URL = "https://devilgodofthunder-cmd.github.io/perfectpoint-videollamadas/"

SUPER_ADMIN_USUARIO = "Luis Gonzalez"
SUPER_ADMIN_CORREO = "contacto@pointgridmx.com"
SUPER_ADMIN_PASS = "perfectpoint8290"

ICONOS_MARKETING = {
    "Megáfono / Campañas": "fa-bullhorn",
    "Analítica / Métricas": "fa-chart-line",
    "Ads / Segmentación": "fa-crosshairs",
    "Creatividad / IA": "fa-wand-magic-sparkles",
    "Branding / Marca": "fa-gem",
    "Redes / Comunidad": "fa-hashtag",
}

FUNCIONES_BASE = [
    "💰 presupuestos",
    "🤖 creacion de contenido",
    "🎨 creativos",
    "🎪 eventos",
    "📊 dashboards",
    "📁 almacen creativo",
]

FUNCIONES_COLOR = {
    "💰 presupuestos": "#10f5d2",
    "🤖 creacion de contenido": "#38bdf8",
    "🎨 creativos": "#a855f7",
    "🎪 eventos": "#f59e0b",
    "📊 dashboards": "#22c55e",
    "📁 almacen creativo": "#f472b6",
    "👥 equipo y permisos": "#eab308",
    "🔐 admin de cuentas": "#fb7185",
}

BENEFICIOS_DISPONIBLES = [
    "IA CRM ilimitada",
    "Alertas en PC en tiempo real",
    "Exportación y reportes rápidos",
]

PASOS_GUIA_3D = [
    {
        "titulo": "Paso 1 • API Key de IA para tu CRM",
        "texto": "anexa la api key de tu inteligencia artificial para integrarla a nuestro crm y te ayude a las funciones con IA",
        "flecha": "↙",
        "zona": "Panel izquierdo: Token IA (Gemini)",
    },
    {
        "titulo": "Paso 2 • Recordatorios, Avisos o Urgencias",
        "texto": "crea recordatorios, avisos o urgencias te llegara una notificacion a modo recordatorio puedes crear las que sean",
        "flecha": "↘",
        "zona": "Panel derecho: Alertas y Recordatorios",
    },
    {
        "titulo": "Paso 3 • Navega entre Funciones",
        "texto": "navega entre las funciones, crea presupuestos, brief para tus eventos, revisa resultados de tus campañas y mas",
        "flecha": "↓",
        "zona": "Centro: Información Principal y Funciones",
    },
    {
        "titulo": "Paso 4 • Videollamada Interna de Equipo",
        "texto": "crea una videollamada con tu equipo de trabajo exclusivo de nuestro app",
        "flecha": "↑",
        "zona": "Barra superior: Espacio de equipo de trabajo",
    },
    {
        "titulo": "Paso 5 • Fondos y Gestión desde tu Perfil",
        "texto": "personaliza tu fondos - y en el apartado donde dice el nombre del perfil ahi hay que sumar que puede gestionar los perfiles para darles beneficios u ocultar cierta informacion",
        "flecha": "↖",
        "zona": "Arriba: Fondos y apartado de nombre del perfil",
    },
]


def estructura_marca_vacia():
    return {
        "presupuestos": [],
        "gastos": [],
        "contenidos": [],
        "parrilla": [],
        "eventos": [],
        "resultados": [],
        "archivos": [],
        "logo_b64": None,
    }


def img_a_base64(ruta):
    if ruta and os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    return None


def archivo_subido_a_base64(uploaded_file):
    if not uploaded_file:
        return None
    try:
        return base64.b64encode(uploaded_file.getvalue()).decode("utf-8")
    except Exception:
        return None


def cargar_json(ruta, default):
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def guardar_json(ruta, data):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def url_soporte_whatsapp():
    texto_codificado = urllib.parse.quote(SOPORTE_WHATSAPP_MENSAJE)
    return f"https://wa.me/{SOPORTE_WHATSAPP_NUMERO}?text={texto_codificado}"


def _obtener_correos_exclusivos_equipo(id_cuenta):
    if not id_cuenta or id_cuenta == "super-admin-global":
        return "Equipo Interno", []

    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    cuenta = next((c for c in cuentas if c.get("id_cuenta") == id_cuenta), None)
    if not cuenta:
        return "Equipo", []

    nombre_equipo = cuenta.get("admin_nombre") or id_cuenta
    correos = []

    for u in cuenta.get("usuarios", []):
        cor = str(u.get("correo", "")).strip()
        if cor and cor.lower() != SUPER_ADMIN_CORREO.lower() and cor not in correos:
            correos.append(cor)

    admin_cor = str(cuenta.get("admin_correo", "")).strip()
    if admin_cor and admin_cor.lower() != SUPER_ADMIN_CORREO.lower() and admin_cor not in correos:
        correos.append(admin_cor)

    return nombre_equipo, correos


def url_videollamada_equipo():
    codigo_raw = str(st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO")).strip() or "PP-EQUIPO-INTERNO"
    sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in codigo_raw)
    id_cuenta = st.session_state.get("id_cuenta_activa") or "default"
    nombre_equipo, correos_equipo = _obtener_correos_exclusivos_equipo(id_cuenta)
    participante = (st.session_state.get("usuario_activo") or {}).get("nombre", "Integrante")

    query = {
        "sala": sala_slug,
        "equipo": nombre_equipo,
        "usuario": participante,
        "correos": ",".join(correos_equipo),
    }
    return f"{VIDEOLLAMADA_BASE_URL}?{urllib.parse.urlencode(query)}"


def invitar_y_construir_url_videollamada():
    """Envía una notificación dirigida únicamente al equipo de la cuenta activa y devuelve la URL de la sala."""
    id_cuenta = st.session_state.get("id_cuenta_activa") or "default"
    usuario_actual = st.session_state.get("usuario_activo") or {}
    autor = usuario_actual.get("nombre", "Integrante")
    ahora_loc = _obtener_hora_local_actual()

    codigo_raw = str(st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO")).strip() or "PP-EQUIPO-INTERNO"
    sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in codigo_raw)
    room_url = url_videollamada_equipo()

    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    alerta_id = f"vid-{int(datetime.now().timestamp() * 1000)}"
    nueva_alerta = {
        "id": alerta_id,
        "nivel": "amarillo",
        "categoria": "Aviso",
        "titulo": f"Videollamada de equipo • Sala {sala_slug}",
        "mensaje": f"{autor} convocó al equipo a unirse a la videollamada: {room_url}",
        "creado_por": autor,
        "destino_tipo": "equipo",
        "destino_persona": "",
        "destino_etiqueta": "Para todo el equipo",
        "fecha_creacion": f"{ahora_loc.strftime('%Y-%m-%d')} {_a_formato_12h(ahora_loc)}",
        "programada_para": ahora_loc.strftime("%Y-%m-%d %H:%M"),
        "programada_12h": f"{ahora_loc.strftime('%Y-%m-%d')} {_a_formato_12h(ahora_loc)}",
    }

    todas_alertas[id_cuenta]["activas"].insert(0, nueva_alerta)
    guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
    st.session_state.notificaciones_disparadas = [
        k for k in st.session_state.get("notificaciones_disparadas", []) if alerta_id not in str(k)
    ]
    st.session_state.modal_alerta_abierto_id = alerta_id
    st.session_state.aviso_videollamada_activa = {
        "sala": sala_slug,
        "url": room_url,
        "autor": autor,
    }
    return room_url


def _obtener_hora_local_actual():
    offset_min = st.session_state.get("offset_minutos_local")
    if isinstance(offset_min, (int, float)):
        dt_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        return dt_utc - timedelta(minutes=int(offset_min))
    return datetime.now()


def _a_formato_12h(dt_obj):
    hora24 = dt_obj.hour
    periodo = "PM" if hora24 >= 12 else "AM"
    hora12 = hora24 % 12
    if hora12 == 0:
        hora12 = 12
    return f"{hora12}:{dt_obj.minute:02d} {periodo}"


def _construir_dt_desde_12h(fecha_prog, hora_12, minuto_sel, periodo_ampm):
    h12 = int(hora_12) % 12
    hora24 = h12 + 12 if periodo_ampm == "PM" else h12
    return datetime.combine(fecha_prog, datetime.min.time()).replace(hour=hora24, minute=int(minuto_sel), second=0)


def _formatear_prog_para_mostrar(alerta):
    if alerta.get("programada_12h"):
        return alerta["programada_12h"]
    prog_raw = alerta.get("programada_para", alerta.get("fecha_creacion", ""))
    try:
        dt_p = datetime.strptime(prog_raw, "%Y-%m-%d %H:%M")
        return f"{dt_p.strftime('%Y-%m-%d')} {_a_formato_12h(dt_p)}"
    except Exception:
        return prog_raw


def _parsear_dt_programada(prog_str):
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(prog_str, fmt)
        except Exception:
            continue
    return None


def asegurar_db_en_session():
    datos_guardados = cargar_json(DATOS_MARKETING_FILE, {})
    if not isinstance(datos_guardados, dict):
        datos_guardados = {}

    class _DBStore(dict):
        def __getattr__(self, name):
            return self.get(name)

        def __setattr__(self, name, value):
            self[name] = value

    if "db" not in st.session_state or not isinstance(st.session_state.db, dict):
        st.session_state.db = _DBStore(datos_guardados)
    elif not isinstance(st.session_state.db, _DBStore):
        st.session_state.db = _DBStore(st.session_state.db)

    db = st.session_state.db

    if "marcas" not in db or not isinstance(db["marcas"], dict) or not db["marcas"]:
        db["marcas"] = {
            "Point Grid Media Agency": estructura_marca_vacia(),
        }
    else:
        for nombre_m, data_m in db["marcas"].items():
            if not isinstance(data_m, dict):
                db["marcas"][nombre_m] = estructura_marca_vacia()
            else:
                vacia = estructura_marca_vacia()
                for k in vacia:
                    if k == "logo_b64":
                        data_m.setdefault("logo_b64", None)
                    elif k not in data_m or not isinstance(data_m[k], list):
                        data_m[k] = []

    marcas_lista = list(db["marcas"].keys())
    if "marca_activa" not in db or db["marca_activa"] not in db["marcas"]:
        db["marca_activa"] = marcas_lista[0]

    marca_sel = db["marca_activa"]
    st.session_state.marca_activa = marca_sel

    for k in ("presupuestos", "gastos", "contenidos", "parrilla", "eventos", "resultados", "archivos"):
        db[k] = db["marcas"][marca_sel][k]

    if "gemini_api_key" not in db:
        db["gemini_api_key"] = ""

    guardar_json(DATOS_MARKETING_FILE, dict(db))


def obtener_alertas_cuenta(id_cuenta):
    todas = cargar_json(ALERTAS_POR_CUENTA_FILE, {})
    if id_cuenta not in todas or not isinstance(todas[id_cuenta], dict):
        todas[id_cuenta] = {"activas": [], "archivadas": []}
        guardar_json(ALERTAS_POR_CUENTA_FILE, todas)
    todas[id_cuenta].setdefault("activas", [])
    todas[id_cuenta].setdefault("archivadas", [])
    return todas


def obtener_integrantes_cuenta(id_cuenta):
    nombres = []
    if st.session_state.usuario_activo and st.session_state.usuario_activo.get("nombre"):
        nombres.append(st.session_state.usuario_activo["nombre"])
    cta = obtener_cuenta_por_id(id_cuenta)
    if cta:
        for u in cta.get("usuarios", []):
            nom = u.get("nombre", "").strip()
            if nom and nom not in nombres:
                nombres.append(nom)
    if not nombres:
        nombres.append(SUPER_ADMIN_USUARIO)
    return nombres


def alerta_visible_para_usuario(alerta, usuario_actual):
    destino_tipo = alerta.get("destino_tipo", "equipo")
    if destino_tipo == "equipo":
        return True
    nombre_usr = (usuario_actual or {}).get("nombre", "").strip().lower()
    creador = alerta.get("creado_por", "").strip().lower()
    destino_persona = alerta.get("destino_persona", "").strip().lower()
    if destino_tipo == "mi":
        return nombre_usr == creador or nombre_usr == destino_persona
    if destino_tipo == "persona":
        return nombre_usr == destino_persona or nombre_usr == creador
    return True


def _sincronizar_motor_notificaciones_en_parent(activas_visibles, solicitar_permiso=False):
    if "offset_minutos_local" not in st.session_state:
        st.session_state.offset_minutos_local = 360

    if "pp_tz" in st.query_params:
        try:
            st.session_state.offset_minutos_local = int(st.query_params["pp_tz"])
        except Exception:
            pass
    if "pp_np" in st.query_params:
        st.session_state.estado_permiso_notif = str(st.query_params["pp_np"])

    ahora_loc = _obtener_hora_local_actual()
    payload_alertas = []
    for a in activas_visibles:
        dt_p = _parsear_dt_programada(a.get("programada_para", ""))
        if not dt_p:
            continue
        diff_ms = int((dt_p - ahora_loc).total_seconds() * 1000)
        payload_alertas.append(
            {
                "id": str(a.get("id", "")),
                "prog_key": f"{a.get('id', '')}_{a.get('programada_para', '')}",
                "titulo": f"PERFECT POINT • {a.get('categoria', 'Recordatorio')}: {a.get('titulo', '')}",
                "cuerpo": f"{a.get('mensaje', '')} • {a.get('destino_etiqueta', 'Equipo')} ({_formatear_prog_para_mostrar(a)})",
                "nivel": a.get("nivel", "verde"),
                "delay_ms": diff_ms,
            }
        )

    safe_alertas_json = json.dumps(payload_alertas)
    force_req_js = "true" if solicitar_permiso else "false"

    components.html(
        f"""
        <script>
        (function() {{
            const parentWin = window.parent;
            const alertas = {safe_alertas_json};
            const forceReq = {force_req_js};

            function syncUrlParams() {{
                try {{
                    const off = new Date().getTimezoneOffset();
                    const perm = ("Notification" in parentWin) ? parentWin.Notification.permission : "unsupported";
                    const url = new URL(parentWin.location.href);
                    let changed = false;
                    if (url.searchParams.get("pp_tz") !== String(off)) {{
                        url.searchParams.set("pp_tz", String(off));
                        changed = true;
                    }}
                    if (url.searchParams.get("pp_np") !== String(perm)) {{
                        url.searchParams.set("pp_np", String(perm));
                        changed = true;
                    }}
                    if (changed) {{
                        parentWin.history.replaceState({{}}, "", url.toString());
                    }}
                }} catch (e) {{}}
            }}

            function playChime(nivel) {{
                try {{
                    const AudioCtx = parentWin.AudioContext || parentWin.webkitAudioContext;
                    if (!AudioCtx) return;
                    const ctx = new AudioCtx();
                    const osc = ctx.createOscillator();
                    const gain = ctx.createGain();
                    osc.type = "sine";
                    const baseFreq = nivel === "rojo" ? 740 : (nivel === "amarillo" ? 620 : 520);
                    osc.frequency.setValueAtTime(baseFreq, ctx.currentTime);
                    osc.frequency.exponentialRampToValueAtTime(baseFreq * 1.25, ctx.currentTime + 0.16);
                    gain.gain.setValueAtTime(0.001, ctx.currentTime);
                    gain.gain.exponentialRampToValueAtTime(0.05, ctx.currentTime + 0.03);
                    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.30);
                    osc.connect(gain);
                    gain.connect(ctx.destination);
                    osc.start();
                    osc.stop(ctx.currentTime + 0.31);
                }} catch (e) {{}}
            }}

            function fireSystemNotification(item) {{
                try {{
                    parentWin.__ppNotifFired = parentWin.__ppNotifFired || {{}};
                    if (parentWin.__ppNotifFired[item.prog_key]) return;
                    parentWin.__ppNotifFired[item.prog_key] = true;
                    playChime(item.nivel);
                    if ("Notification" in parentWin && parentWin.Notification.permission === "granted") {{
                        const n = new parentWin.Notification(item.titulo, {{
                            body: item.cuerpo,
                            tag: item.prog_key,
                            requireInteraction: true
                        }});
                        n.onclick = function() {{
                            try {{ parentWin.focus(); n.close(); }} catch (err) {{}}
                        }};
                    }}
                }} catch (e) {{}}
            }}

            if ("Notification" in parentWin) {{
                if (forceReq || parentWin.Notification.permission === "default") {{
                    try {{
                        parentWin.Notification.requestPermission().then(function() {{
                            syncUrlParams();
                        }});
                    }} catch (e) {{}}
                }}
            }}
            syncUrlParams();

            parentWin.__ppTimersMap = parentWin.__ppTimersMap || {{}};
            const vigentes = new Set();

            alertas.forEach(function(item) {{
                vigentes.add(item.prog_key);
                if (item.delay_ms <= 0 && item.delay_ms >= -86400000) {{
                    fireSystemNotification(item);
                }} else if (item.delay_ms > 0 && item.delay_ms <= 86400000) {{
                    if (!parentWin.__ppTimersMap[item.prog_key]) {{
                        parentWin.__ppTimersMap[item.prog_key] = parentWin.setTimeout(function() {{
                            fireSystemNotification(item);
                            delete parentWin.__ppTimersMap[item.prog_key];
                        }}, item.delay_ms);
                    }}
                }}
            }});

            Object.keys(parentWin.__ppTimersMap).forEach(function(k) {{
                if (!vigentes.has(k)) {{
                    parentWin.clearTimeout(parentWin.__ppTimersMap[k]);
                    delete parentWin.__ppTimersMap[k];
                }}
            }});
        }})();
        </script>
        """,
        height=0,
    )


def _resolver_alerta_por_id(alerta_id, nota_resolucion=""):
    id_cuenta = st.session_state.id_cuenta_activa or "default"
    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    activas = todas_alertas[id_cuenta]["activas"]
    archivadas = todas_alertas[id_cuenta]["archivadas"]
    autor_actual = st.session_state.usuario_activo.get("nombre", "Usuario")
    ahora_loc = _obtener_hora_local_actual()

    for i, item in enumerate(list(activas)):
        if item.get("id") == alerta_id:
            resuelta = activas.pop(i)
            resuelta["acuse_por"] = autor_actual
            resuelta["acuse_fecha"] = f"{ahora_loc.strftime('%Y-%m-%d')} {_a_formato_12h(ahora_loc)}"
            resuelta["nota_resolucion"] = (nota_resolucion or "").strip() or "Resuelto"
            archivadas.insert(0, resuelta)
            todas_alertas[id_cuenta]["activas"] = activas
            todas_alertas[id_cuenta]["archivadas"] = archivadas
            guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
            break

    st.session_state.alerta_resolviendo_id = None
    st.session_state.alerta_postergando_id = None
    st.session_state.modal_alerta_abierto_id = None
    if st.session_state.get("aviso_lateral_activo", {}) and st.session_state["aviso_lateral_activo"].get("alerta_id") == alerta_id:
        st.session_state.aviso_lateral_activo = None


def _postergar_alerta_por_id(alerta_id, minutos=30):
    id_cuenta = st.session_state.id_cuenta_activa or "default"
    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    activas = todas_alertas[id_cuenta]["activas"]
    dt_nueva = _obtener_hora_local_actual() + timedelta(minutes=minutos)
    nueva_hora_24 = dt_nueva.strftime("%Y-%m-%d %H:%M")
    nueva_hora_12 = f"{dt_nueva.strftime('%Y-%m-%d')} {_a_formato_12h(dt_nueva)}"

    for item in activas:
        if item.get("id") == alerta_id:
            item["programada_para"] = nueva_hora_24
            item["programada_12h"] = nueva_hora_12
            st.session_state.notificaciones_disparadas = [
                k for k in st.session_state.get("notificaciones_disparadas", []) if str(alerta_id) not in str(k)
            ]
            break

    todas_alertas[id_cuenta]["activas"] = activas
    guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
    st.session_state.alerta_postergando_id = None
    st.session_state.modal_alerta_abierto_id = None
    if st.session_state.get("aviso_lateral_activo", {}) and st.session_state["aviso_lateral_activo"].get("alerta_id") == alerta_id:
        st.session_state.aviso_lateral_activo = None


def activar_aviso_en_hora(alerta, clave_unica):
    if "notificaciones_disparadas" not in st.session_state:
        st.session_state.notificaciones_disparadas = []
    if clave_unica in st.session_state.notificaciones_disparadas:
        return
    st.session_state.notificaciones_disparadas.append(clave_unica)

    ahora_loc = _obtener_hora_local_actual()
    nv = alerta.get("nivel", "verde")
    prog_12h = _formatear_prog_para_mostrar(alerta)
    titulo = f"PERFECT POINT • {alerta.get('categoria', 'Recordatorio')}: {alerta.get('titulo', '')}"
    cuerpo = f"{alerta.get('mensaje', '')} • {alerta.get('destino_etiqueta', '')} (Prog: {prog_12h})"

    st.session_state.aviso_lateral_activo = {
        "titulo": titulo,
        "cuerpo": cuerpo,
        "nivel": nv if nv in ("verde", "amarillo", "rojo") else "verde",
        "clave": clave_unica,
        "alerta_id": alerta.get("id"),
        "hora": _a_formato_12h(ahora_loc),
    }


@st.dialog("🔔 Recordatorio en hora • PERFECT POINT")
def mostrar_dialogo_recordatorio_activo(alerta):
    aid = alerta.get("id")
    nv = alerta.get("nivel", "verde")
    badge_color = {"verde": "#22c55e", "amarillo": "#eab308", "rojo": "#ef4444"}.get(nv, "#22c55e")
    st.markdown(
        f'<div style="border-left:5px solid {badge_color}; padding-left:10px; margin-bottom:10px;">'
        f'<div style="font-size:0.78rem; font-weight:800; color:{badge_color}; text-transform:uppercase;">'
        f'{alerta.get("categoria", "Recordatorio")} • {_formatear_prog_para_mostrar(alerta)}</div>'
        f'<div style="font-size:1.05rem; font-weight:800;">{alerta.get("titulo", "")}</div>'
        f'<div style="font-size:0.9rem; margin-top:4px;">{alerta.get("mensaje", "")}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    tab_res, tab_pos = st.tabs(["✅ Resolver", "⏱️ Postergar"])
    with tab_res:
        with st.form(key=f"dlg_form_res_{aid}"):
            nota_txt = st.text_input("¿Cómo se resolvió?", placeholder="Ej. Ya le llamé a Juan")
            if st.form_submit_button("✅ Confirmar resolución", use_container_width=True):
                _resolver_alerta_por_id(aid, nota_resolucion=nota_txt)
                st.rerun()

    with tab_pos:
        st.markdown(
            """<div class="pp-monito-dialog">
<div class="pp-monito-avatar">🤖</div>
<div class="pp-monito-bubble">Ya no postergues¡¡ Debes avanzar</div>
</div>""",
            unsafe_allow_html=True,
        )
        p1, p2 = st.columns(2, gap="small")
        with p1:
            if st.button("+30 min", key=f"dlg_pos_30_{aid}", use_container_width=True):
                _postergar_alerta_por_id(aid, minutos=30)
                st.rerun()
        with p2:
            if st.button("+1 hora", key=f"dlg_pos_60_{aid}", use_container_width=True):
                _postergar_alerta_por_id(aid, minutos=60)
                st.rerun()


def render_aviso_flotante_lateral_derecho():
    aviso = st.session_state.get("aviso_lateral_activo")
    if not aviso:
        return

    nv = aviso.get("nivel", "verde")
    colores_nivel = {
        "verde": ("#22c55e", "rgba(34, 197, 94, 0.22)", "rgba(34, 197, 94, 0.85)"),
        "amarillo": ("#eab308", "rgba(234, 179, 8, 0.22)", "rgba(234, 179, 8, 0.85)"),
        "rojo": ("#ef4444", "rgba(239, 68, 68, 0.25)", "rgba(239, 68, 68, 0.9)"),
    }
    hex_c, bg_c, glow_c = colores_nivel.get(nv, colores_nivel["verde"])

    st.markdown(
        f"""
        <style>
        @keyframes ppPulseAlerta {{
            0%, 100% {{
                transform: translateY(0) scale(1);
                box-shadow: 0 0 14px {glow_c}, 0 10px 26px rgba(0,0,0,0.55);
                border-color: {hex_c};
            }}
            50% {{
                transform: translateY(-2px) scale(1.015);
                box-shadow: 0 0 28px {glow_c}, 0 14px 32px rgba(0,0,0,0.65);
                border-color: #ffffff;
            }}
        }}
        .pp-toast-derecha {{
            position: fixed;
            bottom: 84px;
            right: 24px;
            width: 330px;
            max-width: calc(100vw - 36px);
            background: rgba(10, 15, 16, 0.97);
            border: 2px solid {hex_c};
            border-left: 7px solid {hex_c};
            border-radius: 14px;
            padding: 13px 15px;
            z-index: 9998;
            pointer-events: none;
            animation: ppPulseAlerta 1.2s ease-in-out infinite;
        }}
        .pp-toast-badge {{
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 1px;
            color: {hex_c};
            background: {bg_c};
            padding: 2px 8px;
            border-radius: 999px;
            margin-bottom: 6px;
        }}
        </style>
        <div class="pp-toast-derecha">
            <div class="pp-toast-badge">PERFECT POINT • {nv.upper()} • {aviso.get("hora", "")}</div>
            <div style="font-weight:800; font-size:0.95rem; color:#ffffff;">{aviso.get("titulo", "")}</div>
            <div style="font-size:0.84rem; color:#e2e8f0; margin-top:4px;">{aviso.get("cuerpo", "")}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def inicializar_estado_limpio_por_sesion():
    asegurar_db_en_session()

    for clave, valor_def in [
        ("usuario_activo", None),
        ("id_cuenta_activa", None),
        ("es_super_admin_plataforma", False),
        ("seccion_activa", FUNCIONES_BASE[0]),
        ("tema_app", "oscuro"),
        ("fondo_clave", "Negro sólido"),
        ("confirmar_borrado_id", None),
        ("confirmar_borrar_marca", False),
        ("guia_holo_3d_abierta", False),
        ("paso_guia_3d", 0),
        ("beneficios_activos", list(BENEFICIOS_DISPONIBLES)),
        ("ocultar_info_sensible", False),
        ("codigo_sala_equipo", "PP-EQUIPO-INTERNO"),
        ("ancho_centro_pct", 56),
        ("animacion_entrada_pendiente", True),
        ("aviso_lateral_activo", None),
        ("alerta_resolviendo_id", None),
        ("alerta_postergando_id", None),
        ("modal_alerta_abierto_id", None),
        ("estado_permiso_notif", "default"),
        ("solicitar_permiso_ahora", False),
        ("aviso_videollamada_activa", None),
    ]:
        if clave not in st.session_state:
            st.session_state[clave] = valor_def


def autenticar_usuario_directo(correo_in, pass_in):
    c_limpio = correo_in.strip().lower()
    p_limpio = pass_in.strip()

    if c_limpio == SUPER_ADMIN_CORREO.lower() and p_limpio == SUPER_ADMIN_PASS:
        return (
            {
                "id": "usr-super-admin",
                "nombre": SUPER_ADMIN_USUARIO,
                "correo": SUPER_ADMIN_CORREO,
                "rol": "Superadministrador",
                "icono": "Analítica / Métricas",
                "permisos": list(FUNCIONES_BASE),
                "beneficios": list(BENEFICIOS_DISPONIBLES),
                "ocultar_sensible": False,
                "guia_vista": True,
            },
            "super-admin-global",
            True,
        )

    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    for cta in cuentas:
        for usr in cta.get("usuarios", []):
            if usr.get("correo", "").strip().lower() == c_limpio and usr.get("password", "") == p_limpio:
                usr_copia = dict(usr)
                if "permisos" not in usr_copia or not isinstance(usr_copia["permisos"], list):
                    usr_copia["permisos"] = list(FUNCIONES_BASE)
                if "beneficios" not in usr_copia or not isinstance(usr_copia["beneficios"], list):
                    usr_copia["beneficios"] = list(BENEFICIOS_DISPONIBLES)
                usr_copia.setdefault("ocultar_sensible", False)
                usr_copia.setdefault("guia_vista", True)
                return usr_copia, cta.get("id_cuenta"), False

    return None, None, False


def obtener_cuenta_por_id(id_cuenta):
    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    for cta in cuentas:
        if cta.get("id_cuenta") == id_cuenta:
            return cta
    return None


def guardar_cuenta_actualizada(cuenta_mod):
    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    ahora_loc = _obtener_hora_local_actual()
    cuenta_mod["usuarios_actuales"] = len(cuenta_mod.get("usuarios", []))
    cuenta_mod["actualizado"] = f"{ahora_loc.strftime('%Y-%m-%d')} {_a_formato_12h(ahora_loc)}"
    nuevas = [c for c in cuentas if c.get("id_cuenta") != cuenta_mod.get("id_cuenta")]
    nuevas.append(cuenta_mod)
    guardar_json(REGISTRO_COMPRADORES_FILE, nuevas)


def aplicar_estilos_pre_app():
    css = """<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
[data-testid="stSidebar"] { display: none; }
.stApp {
    background: radial-gradient(circle at 50% 10%, #0d2b27 0%, #070a0a 60%, #000000 100%);
    color: #f8fafc;
}
.block-container {
    padding-top: 3.4rem;
    padding-bottom: 3rem;
    max-width: 1180px;
}
.stButton > button,
.stFormSubmitButton > button,
.stLinkButton > a {
    background-color: #0b2d29 !important;
    color: #ffffff !important;
    border: 1px solid #10f5d2 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stButton > button *,
.stFormSubmitButton > button *,
.stLinkButton > a * {
    color: #ffffff !important;
}
.stButton > button:hover,
.stFormSubmitButton > button:hover,
.stLinkButton > a:hover {
    background-color: #114740 !important;
    border-color: #67ffe8 !important;
}
.pp-hero-box {
    background: linear-gradient(135deg, rgba(12, 22, 21, 0.96), rgba(10, 48, 43, 0.85));
    border: 1px solid rgba(16, 245, 210, 0.35);
    border-radius: 18px;
    padding: 24px 28px;
    margin-bottom: 24px;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55);
}
.pp-brand-heading {
    font-size: 2.3rem;
    font-weight: 900;
    letter-spacing: 1.5px;
    color: #ffffff;
    margin: 0;
    line-height: 1.15;
}
.pp-brand-sub {
    color: #10f5d2;
    font-size: 0.95rem;
    font-weight: 700;
    letter-spacing: 1.6px;
    text-transform: uppercase;
    margin-top: 6px;
}
.pp-card-panel {
    background: #0b1010;
    border: 1px solid rgba(16, 245, 210, 0.22);
    border-radius: 16px;
    padding: 22px 24px;
    margin-bottom: 20px;
}
</style>"""
    st.markdown(css, unsafe_allow_html=True)


def aplicar_estilos_app_activa(tema, fondo_clave):
    es_claro = tema == "claro"
    bg_base = "#f8fafc" if es_claro else "#000000"

    if fondo_clave == "Negro sólido":
        fondo_css = "background-image: none; background-color: transparent;"
    else:
        b64_fondo = img_a_base64(fondo_clave)
        if b64_fondo:
            fondo_css = (
                f"background-image: url('data:image/jpeg;base64,{b64_fondo}'); "
                f"background-size: 320px; background-repeat: repeat; background-color: transparent;"
            )
        else:
            fondo_css = "background-image: none; background-color: transparent;"

    bg_card = "rgba(255, 255, 255, 0.95)" if es_claro else "rgba(11, 16, 16, 0.94)"
    texto_principal = "#090d0c" if es_claro else "#ffffff"
    texto_suave = "#334155" if es_claro else "#cbd5e1"
    borde_suave = "rgba(15, 23, 42, 0.18)" if es_claro else "rgba(16, 245, 210, 0.25)"
    acento = "#0f766e" if es_claro else "#10f5d2"
    btn_bg = "#0f766e" if es_claro else "#0b2d29"
    btn_bg_hover = "#0d9488" if es_claro else "#114740"

    anim_css = """
    @keyframes ppEntradaLogo {
        0% { opacity: 0; transform: scale(0.72) rotate(-8deg); }
        65% { opacity: 1; transform: scale(1.08) rotate(2deg); }
        100% { opacity: 1; transform: scale(1) rotate(0deg); }
    }
    @keyframes ppEntradaTitulo {
        0% { opacity: 0; transform: translateX(-22px); letter-spacing: 4px; }
        70% { opacity: 1; transform: translateX(4px); }
        100% { opacity: 1; transform: translateX(0); letter-spacing: 1px; }
    }
    .pp-anim-logo {
        animation: ppEntradaLogo 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
        transition: transform 0.25s ease;
    }
    .pp-anim-logo:hover {
        transform: scale(1.07) rotate(2deg);
    }
    .pp-anim-titulo {
        animation: ppEntradaTitulo 0.95s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    """ if st.session_state.get("animacion_entrada_pendiente", False) else """
    .pp-anim-logo {
        transition: transform 0.25s ease;
    }
    .pp-anim-logo:hover {
        transform: scale(1.05);
    }
    """

    css = f"""<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
[data-testid="stSidebar"] {{ display: none; }}
iframe[height="0"] {{
    display: none !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}}
.stApp {{
    background-color: {bg_base} !important;
    color: {texto_principal} !important;
}}
#pp-fondo-dinamico {{
    position: fixed;
    top: 0;
    left: 0;
    width: 100vw;
    height: 100vh;
    {fondo_css}
    opacity: 0.25;
    pointer-events: none;
    z-index: 0;
}}
.block-container {{
    position: relative;
    z-index: 1;
    padding-top: 2.6rem;
    padding-bottom: 2.5rem;
    max-width: 98% !important;
}}
.stButton > button,
.stFormSubmitButton > button,
.stLinkButton > a {{
    background-color: {btn_bg} !important;
    color: #ffffff !important;
    border: 1px solid {acento} !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
    min-height: 40px !important;
    padding: 6px 10px !important;
    white-space: normal !important;
    line-height: 1.2 !important;
}}
.stButton > button *,
.stFormSubmitButton > button *,
.stLinkButton > a * {{
    color: #ffffff !important;
    white-space: normal !important;
}}
.stButton > button:hover,
.stFormSubmitButton > button:hover,
.stLinkButton > a:hover {{
    background-color: {btn_bg_hover} !important;
    color: #ffffff !important;
}}
.pp-panel-box {{
    background: {bg_card};
    border: 1px solid {borde_suave};
    border-radius: 16px;
    padding: 16px 18px;
    margin-bottom: 14px;
    box-shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
}}
.pp-workspace-box {{
    background: {bg_card};
    border: 1px solid {acento};
    border-radius: 12px;
    padding: 7px 11px 4px 11px;
}}
.pp-workspace-box-title {{
    font-size: 0.74rem;
    font-weight: 800;
    color: {texto_principal};
    text-align: center;
    margin-bottom: 2px;
}}
.pp-monito-dialog {{
    background: linear-gradient(135deg, rgba(16, 28, 34, 0.96), rgba(11, 52, 46, 0.92));
    border: 1px solid #f59e0b;
    border-radius: 12px;
    padding: 10px 12px;
    margin: 6px 0 8px 0;
    display: flex;
    align-items: center;
    gap: 10px;
}}
.pp-monito-avatar {{
    font-size: 1.6rem;
    line-height: 1;
}}
.pp-monito-bubble {{
    font-size: 0.84rem;
    font-weight: 700;
    color: #ffffff;
}}
.pp-user-pill {{
    display: inline-flex;
    align-items: center;
    gap: 10px;
    padding: 8px 14px;
    border-radius: 999px;
    background: {bg_card};
    border: 1px solid {acento};
    color: {texto_principal};
    font-weight: 700;
    font-size: 0.9rem;
}}
.pp-user-pill i {{
    color: {acento};
}}
.pp-holo-bubble {{
    background: linear-gradient(145deg, rgba(6, 24, 38, 0.96), rgba(9, 44, 56, 0.92));
    border: 2px solid #38bdf8;
    border-radius: 18px;
    padding: 18px 22px;
    margin-bottom: 12px;
    box-shadow: 0 0 24px rgba(56, 189, 248, 0.45), 0 0 42px rgba(16, 245, 210, 0.22);
    transform: perspective(800px) rotateX(2deg);
}}
.pp-holo-arrow-big {{
    font-size: 2.1rem;
    font-weight: 900;
    color: #38bdf8;
    text-shadow: 0 0 14px rgba(56, 189, 248, 0.95), 0 0 24px rgba(16, 245, 210, 0.65);
    line-height: 1;
}}
.pp-alerta-card {{
    background: {bg_card};
    border: 1px solid {borde_suave};
    border-radius: 14px;
    padding: 13px 15px;
    margin-bottom: 8px;
}}
.pp-alerta-header {{
    display: flex;
    align-items: center;
    gap: 9px;
    font-weight: 800;
    font-size: 0.94rem;
    color: {texto_principal};
}}
.pp-foco {{
    width: 12px;
    height: 12px;
    border-radius: 50%;
    display: inline-block;
    flex-shrink: 0;
}}
.pp-foco-verde {{
    background: #22c55e;
    box-shadow: 0 0 10px #22c55e, 0 0 18px rgba(34, 197, 94, 0.7);
}}
.pp-foco-amarillo {{
    background: #eab308;
    box-shadow: 0 0 10px #eab308, 0 0 18px rgba(234, 179, 8, 0.7);
}}
.pp-foco-rojo {{
    background: #ef4444;
    box-shadow: 0 0 10px #ef4444, 0 0 18px rgba(239, 68, 68, 0.75);
}}
.pp-alerta-msg {{
    font-size: 0.86rem;
    color: {texto_suave};
    margin: 6px 0 5px 21px;
}}
.pp-alerta-meta {{
    font-size: 0.75rem;
    color: {texto_suave};
    margin-left: 21px;
}}
{anim_css}
</style>
<div id="pp-fondo-dinamico"></div>"""
    st.markdown(css, unsafe_allow_html=True)


def render_encabezado_grande():
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    logo_img = (
        f'<img src="data:image/png;base64,{logo_b64}" '
        f'class="pp-anim-logo" '
        f'style="width:168px; height:168px; object-fit:contain; mix-blend-mode:screen;" '
        f'alt="Logo PERFECT POINT">'
        if logo_b64
        else ""
    )
    html = f"""<div class="pp-hero-box" style="display:flex; align-items:center; gap:24px;">
<div>{logo_img}</div>
<div class="pp-anim-titulo">
<p class="pp-brand-heading">PERFECT POINT</p>
<p class="pp-brand-sub">Point Grid Media Agency • Gestión de Marketing Multi-Marca</p>
</div>
</div>"""
    st.markdown(html, unsafe_allow_html=True)


def render_guia_holograma_3d():
    if not st.session_state.guia_holo_3d_abierta:
        return

    idx = max(0, min(len(PASOS_GUIA_3D) - 1, int(st.session_state.paso_guia_3d)))
    paso = PASOS_GUIA_3D[idx]

    st.markdown(
        f"""<div class="pp-holo-bubble">
<div style="display:flex; justify-content:space-between; align-items:center; gap:12px;">
<div>
<div style="font-size:0.78rem; font-weight:800; letter-spacing:1.4px; color:#38bdf8; text-transform:uppercase;">
{paso["titulo"]} ({idx + 1}/{len(PASOS_GUIA_3D)}) • {paso["zona"]}
</div>
<div style="font-size:1.05rem; font-weight:700; color:#ffffff; margin-top:6px;">
“{paso["texto"]}”
</div>
</div>
<div class="pp-holo-arrow-big">{paso["flecha"]}</div>
</div>
</div>""",
        unsafe_allow_html=True,
    )

    b_atras, b_sig, b_cerrar = st.columns([1.2, 1.2, 1.2])
    with b_atras:
        if st.button("⬅️ Atrás", key="btn_guia_atras", disabled=(idx == 0), use_container_width=True):
            st.session_state.paso_guia_3d = max(0, idx - 1)
            st.rerun()
    with b_sig:
        if st.button("Siguiente ➡️", key="btn_guia_siguiente", disabled=(idx == len(PASOS_GUIA_3D) - 1), use_container_width=True):
            st.session_state.paso_guia_3d = min(len(PASOS_GUIA_3D) - 1, idx + 1)
            st.rerun()
    with b_cerrar:
        if st.button("✖ Cerrar Guía", key="btn_cerrar_guia_holo", use_container_width=True):
            st.session_state.guia_holo_3d_abierta = False
            st.session_state.paso_guia_3d = 0
            u_act = st.session_state.usuario_activo
            if u_act:
                u_act["guia_vista"] = True
                if not st.session_state.es_super_admin_plataforma and st.session_state.id_cuenta_activa:
                    cta = obtener_cuenta_por_id(st.session_state.id_cuenta_activa)
                    if cta:
                        for mu in cta.get("usuarios", []):
                            if mu.get("id") == u_act.get("id"):
                                mu["guia_vista"] = True
                        guardar_cuenta_actualizada(cta)
            st.rerun()


def render_portada_acceso_directo():
    render_encabezado_grande()

    col_l, col_c, col_r = st.columns([1.2, 2.6, 1.2])
    with col_c:
        st.markdown('<div class="pp-card-panel">', unsafe_allow_html=True)
        tab_login, tab_registro = st.tabs(["🔑 Iniciar Sesión en PERFECT POINT", "✨ Crear Cuenta Nueva (Administrador)"])

        with tab_login:
            st.caption("Ingresa directamente con el correo y contraseña asignados a tu usuario.")
            with st.form("form_login_directo_pp"):
                correo_in = st.text_input("Correo electrónico", placeholder="usuario@tumarca.com")
                pass_in = st.text_input("Contraseña", type="password", placeholder="Tu contraseña")
                entrar = st.form_submit_button("Entrar a PERFECT POINT", use_container_width=True)

                if entrar:
                    if not correo_in.strip() or not pass_in.strip():
                        st.warning("Ingresa tu correo y contraseña.")
                    else:
                        usr_ok, cta_id, es_sa = autenticar_usuario_directo(correo_in, pass_in)
                        if usr_ok:
                            st.session_state.usuario_activo = usr_ok
                            st.session_state.id_cuenta_activa = cta_id
                            st.session_state.es_super_admin_plataforma = es_sa
                            st.session_state.beneficios_activos = list(usr_ok.get("beneficios", BENEFICIOS_DISPONIBLES))
                            st.session_state.ocultar_info_sensible = bool(usr_ok.get("ocultar_sensible", False))
                            st.session_state.animacion_entrada_pendiente = True
                            es_nuevo_sin_guia = not bool(usr_ok.get("guia_vista", True))
                            st.session_state.guia_holo_3d_abierta = es_nuevo_sin_guia
                            st.session_state.paso_guia_3d = 0
                            permitidos = obtener_secciones_usuario(usr_ok, es_sa)
                            st.session_state.seccion_activa = permitidos[0] if permitidos else FUNCIONES_BASE[0]
                            st.rerun()
                        else:
                            st.error("Correo o contraseña incorrectos. Verifica los datos compartidos por tu administrador.")

        with tab_registro:
            st.caption(
                "Para clientes nuevos de **PERFECT POINT**. "
                "El plan base incluye **3 usuarios** (tu Administrador + 2 usuarios de equipo)."
            )
            with st.form("form_crear_admin_nuevo"):
                nombre = st.text_input("Nombre del Administrador o Agencia", placeholder="Ej. Luis / Mi Agencia")
                correo = st.text_input("Correo electrónico", placeholder="admin@tumarca.com")
                password = st.text_input("Contraseña", type="password", placeholder="Crea una contraseña")
                crear_cta = st.form_submit_button("Crear Cuenta y Entrar", use_container_width=True)

                if crear_cta:
                    c_limpio = correo.strip().lower()
                    p_limpio = password.strip()
                    n_limpio = nombre.strip()

                    if not n_limpio or not c_limpio or not p_limpio:
                        st.warning("Completa nombre, correo y contraseña.")
                    else:
                        usr_existe, _, _ = autenticar_usuario_directo(c_limpio, p_limpio)
                        cuentas_existentes = cargar_json(REGISTRO_COMPRADORES_FILE, [])
                        correo_duplicado = c_limpio == SUPER_ADMIN_CORREO.lower() or any(
                            u.get("correo", "").strip().lower() == c_limpio
                            for c in cuentas_existentes
                            for u in c.get("usuarios", [])
                        )
                        if usr_existe or correo_duplicado:
                            st.error("Ese correo ya está registrado. Inicia sesión en la pestaña 'Iniciar Sesión'.")
                        else:
                            id_nueva = f"cta-{int(datetime.now().timestamp())}"
                            admin_perfil = {
                                "id": f"usr-admin-{int(datetime.now().timestamp())}",
                                "nombre": n_limpio,
                                "correo": correo.strip(),
                                "password": p_limpio,
                                "rol": "Administrador",
                                "icono": "Analítica / Métricas",
                                "permisos": list(FUNCIONES_BASE),
                                "beneficios": list(BENEFICIOS_DISPONIBLES),
                                "ocultar_sensible": False,
                                "guia_vista": False,
                            }
                            nueva_cuenta = {
                                "id_cuenta": id_nueva,
                                "admin_nombre": n_limpio,
                                "admin_correo": correo.strip(),
                                "usuarios_actuales": 1,
                                "limite_usuarios": MAX_USUARIOS_PLAN_BASICO,
                                "usuarios": [admin_perfil],
                                "solicitudes_extra": [],
                                "actualizado": f"{_obtener_hora_local_actual().strftime('%Y-%m-%d')} {_a_formato_12h(_obtener_hora_local_actual())}",
                            }
                            cuentas_existentes.append(nueva_cuenta)
                            guardar_json(REGISTRO_COMPRADORES_FILE, cuentas_existentes)

                            st.session_state.usuario_activo = admin_perfil
                            st.session_state.id_cuenta_activa = id_nueva
                            st.session_state.es_super_admin_plataforma = False
                            st.session_state.beneficios_activos = list(BENEFICIOS_DISPONIBLES)
                            st.session_state.ocultar_info_sensible = False
                            st.session_state.animacion_entrada_pendiente = True
                            st.session_state.guia_holo_3d_abierta = True
                            st.session_state.paso_guia_3d = 0
                            st.session_state.seccion_activa = FUNCIONES_BASE[0]
                            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def obtener_secciones_usuario(usuario, es_super_admin):
    if es_super_admin:
        return list(FUNCIONES_BASE) + ["👥 equipo y permisos", "🔐 admin de cuentas"]

    rol = usuario.get("rol", "Usuario")
    if rol == "Administrador":
        return list(FUNCIONES_BASE) + ["👥 equipo y permisos"]

    permisos = usuario.get("permisos", [])
    validos = [p for p in FUNCIONES_BASE if p in permisos]
    return validos if validos else [FUNCIONES_BASE[0]]


def render_titulo_centro_con_logo():
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    logo_img = (
        f'<img src="data:image/png;base64,{logo_b64}" '
        f'class="pp-anim-logo" '
        f'style="width:76px; height:76px; object-fit:contain; mix-blend-mode:screen; vertical-align:middle;" '
        f'alt="Logo PERFECT POINT">'
        if logo_b64
        else ""
    )
    html = f"""<div style="display:flex; align-items:center; gap:16px; margin-bottom:6px;">
{logo_img}
<h2 class="pp-anim-titulo" style="margin:0; font-size:2rem; font-weight:900; letter-spacing:1px;">PERFECT POINT</h2>
</div>"""
    st.markdown(html, unsafe_allow_html=True)


def render_barra_funciones_horizontal(secciones_permitidas):
    por_fila = 4
    for inicio in range(0, len(secciones_permitidas), por_fila):
        fila = secciones_permitidas[inicio : inicio + por_fila]
        cols = st.columns(len(fila), gap="small")
        for idx_rel, nombre_sec in enumerate(fila):
            idx_global = inicio + idx_rel
            color_hex = FUNCIONES_COLOR.get(nombre_sec, "#10f5d2")
            activa = st.session_state.seccion_activa == nombre_sec
            borde_activo = f"box-shadow: 0 0 14px {color_hex}66; border: 2px solid {color_hex} !important;" if activa else ""
            indicador = (
                f'<div style="height:3px; border-radius:999px; background:{color_hex}; '
                f'box-shadow:0 0 10px {color_hex}; margin-bottom:4px;"></div>'
                if activa
                else f'<div style="height:3px; border-radius:999px; background:{color_hex}55; margin-bottom:4px;"></div>'
            )
            with cols[idx_rel]:
                st.markdown(
                    f"""{indicador}
                    <style>
                    div[data-testid="stButton"] > button[key="func_h_{idx_global}_{nombre_sec}"] {{
                        {borde_activo}
                    }}
                    </style>""",
                    unsafe_allow_html=True,
                )
                etiqueta = f"▸ {nombre_sec}" if activa else nombre_sec
                if st.button(etiqueta, key=f"func_h_{idx_global}_{nombre_sec}", use_container_width=True):
                    st.session_state.seccion_activa = nombre_sec
                    st.rerun()


def render_aviso_invitacion_videollamada():
    info_vid = st.session_state.get("aviso_videollamada_activa")
    if not info_vid:
        return
    with st.container(border=True):
        c_txt, c_btn, c_x = st.columns([4.2, 1.8, 0.8], gap="small")
        with c_txt:
            st.markdown(
                f"📹 **Notificación enviada a tu equipo** • **{info_vid.get('autor', '')}** inició la sala **`{info_vid.get('sala', '')}`**."
            )
        with c_btn:
            st.link_button("🚀 Unirme a la sala", info_vid.get("url", VIDEOLLAMADA_BASE_URL), use_container_width=True)
        with c_x:
            if st.button("✖", key="btn_cerrar_aviso_vid", use_container_width=True):
                st.session_state.aviso_videollamada_activa = None
                st.rerun()


def render_topbar_usuario_y_fondos():
    c_izq, c_der = st.columns([1.45, 5.15], gap="small")

    with c_izq:
        u = st.session_state.usuario_activo
        fa_icon = ICONOS_MARKETING.get(u.get("icono", ""), "fa-user-check")
        pill_html = f"""<div class="pp-user-pill">
<i class="fa-solid {fa_icon}"></i>
<span>{u["nombre"]}</span>
<span style="opacity:0.8; font-size:0.78rem;">• {u["rol"]}</span>
</div>"""
        st.markdown(pill_html, unsafe_allow_html=True)

    with c_der:
        s1, s2, s3, s4, s5, s6, s7 = st.columns([1.95, 0.85, 1.15, 0.95, 1.15, 1.0, 0.75], gap="small")
        with s1:
            st.markdown(
                '<div class="pp-workspace-box"><div class="pp-workspace-box-title">Ajusta tu espacio de trabajo</div>',
                unsafe_allow_html=True,
            )
            nuevo_ancho = st.slider(
                "Ajusta tu espacio de trabajo",
                min_value=45,
                max_value=85,
                value=int(st.session_state.get("ancho_centro_pct", 56)),
                step=1,
                key="slider_ancho_centro_manual",
                label_visibility="collapsed",
                help="Arrastra para ajustar manualmente el ancho del espacio central",
            )
            st.markdown("</div>", unsafe_allow_html=True)
            if nuevo_ancho != st.session_state.get("ancho_centro_pct", 56):
                st.session_state.ancho_centro_pct = nuevo_ancho
        with s2:
            nuevo_tema = st.selectbox(
                "Modo",
                ["oscuro", "claro"],
                index=0 if st.session_state.tema_app == "oscuro" else 1,
                key="sel_tema_app",
                label_visibility="collapsed",
            )
            if nuevo_tema != st.session_state.tema_app:
                st.session_state.tema_app = nuevo_tema
                st.rerun()
        with s3:
            fondos = ["Negro sólido", "pp negro.jpg", "pp blanco.jpg", "pp verde.jpg"]
            idx_f = fondos.index(st.session_state.fondo_clave) if st.session_state.fondo_clave in fondos else 0
            nuevo_fondo = st.selectbox(
                "Fondo personalizado",
                fondos,
                index=idx_f,
                key="sel_fondo_app",
                label_visibility="collapsed",
            )
            if nuevo_fondo != st.session_state.fondo_clave:
                st.session_state.fondo_clave = nuevo_fondo
                st.rerun()
        with s4:
            if st.button("✨ Guía 3D", key="btn_toggle_guia_3d", use_container_width=True):
                st.session_state.guia_holo_3d_abierta = not st.session_state.guia_holo_3d_abierta
                st.session_state.paso_guia_3d = 0
                st.rerun()
        with s5:
            if st.button("📹 Videollamada", key="btn_topbar_videollamada", use_container_width=True):
                invitar_y_construir_url_videollamada()
                st.rerun()
        with s6:
            st.link_button("💬 Soporte WA", url_soporte_whatsapp(), use_container_width=True)
        with s7:
            if st.button("Salir", use_container_width=True):
                st.session_state.usuario_activo = None
                st.session_state.id_cuenta_activa = None
                st.session_state.es_super_admin_plataforma = False
                st.session_state.confirmar_borrado_id = None
                st.session_state.confirmar_borrar_marca = False
                st.session_state.guia_holo_3d_abierta = False
                st.session_state.paso_guia_3d = 0
                st.session_state.aviso_videollamada_activa = None
                st.rerun()


def _activar_marca_en_db(db, nombre_marca):
    db["marca_activa"] = nombre_marca
    st.session_state.marca_activa = nombre_marca
    st.session_state.confirmar_borrar_marca = False
    for k in ("presupuestos", "gastos", "contenidos", "parrilla", "eventos", "resultados", "archivos"):
        db[k] = db["marcas"][nombre_marca][k]
    guardar_json(DATOS_MARKETING_FILE, dict(db))


def render_panel_izquierdo_config_y_marcas():
    asegurar_db_en_session()
    db = st.session_state.db

    st.markdown('<div class="pp-panel-box">', unsafe_allow_html=True)
    st.markdown("### ⚙️ Configuración y Marcas")
    st.markdown("**🔑 Token IA (Gemini)**")
    api_actual = db.get("gemini_api_key", "")
    api_input = st.text_input(
        "Ingresa tu API Key:",
        value=api_actual,
        type="password",
        key="input_gemini_key",
    )
    if st.button("💾 Guardar Token", key="btn_guardar_token", use_container_width=True):
        db["gemini_api_key"] = api_input.strip()
        guardar_json(DATOS_MARKETING_FILE, dict(db))
        st.rerun()

    if db.get("gemini_api_key"):
        st.success("IA conectada globalmente")
    else:
        st.caption("Sin token guardado aún")

    st.divider()
    st.markdown("**🏷️ Gestión de Marcas**")
    marcas_keys = list(db["marcas"].keys())
    marca_actual = db.get("marca_activa", marcas_keys[0])
    idx_m = marcas_keys.index(marca_actual) if marca_actual in marcas_keys else 0

    marca_elegida = st.selectbox(
        "Marca activa:",
        marcas_keys,
        index=idx_m,
        key="sel_marca_activa_panel",
    )
    if marca_elegida != db.get("marca_activa"):
        _activar_marca_en_db(db, marca_elegida)
        st.rerun()

    logo_marca_actual = db["marcas"][marca_actual].get("logo_b64")
    if logo_marca_actual:
        st.markdown(
            f'<div style="display:flex; align-items:center; gap:10px; margin:6px 0 10px 0;">'
            f'<img src="data:image/png;base64,{logo_marca_actual}" style="width:46px; height:46px; object-fit:contain; border-radius:8px; border:1px solid rgba(16,245,210,0.4); background:#050808; padding:3px;" alt="Logo {marca_actual}">'
            f'<span style="font-size:0.82rem; font-weight:700;">Logo de {marca_actual}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    with st.expander("🖼️ Editar logo de marca activa", expanded=False):
        logo_edit_file = st.file_uploader(
            "Subir nuevo logo (PNG/JPG)",
            type=["png", "jpg", "jpeg", "webp"],
            key=f"up_logo_edit_{marca_actual}",
        )
        if st.button("💾 Actualizar logo de marca", key="btn_guardar_logo_marca_act", use_container_width=True):
            b64_nuevo = archivo_subido_a_base64(logo_edit_file)
            if b64_nuevo:
                db["marcas"][marca_actual]["logo_b64"] = b64_nuevo
                guardar_json(DATOS_MARKETING_FILE, dict(db))
                st.rerun()
            else:
                st.warning("Selecciona una imagen primero.")
        if logo_marca_actual and st.button("🗑️ Quitar logo de marca", key="btn_quitar_logo_marca_act", use_container_width=True):
            db["marcas"][marca_actual]["logo_b64"] = None
            guardar_json(DATOS_MARKETING_FILE, dict(db))
            st.rerun()

    if len(db["marcas"]) > 1:
        if st.button("🗑️ Borrar marca activa", key="btn_pedir_borrar_marca", use_container_width=True):
            st.session_state.confirmar_borrar_marca = True
            st.rerun()

        if st.session_state.confirmar_borrar_marca:
            st.warning(f"⚠️ **¿Estás seguro que quieres borrarlo?** Se eliminará la marca **{marca_actual}**.")
            bm1, bm2 = st.columns(2)
            with bm1:
                if st.button("✅ Sí, borrar", key="btn_confirmar_borrar_marca", use_container_width=True):
                    del db["marcas"][marca_actual]
                    restantes = list(db["marcas"].keys())
                    _activar_marca_en_db(db, restantes[0])
                    st.rerun()
            with bm2:
                if st.button("❌ Cancelar", key="btn_cancelar_borrar_marca", use_container_width=True):
                    st.session_state.confirmar_borrar_marca = False
                    st.rerun()

    st.divider()
    nueva_marca = st.text_input("Crear nueva marca:", key="input_nueva_marca")
    logo_nueva_file = st.file_uploader(
        "Logo de la nueva marca (opcional)",
        type=["png", "jpg", "jpeg", "webp"],
        key="up_logo_nueva_marca",
    )
    if st.button("➕ Crear / Enlazar Marca", key="btn_guardar_marca", use_container_width=True):
        limpia = nueva_marca.strip()
        if limpia and limpia not in db["marcas"]:
            marca_obj = estructura_marca_vacia()
            marca_obj["logo_b64"] = archivo_subido_a_base64(logo_nueva_file)
            db["marcas"][limpia] = marca_obj
            _activar_marca_en_db(db, limpia)
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def _render_controles_resolver_o_postergar(alerta, idx_sufijo):
    aid = alerta.get("id")
    if not aid:
        return

    if st.session_state.get("alerta_resolviendo_id") == aid:
        with st.form(key=f"form_res_{aid}_{idx_sufijo}"):
            nota_txt = st.text_input(
                "¿Cómo se resolvió?",
                placeholder="Ej. Ya le llamé a Juan",
            )
            c1, c2 = st.columns(2, gap="small")
            with c1:
                conf = st.form_submit_button("Confirmar", use_container_width=True)
            with c2:
                canc = st.form_submit_button("Cancelar", use_container_width=True)

            if conf:
                _resolver_alerta_por_id(aid, nota_resolucion=nota_txt)
                st.rerun()
            elif canc:
                st.session_state.alerta_resolviendo_id = None
                st.rerun()

    if st.session_state.get("alerta_postergando_id") == aid:
        with st.container(border=True):
            st.markdown(
                """<div class="pp-monito-dialog">
<div class="pp-monito-avatar">🤖</div>
<div class="pp-monito-bubble">Ya no postergues¡¡ Debes avanzar</div>
</div>""",
                unsafe_allow_html=True,
            )
            p1, p2, p3 = st.columns(3, gap="small")
            with p1:
                if st.button("+30 min", key=f"btn_pos_30_{aid}_{idx_sufijo}", use_container_width=True):
                    _postergar_alerta_por_id(aid, minutos=30)
                    st.rerun()
            with p2:
                if st.button("+1 hora", key=f"btn_pos_60_{aid}_{idx_sufijo}", use_container_width=True):
                    _postergar_alerta_por_id(aid, minutos=60)
                    st.rerun()
            with p3:
                if st.button("Cancelar", key=f"btn_canc_pos_{aid}_{idx_sufijo}", use_container_width=True):
                    st.session_state.alerta_postergando_id = None
                    st.rerun()


@st.fragment(run_every="10s")
def _vigilante_tiempo_real_alertas():
    id_cuenta = st.session_state.id_cuenta_activa or "default"
    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    activas_todas = todas_alertas[id_cuenta]["activas"]
    usuario_actual = st.session_state.usuario_activo or {}
    activas_visibles = [a for a in activas_todas if alerta_visible_para_usuario(a, usuario_actual)]

    solicitar_ahora = bool(st.session_state.get("solicitar_permiso_ahora", False))
    if solicitar_ahora:
        st.session_state.solicitar_permiso_ahora = False

    _sincronizar_motor_notificaciones_en_parent(activas_visibles, solicitar_permiso=solicitar_ahora)

    ahora_local = _obtener_hora_local_actual()
    for idx, a in enumerate(activas_visibles):
        dt_p = _parsear_dt_programada(a.get("programada_para", ""))
        if dt_p and dt_p <= ahora_local:
            clave_u = f"due-{a.get('id', idx)}-{a.get('programada_para', '')}"
            era_nuevo = clave_u not in st.session_state.get("notificaciones_disparadas", [])
            activar_aviso_en_hora(a, clave_u)
            if era_nuevo:
                st.session_state.modal_alerta_abierto_id = a.get("id")
                st.rerun()


def render_micro_alertas_en_pantalla():
    id_cuenta = st.session_state.id_cuenta_activa or "default"
    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    datos_alerta = todas_alertas[id_cuenta]
    activas_todas = datos_alerta["activas"]
    archivadas = datos_alerta["archivadas"]
    usuario_actual = st.session_state.usuario_activo or {}
    autor_actual = usuario_actual.get("nombre", "Usuario")
    integrantes = obtener_integrantes_cuenta(id_cuenta)
    ahora_local = _obtener_hora_local_actual()

    perm_raw = st.session_state.get("estado_permiso_notif", "default")
    estado_on_off = "ON" if perm_raw == "granted" else "OFF"
    color_estado = "#22c55e" if estado_on_off == "ON" else "#f59e0b"

    st.markdown('<div class="pp-panel-box">', unsafe_allow_html=True)
    st.markdown("### 🔔 Alertas y Recordatorios")
    st.markdown(
        f'<div style="font-size:0.8rem; font-weight:800; margin-bottom:6px; color:{color_estado};">'
        f'Estado de notificaciones: {estado_on_off}</div>',
        unsafe_allow_html=True,
    )
    if st.button("🔔 Activar mis notificaciones", key="btn_activar_mis_notif", use_container_width=True):
        st.session_state.solicitar_permiso_ahora = True
        st.rerun()

    with st.expander("➕ Programar / crear recordatorio", expanded=False):
        tipo_dest = st.radio(
            "¿Para quién es este recordatorio?",
            ["Para mí", "Para todo el equipo", "Para alguien en específico"],
            horizontal=False,
            key="radio_destino_alerta",
        )
        persona_sel = ""
        if tipo_dest == "Para alguien en específico":
            persona_sel = st.selectbox("Selecciona integrante:", integrantes, key="sel_persona_alerta")

        with st.form("form_alerta_programada", clear_on_submit=True):
            sel_nivel = st.selectbox(
                "Foquito",
                [
                    ("verde", "🟢 Verde • Recordatorio"),
                    ("amarillo", "🟡 Amarillo • Aviso"),
                    ("rojo", "🔴 Rojo • Urgencia"),
                ],
                format_func=lambda x: x[1],
            )
            tit = st.text_input("Título")
            msg = st.text_area("Mensaje", height=70)

            sugerida = ahora_local + timedelta(minutes=2)
            h24_sug = sugerida.hour
            per_sug = "PM" if h24_sug >= 12 else "AM"
            h12_sug = h24_sug % 12 or 12

            fecha_prog = st.date_input("Fecha", value=ahora_local.date())
            c_h12, c_m, c_p = st.columns(3, gap="small")
            with c_h12:
                horas_12_lista = list(range(1, 13))
                hora_12 = st.selectbox("Hora", horas_12_lista, index=horas_12_lista.index(h12_sug))
            with c_m:
                min_sel = st.selectbox("Min", list(range(0, 60)), index=sugerida.minute, format_func=lambda x: f"{x:02d}")
            with c_p:
                periodo_ampm = st.selectbox("AM/PM", ["AM", "PM"], index=0 if per_sug == "AM" else 1)

            if st.form_submit_button("Guardar recordatorio"):
                if tit.strip() and msg.strip():
                    nv = sel_nivel[0]
                    cat = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nv]
                    dt_prog = _construir_dt_desde_12h(fecha_prog, hora_12, min_sel, periodo_ampm)
                    prog_dt_24 = dt_prog.strftime("%Y-%m-%d %H:%M")
                    prog_dt_12 = f"{dt_prog.strftime('%Y-%m-%d')} {_a_formato_12h(dt_prog)}"

                    if tipo_dest == "Para mí":
                        dest_tipo = "mi"
                        dest_persona = autor_actual
                        dest_etiqueta = f"Para mí ({autor_actual})"
                    elif tipo_dest == "Para alguien en específico":
                        dest_tipo = "persona"
                        dest_persona = persona_sel
                        dest_etiqueta = f"Para {persona_sel}"
                    else:
                        dest_tipo = "equipo"
                        dest_persona = ""
                        dest_etiqueta = "Para todo el equipo"

                    alerta_id_nuevo = f"al-{int(datetime.now().timestamp() * 1000)}"
                    nueva_alerta = {
                        "id": alerta_id_nuevo,
                        "nivel": nv,
                        "categoria": cat,
                        "titulo": tit.strip(),
                        "mensaje": msg.strip(),
                        "creado_por": autor_actual,
                        "destino_tipo": dest_tipo,
                        "destino_persona": dest_persona,
                        "destino_etiqueta": dest_etiqueta,
                        "fecha_creacion": f"{ahora_local.strftime('%Y-%m-%d')} {_a_formato_12h(ahora_local)}",
                        "programada_para": prog_dt_24,
                        "programada_12h": prog_dt_12,
                    }
                    activas_todas.insert(0, nueva_alerta)
                    todas_alertas[id_cuenta]["activas"] = activas_todas
                    guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                    st.rerun()

    if st.button("🗑️ Borrar todo el historial", key="btn_borrar_todo_historial", use_container_width=True):
        todas_alertas[id_cuenta] = {"activas": [], "archivadas": []}
        st.session_state.aviso_lateral_activo = None
        st.session_state.alerta_resolviendo_id = None
        st.session_state.alerta_postergando_id = None
        st.session_state.modal_alerta_abierto_id = None
        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
        st.rerun()

    activas_visibles = [a for a in activas_todas if alerta_visible_para_usuario(a, usuario_actual)]

    modal_id = st.session_state.get("modal_alerta_abierto_id")
    if modal_id:
        alerta_modal = next((x for x in activas_visibles if x.get("id") == modal_id), None)
        if alerta_modal:
            mostrar_dialogo_recordatorio_activo(alerta_modal)
        else:
            st.session_state.modal_alerta_abierto_id = None

    if not activas_visibles:
        st.caption("Sin recordatorios activos para tu perfil.")
    else:
        for idx, a in enumerate(activas_visibles):
            nv = a.get("nivel", "verde")
            dt_p = _parsear_dt_programada(a.get("programada_para", ""))
            prog_mostrar = _formatear_prog_para_mostrar(a)
            ya_llego_hora = bool(dt_p) and dt_p <= ahora_local
            estado_prog = "En hora" if ya_llego_hora else "Programado"

            if ya_llego_hora:
                activar_aviso_en_hora(a, f"due-{a.get('id', idx)}-{a.get('programada_para', '')}")

            alerta_html = f"""<div class="pp-alerta-card">
<div class="pp-alerta-header">
<span class="pp-foco pp-foco-{nv}"></span>
<span>{a["categoria"]}: {a["titulo"]}</span>
</div>
<div class="pp-alerta-msg">{a["mensaje"]}</div>
<div class="pp-alerta-meta"><b>{a.get("destino_etiqueta", "Equipo")}</b> • Por: <b>{a.get("creado_por", "Usuario")}</b> • Prog: {prog_mostrar} ({estado_prog})</div>
</div>"""
            st.markdown(alerta_html, unsafe_allow_html=True)

            b_res, b_pos = st.columns(2, gap="small")
            with b_res:
                if st.button("✅ Resolver", key=f"res_alerta_{a['id']}_{idx}", use_container_width=True):
                    st.session_state.alerta_resolviendo_id = a["id"]
                    st.session_state.alerta_postergando_id = None
                    st.rerun()
            with b_pos:
                if st.button("⏱️ Postergar", key=f"pos_alerta_{a['id']}_{idx}", use_container_width=True):
                    st.session_state.alerta_postergando_id = a["id"]
                    st.session_state.alerta_resolviendo_id = None
                    st.rerun()

            _render_controles_resolver_o_postergar(a, idx)

    if archivadas:
        with st.expander(f"📥 Archivadas / Resueltas ({len(archivadas)})", expanded=False):
            for idx_ar, ar in enumerate(list(archivadas)):
                nota_res = ar.get("nota_resolucion", "Resuelto")
                st.markdown(
                    f"**{ar.get('titulo', '')}** — *{nota_res}* (Por {ar.get('acuse_por', '')} • {ar.get('acuse_fecha', '')})"
                )
                if st.button("Eliminar del archivo", key=f"del_arch_{ar['id']}_{idx_ar}"):
                    archivadas.pop(idx_ar)
                    todas_alertas[id_cuenta]["archivadas"] = archivadas
                    guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                    st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)


def ejecutar_modulo_existente(nombre_seccion):
    asegurar_db_en_session()
    mapa = {
        "💰 presupuestos": "modulos.modulo1",
        "🤖 creacion de contenido": "modulos.modulo2",
        "🎨 creativos": "modulos.modulo3",
        "🎪 eventos": "modulos.modulo4",
        "📊 dashboards": "modulos.modulo5",
        "📁 almacen creativo": "modulos.modulo6",
    }
    ruta_mod = mapa.get(nombre_seccion)
    if not ruta_mod:
        return

    try:
        mod = __import__(ruta_mod, fromlist=["*"])
        for fn_nombre in ("run", "render", "main", "mostrar"):
            if hasattr(mod, fn_nombre) and callable(getattr(mod, fn_nombre)):
                getattr(mod, fn_nombre)()
                return
        st.info(f"Módulo `{ruta_mod}` cargado.")
    except ModuleNotFoundError:
        st.warning(f"No se encontró `{ruta_mod}` en `modulos/`.")
    except Exception as exc:
        st.error(f"Error al ejecutar `{ruta_mod}`: {exc}")


def render_centro_funciones():
    st.markdown('<div class="pp-panel-box">', unsafe_allow_html=True)
    render_titulo_centro_con_logo()
    marca_actual = st.session_state.db.get("marca_activa", "")
    logo_marca_b64 = st.session_state.db.get("marcas", {}).get(marca_actual, {}).get("logo_b64")
    if marca_actual:
        badge_logo = (
            f'<img src="data:image/png;base64,{logo_marca_b64}" style="width:24px; height:24px; object-fit:contain; border-radius:5px; vertical-align:middle; margin-right:6px;" alt="{marca_actual}">'
            if logo_marca_b64
            else ""
        )
        st.markdown(
            f'<div style="font-size:0.88rem; margin-bottom:8px;">{badge_logo}Trabajando actualmente en: <b>{marca_actual}</b> • Función activa: <b>{st.session_state.seccion_activa}</b></div>',
            unsafe_allow_html=True,
        )

    secciones = obtener_secciones_usuario(
        st.session_state.usuario_activo,
        st.session_state.es_super_admin_plataforma,
    )
    if st.session_state.seccion_activa not in secciones:
        st.session_state.seccion_activa = secciones[0]

    render_barra_funciones_horizontal(secciones)
    st.divider()

    seleccion = st.session_state.seccion_activa
    if seleccion == "👥 equipo y permisos":
        render_seccion_equipo_permisos(
            cargar_json_fn=cargar_json,
            guardar_cuenta_fn=guardar_cuenta_actualizada,
            obtener_cuenta_fn=obtener_cuenta_por_id,
            archivo_cuentas=REGISTRO_COMPRADORES_FILE,
            max_usuarios_basico=MAX_USUARIOS_PLAN_BASICO,
            super_admin_usuario=SUPER_ADMIN_USUARIO,
            super_admin_correo=SUPER_ADMIN_CORREO,
            iconos_marketing=ICONOS_MARKETING,
            funciones_base=FUNCIONES_BASE,
            beneficios_disponibles=BENEFICIOS_DISPONIBLES,
        )
    elif seleccion == "🔐 admin de cuentas" and st.session_state.es_super_admin_plataforma:
        render_seccion_admin_cuentas(
            cargar_json_fn=cargar_json,
            guardar_json_fn=guardar_json,
            guardar_cuenta_fn=guardar_cuenta_actualizada,
            archivo_cuentas=REGISTRO_COMPRADORES_FILE,
            max_usuarios_basico=MAX_USUARIOS_PLAN_BASICO,
            super_admin_correo=SUPER_ADMIN_CORREO,
        )
    else:
        ejecutar_modulo_existente(seleccion)
    st.markdown("</div>", unsafe_allow_html=True)


def main():
    inicializar_estado_limpio_por_sesion()

    if not st.session_state.usuario_activo:
        aplicar_estilos_pre_app()
        render_portada_acceso_directo()
        st.session_state.animacion_entrada_pendiente = False
        return

    aplicar_estilos_app_activa(st.session_state.tema_app, st.session_state.fondo_clave)
    _vigilante_tiempo_real_alertas()
    render_aviso_flotante_lateral_derecho()
    render_topbar_usuario_y_fondos()
    render_aviso_invitacion_videollamada()
    render_guia_holograma_3d()

    centro_pct = max(45, min(85, int(st.session_state.get("ancho_centro_pct", 56))))
    restante_pct = max(15, 100 - centro_pct)
    lado_pct = max(7.5, restante_pct / 2.0)

    col_left, col_center, col_right = st.columns([lado_pct, float(centro_pct), lado_pct], gap="small")

    with col_left:
        render_panel_izquierdo_config_y_marcas()
    with col_center:
        render_centro_funciones()
    with col_right:
        render_micro_alertas_en_pantalla()

    st.session_state.animacion_entrada_pendiente = False


if __name__ == "__main__":
    main()