import base64
import json
import os
import urllib.parse
from datetime import datetime
import streamlit as st
import streamlit.components.v1 as components
from admin_cuentas import render_seccion_admin_cuentas
from equipo_permisos import render_seccion_equipo_permisos
from videollamada_equipo import render_sala_videollamada_equipo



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
    "Videollamada interna activa",
    "Exportación y reportes rápidos",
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
    }


def img_a_base64(ruta):
    if ruta and os.path.exists(ruta):
        with open(ruta, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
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
                for k in estructura_marca_vacia():
                    if k not in data_m or not isinstance(data_m[k], list):
                        data_m[k] = []

    marcas_lista = list(db["marcas"].keys())
    if "marca_activa" not in db or db["marca_activa"] not in db["marcas"]:
        db["marca_activa"] = marcas_lista[0]

    marca_sel = db["marca_activa"]
    st.session_state.marca_activa = marca_sel

    for k in estructura_marca_vacia():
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


def disparar_notificacion_pc(titulo, cuerpo, clave_unica):
    if "notificaciones_disparadas" not in st.session_state:
        st.session_state.notificaciones_disparadas = []
    if clave_unica in st.session_state.notificaciones_disparadas:
        return
    st.session_state.notificaciones_disparadas.append(clave_unica)

    safe_title = json.dumps(titulo)
    safe_body = json.dumps(cuerpo)
    components.html(
        f"""
        <script>
        (function() {{
            const t = {safe_title};
            const b = {safe_body};
            if (!("Notification" in window)) return;
            if (Notification.permission === "granted") {{
                new Notification(t, {{ body: b }});
            }} else if (Notification.permission !== "denied") {{
                Notification.requestPermission().then(function(perm) {{
                    if (perm === "granted") {{
                        new Notification(t, {{ body: b }});
                    }}
                }});
            }}
        }})();
        </script>
        """,
        height=0,
    )


def inicializar_estado_limpio_por_sesion():
    asegurar_db_en_session()

    if "usuario_activo" not in st.session_state:
        st.session_state.usuario_activo = None

    if "id_cuenta_activa" not in st.session_state:
        st.session_state.id_cuenta_activa = None

    if "es_super_admin_plataforma" not in st.session_state:
        st.session_state.es_super_admin_plataforma = False

    if "seccion_activa" not in st.session_state:
        st.session_state.seccion_activa = FUNCIONES_BASE[0]

    if "tema_app" not in st.session_state:
        st.session_state.tema_app = "oscuro"

    if "fondo_clave" not in st.session_state:
        st.session_state.fondo_clave = "Negro sólido"

    if "confirmar_borrado_id" not in st.session_state:
        st.session_state.confirmar_borrado_id = None

    if "confirmar_borrar_marca" not in st.session_state:
        st.session_state.confirmar_borrar_marca = False

    if "sala_equipo_abierta" not in st.session_state:
        st.session_state.sala_equipo_abierta = False

    if "codigo_sala_equipo" not in st.session_state:
        st.session_state.codigo_sala_equipo = "PP-EQUIPO-INTERNO"

    if "guia_holo_3d_abierta" not in st.session_state:
        st.session_state.guia_holo_3d_abierta = False

    if "panel_perfil_beneficios_abierto" not in st.session_state:
        st.session_state.panel_perfil_beneficios_abierto = False

    if "beneficios_activos" not in st.session_state:
        st.session_state.beneficios_activos = list(BENEFICIOS_DISPONIBLES)

    if "ocultar_info_sensible" not in st.session_state:
        st.session_state.ocultar_info_sensible = False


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
    cuenta_mod["usuarios_actuales"] = len(cuenta_mod.get("usuarios", []))
    cuenta_mod["actualizado"] = datetime.now().strftime("%Y-%m-%d %H:%M")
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
    padding-top: 4.2rem;
    padding-bottom: 3rem;
    max-width: 1140px;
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
    padding: 20px 24px;
    margin-bottom: 24px;
    box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55);
}
.pp-brand-heading {
    font-size: 2rem;
    font-weight: 900;
    letter-spacing: 1.5px;
    color: #ffffff;
    margin: 0;
    line-height: 1.15;
}
.pp-brand-sub {
    color: #10f5d2;
    font-size: 0.9rem;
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

    bg_card = "rgba(255, 255, 255, 0.94)" if es_claro else "rgba(11, 16, 16, 0.93)"
    texto_principal = "#090d0c" if es_claro else "#ffffff"
    texto_suave = "#334155" if es_claro else "#cbd5e1"
    borde_suave = "rgba(15, 23, 42, 0.18)" if es_claro else "rgba(16, 245, 210, 0.25)"
    acento = "#0f766e" if es_claro else "#10f5d2"
    btn_bg = "#0f766e" if es_claro else "#0b2d29"
    btn_bg_hover = "#0d9488" if es_claro else "#114740"

    css = f"""<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
<style>
[data-testid="stSidebar"] {{ display: none; }}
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
    padding-top: 4.2rem;
    padding-bottom: 3rem;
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
}}
.stButton > button *,
.stFormSubmitButton > button *,
.stLinkButton > a * {{
    color: #ffffff !important;
}}
.stButton > button:hover,
.stFormSubmitButton > button:hover,
.stLinkButton > a:hover {{
    background-color: {btn_bg_hover} !important;
    color: #ffffff !important;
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
.pp-netflix-card {{
    background: {bg_card};
    border: 1px solid {borde_suave};
    border-radius: 14px;
    padding: 14px 16px;
    margin-bottom: 12px;
}}
.pp-netflix-avatar {{
    width: 44px;
    height: 44px;
    border-radius: 12px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: rgba(16, 245, 210, 0.14);
    border: 1px solid {acento};
    color: {acento};
    font-size: 1.15rem;
    flex-shrink: 0;
}}
.pp-holo-stage {{
    position: relative;
    background:
        linear-gradient(rgba(16, 245, 210, 0.08) 1px, transparent 1px),
        linear-gradient(90deg, rgba(16, 245, 210, 0.08) 1px, transparent 1px),
        radial-gradient(circle at 50% 0%, rgba(16, 245, 210, 0.20), rgba(5, 14, 15, 0.96) 72%);
    background-size: 28px 28px, 28px 28px, 100% 100%;
    border: 1px solid rgba(16, 245, 210, 0.55);
    border-radius: 18px;
    padding: 20px 22px;
    margin-bottom: 16px;
    box-shadow: 0 0 28px rgba(16, 245, 210, 0.18), inset 0 0 24px rgba(16, 245, 210, 0.08);
    transform: perspective(900px) rotateX(2deg);
}}
.pp-holo-node {{
    background: rgba(8, 22, 23, 0.88);
    border: 1px solid rgba(16, 245, 210, 0.45);
    border-left: 4px solid #10f5d2;
    border-radius: 12px;
    padding: 12px 14px;
    margin-bottom: 10px;
    box-shadow: 0 8px 20px rgba(0, 0, 0, 0.45), 0 0 12px rgba(16, 245, 210, 0.14);
}}
.pp-holo-arrow {{
    display: inline-block;
    color: #10f5d2;
    font-weight: 900;
    font-size: 1.15rem;
    text-shadow: 0 0 10px rgba(16, 245, 210, 0.85);
    margin-right: 6px;
}}
.pp-alerta-card {{
    background: {bg_card};
    border: 1px solid {borde_suave};
    border-radius: 14px;
    padding: 13px 15px;
    margin-bottom: 10px;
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
</style>
<div id="pp-fondo-dinamico"></div>"""
    st.markdown(css, unsafe_allow_html=True)


def render_encabezado_grande():
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    logo_img = (
        f'<img src="data:image/png;base64,{logo_b64}" '
        f'style="width:120px; height:120px; object-fit:contain; mix-blend-mode:screen;" '
        f'alt="Logo PERFECT POINT">'
        if logo_b64
        else ""
    )
    html = f"""<div class="pp-hero-box" style="display:flex; align-items:center; gap:22px;">
<div>{logo_img}</div>
<div>
<p class="pp-brand-heading">PERFECT POINT</p>
<p class="pp-brand-sub">Point Grid Media Agency • Gestión de Marketing Multi-Marca</p>
</div>
</div>"""
    st.markdown(html, unsafe_allow_html=True)


def render_guia_holograma_3d():
    if not st.session_state.guia_holo_3d_abierta:
        return

    st.markdown(
        """<div class="pp-holo-stage">
<div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
<div>
<span style="font-size:0.74rem; font-weight:800; letter-spacing:1.6px; color:#10f5d2; text-transform:uppercase;">
HOLOGRAMA INTERACTIVO 3D • NAVEGACIÓN PERFECT POINT
</span>
<h3 style="margin:2px 0 0 0; color:#ffffff; font-weight:900;">Guía Visual de Funciones y Flujo</h3>
</div>
<span style="padding:4px 10px; border-radius:999px; border:1px solid rgba(16,245,210,0.5); color:#10f5d2; font-size:0.76rem; font-weight:700;">
MODO HOLOGRAMA ACTIVO
</span>
</div>""",
        unsafe_allow_html=True,
    )

    g1, g2, g3 = st.columns(3)
    with g1:
        st.markdown(
            """<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↙</span><b>API Key de IA para CRM</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Anexa tu API Key en <b>Configuración</b> para integrarla a tu CRM y apoyar funciones de creación y análisis con IA.
</div>
</div>
<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↙</span><b>Personaliza Fondos y Beneficios</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Cambia entre <b>Negro sólido</b> o fondos personalizados, ajusta tema y administra beneficios o privacidad desde tu perfil.
</div>
</div>""",
            unsafe_allow_html=True,
        )

    with g2:
        st.markdown(
            """<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↓</span><b>Navega entre Funciones</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Salta entre <b>presupuestos</b>, <b>creacion de contenido</b>, <b>creativos</b>, <b>eventos</b>, <b>dashboards</b> y <b>almacen creativo</b>.
</div>
</div>
<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↓</span><b>Presupuestos, Briefs y Resultados</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Arma presupuestos, prepara briefs de eventos y revisa resultados de tus campañas de forma centralizada por marca.
</div>
</div>""",
            unsafe_allow_html=True,
        )

    with g3:
        st.markdown(
            """<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↘</span><b>Recordatorios, Avisos o Urgencias</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Crea tantas alertas como necesites con foquito verde, amarillo o rojo y recibe notificación de recordatorio en tu PC.
</div>
</div>
<div class="pp-holo-node">
<div><span class="pp-holo-arrow">↑</span><b>Videollamada Interna de Equipo</b></div>
<div style="font-size:0.84rem; color:#cbd5e1; margin-top:4px;">
Abre <b>📹 Sala Equipo</b> arriba para lanzar videollamadas internas de tu equipo sin límite de demostración embebida.
</div>
</div>""",
            unsafe_allow_html=True,
        )

    if st.button("Cerrar Guía Holograma 3D", key="btn_cerrar_guia_holo"):
        st.session_state.guia_holo_3d_abierta = False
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

    st.markdown("</div>", unsafe_allow_html=True)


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
                            st.session_state.guia_holo_3d_abierta = not bool(usr_ok.get("guia_vista", True))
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
                                "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            }
                            cuentas_existentes.append(nueva_cuenta)
                            guardar_json(REGISTRO_COMPRADORES_FILE, cuentas_existentes)

                            st.session_state.usuario_activo = admin_perfil
                            st.session_state.id_cuenta_activa = id_nueva
                            st.session_state.es_super_admin_plataforma = False
                            st.session_state.beneficios_activos = list(BENEFICIOS_DISPONIBLES)
                            st.session_state.ocultar_info_sensible = False
                            st.session_state.guia_holo_3d_abierta = True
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
        f'style="width:46px; height:46px; object-fit:contain; mix-blend-mode:screen; vertical-align:middle;" '
        f'alt="Logo PERFECT POINT">'
        if logo_b64
        else ""
    )
    html = f"""<div style="display:flex; align-items:center; gap:12px; margin-bottom:4px;">
{logo_img}
<h2 style="margin:0; font-weight:900; letter-spacing:1px;">PERFECT POINT</h2>
</div>"""
    st.markdown(html, unsafe_allow_html=True)


def render_barra_funciones_horizontal(secciones_permitidas):
    cols = st.columns(len(secciones_permitidas))
    for idx, nombre_sec in enumerate(secciones_permitidas):
        color_hex = FUNCIONES_COLOR.get(nombre_sec, "#10f5d2")
        activa = st.session_state.seccion_activa == nombre_sec
        indicador = (
            f'<div style="height:3px; border-radius:999px; background:{color_hex}; '
            f'box-shadow:0 0 10px {color_hex}; margin-bottom:5px;"></div>'
            if activa
            else f'<div style="height:3px; border-radius:999px; background:{color_hex}44; margin-bottom:5px;"></div>'
        )
        with cols[idx]:
            st.markdown(indicador, unsafe_allow_html=True)
            if st.button(nombre_sec, key=f"func_h_{idx}_{nombre_sec}", use_container_width=True):
                st.session_state.seccion_activa = nombre_sec
                st.rerun()


def render_topbar_usuario_y_fondos():
    c_izq, c_der = st.columns([2.0, 4.1])

    with c_izq:
        u = st.session_state.usuario_activo
        fa_icon = ICONOS_MARKETING.get(u.get("icono", ""), "fa-user-check")
        p_col, b_col = st.columns([2.35, 1.45])
        with p_col:
            pill_html = f"""<div class="pp-user-pill">
<i class="fa-solid {fa_icon}"></i>
<span>{u["nombre"]}</span>
<span style="opacity:0.8; font-size:0.78rem;">• {u["rol"]}</span>
</div>"""
            st.markdown(pill_html, unsafe_allow_html=True)
        with b_col:
            if st.button("🎁 Beneficios", key="btn_toggle_perfil_priv", use_container_width=True):
                st.session_state.panel_perfil_beneficios_abierto = not st.session_state.panel_perfil_beneficios_abierto
                st.rerun()

    with c_der:
        s1, s2, s3, s4, s5, s6 = st.columns([0.9, 1.25, 1.0, 1.0, 1.0, 0.85])
        with s1:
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
        with s2:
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
        with s3:
            if st.button("✨ Guía 3D", key="btn_toggle_guia_3d", use_container_width=True):
                st.session_state.guia_holo_3d_abierta = not st.session_state.guia_holo_3d_abierta
                st.rerun()
        with s4:
            etiqueta_sala = "Cerrar Sala" if st.session_state.sala_equipo_abierta else "📹 Sala Equipo"
            if st.button(etiqueta_sala, key="btn_toggle_sala_equipo", use_container_width=True):
                st.session_state.sala_equipo_abierta = not st.session_state.sala_equipo_abierta
                st.rerun()
        with s5:
            st.link_button("💬 Soporte WA", url_soporte_whatsapp(), use_container_width=True)
        with s6:
            if st.button("Salir", use_container_width=True):
                st.session_state.usuario_activo = None
                st.session_state.id_cuenta_activa = None
                st.session_state.es_super_admin_plataforma = False
                st.session_state.confirmar_borrado_id = None
                st.session_state.confirmar_borrar_marca = False
                st.session_state.sala_equipo_abierta = False
                st.session_state.guia_holo_3d_abierta = False
                st.session_state.panel_perfil_beneficios_abierto = False
                st.rerun()

    if st.session_state.panel_perfil_beneficios_abierto:
        with st.expander("🎁 Beneficios del Perfil y Visibilidad de Información", expanded=True):
            u_act = st.session_state.usuario_activo
            puede_editar_beneficios = st.session_state.es_super_admin_plataforma or u_act.get("rol") == "Administrador"

            st.caption(
                f"Perfil: **{u_act.get('nombre')}** — Rol: **{u_act.get('rol')}**. "
                "Aquí defines qué beneficios tiene este perfil y si ocultas correos/datos sensibles en pantalla."
            )
            ocultar_chk = st.checkbox(
                "🙈 Ocultar correos y datos sensibles en las vistas de administración",
                value=st.session_state.ocultar_info_sensible,
                key="chk_ocultar_info_sensible",
            )
            st.session_state.ocultar_info_sensible = ocultar_chk

            st.markdown("**Beneficios activos para este perfil:**")
            b_cols = st.columns(2)
            beneficios_sel = []
            for idx_b, ben in enumerate(BENEFICIOS_DISPONIBLES):
                with b_cols[idx_b % 2]:
                    activo_b = ben in st.session_state.beneficios_activos
                    marcado = st.checkbox(
                        ben,
                        value=activo_b,
                        disabled=not puede_editar_beneficios,
                        key=f"ben_perfil_{idx_b}",
                    )
                    if marcado:
                        beneficios_sel.append(ben)

            if puede_editar_beneficios:
                st.session_state.beneficios_activos = beneficios_sel
                u_act["beneficios"] = beneficios_sel
                u_act["ocultar_sensible"] = ocultar_chk
                if not st.session_state.es_super_admin_plataforma and st.session_state.id_cuenta_activa:
                    cta = obtener_cuenta_por_id(st.session_state.id_cuenta_activa)
                    if cta:
                        for mu in cta.get("usuarios", []):
                            if mu.get("id") == u_act.get("id"):
                                mu["beneficios"] = beneficios_sel
                                mu["ocultar_sensible"] = ocultar_chk
                        guardar_cuenta_actualizada(cta)

    if st.session_state.sala_equipo_abierta:
        with st.expander("📹 Sala Interna de Videollamada de Equipo", expanded=True):
            st.caption(
                "Para evitar el aviso de demostración de 5 minutos al incrustar `meet.jit.si` en `iframe`, "
                "abre la sala en pestaña/ventana propia o conecta aquí tu propia app/servidor enlazado a tus repositorios."
            )
            col_cod, col_usr = st.columns([2.2, 1.8])
            with col_cod:
                nuevo_cod = st.text_input(
                    "Código de sala interna del equipo",
                    value=st.session_state.codigo_sala_equipo,
                    key="input_cod_sala_equipo",
                )
                st.session_state.codigo_sala_equipo = nuevo_cod.strip() or "PP-EQUIPO-INTERNO"
            with col_usr:
                nombre_sala = st.session_state.usuario_activo.get("nombre", "Integrante")
                st.text_input("Participante conectado", value=nombre_sala, disabled=True)

            sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in st.session_state.codigo_sala_equipo)
            room_url = f"https://meet.jit.si/PerfectPoint-{sala_slug}"
            st.link_button("🚀 Abrir Sala Completa en Nueva Pestaña (Sin límite de demo embebida)", room_url, use_container_width=True)


def render_panel_izquierdo_config_y_marcas():
    asegurar_db_en_session()
    db = st.session_state.db

    with st.expander("⚙️ Configuración y Marcas", expanded=True):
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
            db["marca_activa"] = marca_elegida
            st.session_state.marca_activa = marca_elegida
            st.session_state.confirmar_borrar_marca = False
            for k in estructura_marca_vacia():
                db[k] = db["marcas"][marca_elegida][k]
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
                        nueva_act = restantes[0]
                        db["marca_activa"] = nueva_act
                        st.session_state.marca_activa = nueva_act
                        st.session_state.confirmar_borrar_marca = False
                        for k in estructura_marca_vacia():
                            db[k] = db["marcas"][nueva_act][k]
                        guardar_json(DATOS_MARKETING_FILE, dict(db))
                        st.rerun()
                with bm2:
                    if st.button("❌ Cancelar", key="btn_cancelar_borrar_marca", use_container_width=True):
                        st.session_state.confirmar_borrar_marca = False
                        st.rerun()

        nueva_marca = st.text_input("Crear nueva marca:", key="input_nueva_marca")
        if st.button("➕ Crear / Enlazar Marca", key="btn_guardar_marca", use_container_width=True):
            limpia = nueva_marca.strip()
            if limpia and limpia not in db["marcas"]:
                db["marcas"][limpia] = estructura_marca_vacia()
                db["marca_activa"] = limpia
                st.session_state.marca_activa = limpia
                st.session_state.confirmar_borrar_marca = False
                for k in estructura_marca_vacia():
                    db[k] = db["marcas"][limpia][k]
                guardar_json(DATOS_MARKETING_FILE, dict(db))
                st.rerun()


def render_gestion_equipo_y_permisos():
    es_super = st.session_state.es_super_admin_plataforma
    ocultar_priv = st.session_state.ocultar_info_sensible
    st.markdown("### 👥 Equipo y Permisos de Acceso")
    if es_super:
        st.caption(
            "Como **Superadministrador**, puedes crear **todos los perfiles que quieras** para tu equipo o cuentas, "
            "asignar qué módulos ve cada uno y compartirles su correo y contraseña para entrar directo desde la portada."
        )
    else:
        st.caption(
            "Crea los usuarios de tu equipo y marca qué apartados puede ver cada uno. "
            "Una vez creados, entran directamente desde la portada inicial de **PERFECT POINT** con su correo y contraseña."
        )

    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    if es_super and not any(c.get("id_cuenta") == "cta-super-admin-equipo" for c in cuentas):
        cta_propia = {
            "id_cuenta": "cta-super-admin-equipo",
            "admin_nombre": SUPER_ADMIN_USUARIO,
            "admin_correo": SUPER_ADMIN_CORREO,
            "usuarios_actuales": 0,
            "limite_usuarios": None,
            "usuarios": [],
            "solicitudes_extra": [],
            "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        cuentas.insert(0, cta_propia)
        guardar_json(REGISTRO_COMPRADORES_FILE, cuentas)

    if not cuentas:
        st.info("No hay cuentas registradas aún.")
        return

    if es_super:
        opciones_cta = {f"{c.get('admin_nombre')} ({c.get('id_cuenta')})": c.get("id_cuenta") for c in cuentas}
        etiqueta_sel = st.selectbox("Selecciona cuenta / equipo a administrar:", list(opciones_cta.keys()))
        cuenta = obtener_cuenta_por_id(opciones_cta[etiqueta_sel])
    else:
        cuenta = obtener_cuenta_por_id(st.session_state.id_cuenta_activa)

    if not cuenta:
        st.warning("No se encontró la cuenta activa.")
        return

    usuarios = cuenta.get("usuarios", [])
    limite_raw = cuenta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)
    es_ilimitado = es_super or (limite_raw is None)
    if es_ilimitado:
        st.info(f"Perfiles creados en este equipo: **{len(usuarios)} (Ilimitados para Superadministrador)**")
    else:
        st.info(f"Cupo actual de la cuenta: **{len(usuarios)}/{int(limite_raw)} usuarios**")

    st.markdown("#### Perfiles del equipo (Estilo Netflix)")
    perfiles_cols = st.columns(3)
    for idx_n, usr_n in enumerate(usuarios):
        fa_i = ICONOS_MARKETING.get(usr_n.get("icono", ""), "fa-user-check")
        cor_vis = "••••••@••••••" if ocultar_priv else usr_n.get("correo", "")
        with perfiles_cols[idx_n % 3]:
            st.markdown(
                f"""<div class="pp-netflix-card">
<div style="display:flex; align-items:center; gap:12px;">
<div class="pp-netflix-avatar"><i class="fa-solid {fa_i}"></i></div>
<div>
<div style="font-weight:800; font-size:0.96rem;">{usr_n.get("nombre", "Usuario")}</div>
<div style="font-size:0.78rem; opacity:0.8;">{usr_n.get("rol", "Miembro de Equipo")}</div>
<div style="font-size:0.74rem; opacity:0.65;">{cor_vis}</div>
</div>
</div>
</div>""",
                unsafe_allow_html=True,
            )

    with st.expander("➕ Crear nuevo usuario y definir sus permisos", expanded=True):
        with st.form("form_crear_miembro_permisos", clear_on_submit=True):
            c1, c2 = st.columns(2)
            with c1:
                nom_u = st.text_input("Nombre del usuario")
                cor_u = st.text_input("Correo electrónico de acceso")
            with c2:
                pas_u = st.text_input("Contraseña de acceso", type="password")
                ico_u = st.selectbox("Ícono", list(ICONOS_MARKETING.keys()))

            st.markdown("**Selecciona qué pantallas puede ver este usuario:**")
            perm_cols = st.columns(3)
            permisos_elegidos = []
            for idx_p, mod_nombre in enumerate(FUNCIONES_BASE):
                with perm_cols[idx_p % 3]:
                    if st.checkbox(mod_nombre, value=True, key=f"new_perm_{idx_p}"):
                        permisos_elegidos.append(mod_nombre)

            guardar_u = st.form_submit_button("Crear Usuario con estos Permisos", use_container_width=True)

            if guardar_u:
                c_limpio = cor_u.strip().lower()
                if not nom_u.strip() or not c_limpio or not pas_u.strip():
                    st.warning("Completa nombre, correo y contraseña.")
                elif not permisos_elegidos:
                    st.warning("Selecciona al menos una pantalla para este usuario.")
                elif (not es_ilimitado) and len(usuarios) >= int(limite_raw):
                    cuenta.setdefault("solicitudes_extra", []).append(
                        {
                            "nombre": nom_u.strip(),
                            "correo": cor_u.strip(),
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        }
                    )
                    guardar_cuenta_actualizada(cuenta)
                    st.error(
                        f"Alcanzaste el límite de {int(limite_raw)} usuarios del plan. "
                        "Se notificó la solicitud de cupo adicional al Superadministrador."
                    )
                else:
                    nuevo_u = {
                        "id": f"usr-{len(usuarios) + 1}-{int(datetime.now().timestamp())}",
                        "nombre": nom_u.strip(),
                        "correo": cor_u.strip(),
                        "password": pas_u.strip(),
                        "rol": "Miembro de Equipo",
                        "icono": ico_u,
                        "permisos": permisos_elegidos,
                        "beneficios": list(BENEFICIOS_DISPONIBLES),
                        "ocultar_sensible": False,
                        "guia_vista": False,
                    }
                    cuenta["usuarios"].append(nuevo_u)
                    guardar_cuenta_actualizada(cuenta)
                    st.success(
                        f"Usuario **{nuevo_u['nombre']}** creado. Ya puedes compartirle su correo (`{nuevo_u['correo']}`) "
                        "y contraseña para que entre directamente desde la portada inicial."
                    )
                    st.rerun()

    st.divider()
    st.markdown("#### Usuarios activos y edición de permisos")
    for idx_u, usr in enumerate(usuarios):
        correo_mostrado = "••••••@••••••" if ocultar_priv else usr.get("correo", "")
        with st.container(border=True):
            st.markdown(f"**{usr.get('nombre')}** (`{correo_mostrado}`) — *{usr.get('rol')}*")
            if usr.get("rol") == "Administrador":
                st.caption("El Administrador tiene acceso completo a todos los módulos de la cuenta.")
            else:
                actuales = usr.get("permisos", list(FUNCIONES_BASE))
                nuevos_perm = []
                p_cols = st.columns(3)
                for idx_m, mod_n in enumerate(FUNCIONES_BASE):
                    with p_cols[idx_m % 3]:
                        checked = st.checkbox(
                            mod_n,
                            value=(mod_n in actuales),
                            key=f"edit_perm_{usr['id']}_{idx_m}",
                        )
                        if checked:
                            nuevos_perm.append(mod_n)

                if st.button("💾 Guardar cambios de permisos", key=f"save_perm_{usr['id']}_{idx_u}"):
                    if not nuevos_perm:
                        st.warning("Debe tener al menos un apartado activo.")
                    else:
                        usr["permisos"] = nuevos_perm
                        guardar_cuenta_actualizada(cuenta)
                        st.success(f"Permisos actualizados para {usr.get('nombre')}.")
                        st.rerun()


def render_admin_cuentas_super_admin():
    ocultar_priv = st.session_state.ocultar_info_sensible
    st.markdown("### 🔐 Admin de Cuentas, Usuarios y Pruebas")
    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])

    if not cuentas:
        st.info("Aún no hay cuentas de clientes registradas.")
        return

    for idx_c, cta in enumerate(list(cuentas)):
        id_cta = cta.get("id_cuenta")
        lim_actual = cta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)
        lim_texto = "Ilimitado" if lim_actual is None else str(lim_actual)
        correo_admin_txt = "••••••@••••••" if ocultar_priv else cta.get("admin_correo", "")

        with st.container(border=True):
            h1, h2 = st.columns([3.2, 1.2])
            with h1:
                st.markdown(
                    f"**Cuenta:** `{id_cta}` — **Admin:** {cta.get('admin_nombre')} ({correo_admin_txt})"
                )
                st.caption(
                    f"Usuarios: {len(cta.get('usuarios', []))}/{lim_texto} • "
                    f"Solicitudes extra: {len(cta.get('solicitudes_extra', []))} • "
                    f"Actualizado: {cta.get('actualizado')}"
                )
            with h2:
                if st.button("🗑️ Borrar cuenta", key=f"ask_del_cta_{id_cta}_{idx_c}", use_container_width=True):
                    st.session_state.confirmar_borrado_id = f"CTA::{id_cta}"
                    st.rerun()

            if st.session_state.confirmar_borrado_id == f"CTA::{id_cta}":
                st.warning(
                    f"⚠️ **¿Estás seguro que quieres borrarlo?** Se eliminará la cuenta **{cta.get('admin_nombre')}** "
                    "y todos sus usuarios asociados de forma permanente."
                )
                c_si, c_no = st.columns(2)
                with c_si:
                    if st.button("✅ Sí, borrar definitivamente", key=f"conf_del_cta_{id_cta}", use_container_width=True):
                        restantes = [c for c in cuentas if c.get("id_cuenta") != id_cta]
                        guardar_json(REGISTRO_COMPRADORES_FILE, restantes)
                        st.session_state.confirmar_borrado_id = None
                        st.success("Cuenta eliminada.")
                        st.rerun()
                with c_no:
                    if st.button("❌ Cancelar", key=f"canc_del_cta_{id_cta}", use_container_width=True):
                        st.session_state.confirmar_borrado_id = None
                        st.rerun()

            if lim_actual is not None:
                nuevo_lim = st.number_input(
                    "Ajustar límite de usuarios de esta cuenta",
                    min_value=1,
                    max_value=100,
                    value=int(lim_actual),
                    step=1,
                    key=f"super_lim_final_{id_cta}_{idx_c}",
                )
                if nuevo_lim != int(lim_actual):
                    cta["limite_usuarios"] = int(nuevo_lim)
                    guardar_cuenta_actualizada(cta)
                    st.success("Límite actualizado.")

            usuarios_cta = cta.get("usuarios", [])
            if usuarios_cta:
                st.markdown("**Usuarios dentro de esta cuenta:**")
                for idx_u, usr in enumerate(list(usuarios_cta)):
                    u_id = usr.get("id", f"u-{idx_u}")
                    correo_u_txt = "••••••@••••••" if ocultar_priv else usr.get("correo", "")
                    u_col1, u_col2 = st.columns([3.2, 1.2])
                    with u_col1:
                        st.write(f"• **{usr.get('nombre')}** (`{correo_u_txt}`) — *{usr.get('rol')}*")
                    with u_col2:
                        if st.button("🗑️ Borrar usuario", key=f"ask_del_usr_{id_cta}_{u_id}_{idx_u}", use_container_width=True):
                            st.session_state.confirmar_borrado_id = f"USR::{id_cta}::{u_id}"
                            st.rerun()

                    if st.session_state.confirmar_borrado_id == f"USR::{id_cta}::{u_id}":
                        st.warning(
                            f"⚠️ **¿Estás seguro que quieres borrarlo?** El usuario **{usr.get('nombre')}** "
                            f"(`{correo_u_txt}`) perderá el acceso."
                        )
                        u_si, u_no = st.columns(2)
                        with u_si:
                            if st.button("✅ Sí, borrar usuario", key=f"conf_del_usr_{id_cta}_{u_id}", use_container_width=True):
                                cta["usuarios"] = [u for u in usuarios_cta if u.get("id") != u_id]
                                guardar_cuenta_actualizada(cta)
                                st.session_state.confirmar_borrado_id = None
                                st.success("Usuario borrado.")
                                st.rerun()
                        with u_no:
                            if st.button("❌ Cancelar", key=f"canc_del_usr_{id_cta}_{u_id}", use_container_width=True):
                                st.session_state.confirmar_borrado_id = None
                                st.rerun()


def render_micro_alertas_en_pantalla():
    id_cuenta = st.session_state.id_cuenta_activa or "default"
    todas_alertas = obtener_alertas_cuenta(id_cuenta)
    datos_alerta = todas_alertas[id_cuenta]
    activas = datos_alerta["activas"]
    archivadas = datos_alerta["archivadas"]
    autor_actual = st.session_state.usuario_activo.get("nombre", "Usuario")

    with st.expander("🔔 Alertas y Recordatorios", expanded=True):
        if st.button("🔔 Activar / Probar notificación en PC", key="btn_test_notif_pc", use_container_width=True):
            disparar_notificacion_pc(
                "PERFECT POINT • Recordatorios PC",
                "Notificaciones activadas en este navegador para tu equipo.",
                f"test-notif-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            )
            st.toast("Solicitud de notificación enviada a tu PC.")

        with st.expander("➕ Programar / crear alerta", expanded=False):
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
                c_f, c_h = st.columns(2)
                with c_f:
                    fecha_prog = st.date_input("Fecha programada", value=datetime.now().date())
                with c_h:
                    hora_prog = st.time_input("Hora programada", value=datetime.now().time().replace(microsecond=0))

                if st.form_submit_button("Guardar alerta"):
                    if tit.strip() and msg.strip():
                        nv = sel_nivel[0]
                        cat = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nv]
                        prog_dt = datetime.combine(fecha_prog, hora_prog).strftime("%Y-%m-%d %H:%M")
                        nueva_alerta = {
                            "id": f"al-{int(datetime.now().timestamp() * 1000)}",
                            "nivel": nv,
                            "categoria": cat,
                            "titulo": tit.strip(),
                            "mensaje": msg.strip(),
                            "creado_por": autor_actual,
                            "fecha_creacion": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "programada_para": prog_dt,
                        }
                        activas.insert(0, nueva_alerta)
                        todas_alertas[id_cuenta]["activas"] = activas
                        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                        disparar_notificacion_pc(
                            f"PERFECT POINT • {cat}: {nueva_alerta['titulo']}",
                            f"{nueva_alerta['mensaje']} (Prog: {prog_dt})",
                            f"created-{nueva_alerta['id']}",
                        )
                        st.rerun()

        if st.button("🗑️ Borrar todo el historial", key="btn_borrar_todo_historial", use_container_width=True):
            todas_alertas[id_cuenta] = {"activas": [], "archivadas": []}
            guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
            st.rerun()

        if not activas:
            st.caption("Sin alertas activas en este equipo.")
        else:
            ahora_str = datetime.now().strftime("%Y-%m-%d %H:%M")
            for idx, a in enumerate(list(activas)):
                nv = a.get("nivel", "verde")
                prog_str = a.get("programada_para", a.get("fecha_creacion", ""))
                es_vencida_o_ahora = prog_str <= ahora_str
                estado_prog = "En hora / Vencida" if es_vencida_o_ahora else "Programada"

                if es_vencida_o_ahora:
                    disparar_notificacion_pc(
                        f"PERFECT POINT • {a.get('categoria', 'Aviso')}: {a.get('titulo', '')}",
                        f"{a.get('mensaje', '')} • Creada por {a.get('creado_por', 'Usuario')}",
                        f"due-{a.get('id', idx)}-{prog_str}",
                    )

                alerta_html = f"""<div class="pp-alerta-card">
<div class="pp-alerta-header">
<span class="pp-foco pp-foco-{nv}"></span>
<span>{a["categoria"]}: {a["titulo"]}</span>
</div>
<div class="pp-alerta-msg">{a["mensaje"]}</div>
<div class="pp-alerta-meta">Por: <b>{a.get("creado_por", "Usuario")}</b> • Creada: {a.get("fecha_creacion", "")} • Prog: {prog_str} ({estado_prog})</div>
</div>"""
                st.markdown(alerta_html, unsafe_allow_html=True)

                b_arch, b_bor = st.columns(2)
                with b_arch:
                    if st.button("Acuse / Archivar", key=f"arch_alerta_{a['id']}_{idx}", use_container_width=True):
                        item = activas.pop(idx)
                        item["acuse_por"] = autor_actual
                        item["acuse_fecha"] = datetime.now().strftime("%Y-%m-%d %H:%M")
                        archivadas.insert(0, item)
                        todas_alertas[id_cuenta]["activas"] = activas
                        todas_alertas[id_cuenta]["archivadas"] = archivadas
                        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                        st.rerun()
                with b_bor:
                    if st.button("Borrar", key=f"bor_alerta_{a['id']}_{idx}", use_container_width=True):
                        activas.pop(idx)
                        todas_alertas[id_cuenta]["activas"] = activas
                        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                        st.rerun()

        if archivadas:
            with st.expander(f"📥 Archivadas / Acuses ({len(archivadas)})", expanded=False):
                for idx_ar, ar in enumerate(list(archivadas)):
                    st.markdown(
                        f"**{ar.get('titulo', '')}** — Acuse por *{ar.get('acuse_por', '')}* ({ar.get('acuse_fecha', '')})"
                    )
                    if st.button("Eliminar del archivo", key=f"del_arch_{ar['id']}_{idx_ar}"):
                        archivadas.pop(idx_ar)
                        todas_alertas[id_cuenta]["archivadas"] = archivadas
                        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                        st.rerun()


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


def main():
    inicializar_estado_limpio_por_sesion()

    if not st.session_state.usuario_activo:
        aplicar_estilos_pre_app()
        render_portada_acceso_directo()
        return

    aplicar_estilos_app_activa(st.session_state.tema_app, st.session_state.fondo_clave)
    render_topbar_usuario_y_fondos()
    render_guia_holograma_3d()

    col_left, col_center, col_right = st.columns([1.15, 3.1, 1.25])

    with col_left:
        render_panel_izquierdo_config_y_marcas()

    with col_center:
        with st.expander("📂 Información Principal y Funciones", expanded=True):
            render_titulo_centro_con_logo()
            marca_actual = st.session_state.db.get("marca_activa", "")
            if marca_actual:
                st.caption(f"Trabajando actualmente en: **{marca_actual}**")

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
                render_gestion_equipo_y_permisos()
            elif seleccion == "🔐 admin de cuentas" and st.session_state.es_super_admin_plataforma:
                render_admin_cuentas_super_admin()
            else:
                ejecutar_modulo_existente(seleccion)

    with col_right:
        render_micro_alertas_en_pantalla()


if __name__ == "__main__":
    main()