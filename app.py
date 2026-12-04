import base64
import json
import os
from datetime import datetime
import streamlit as st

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
    "💰 Presupuesto",
    "🤖 Creación de Contenido",
    "📅 Programación de Publicaciones",
    "🎪 Eventos",
    "📊 Resultados",
    "📁 Almacén Creativo",
]

FUNCIONES_COLOR = {
    "💰 Presupuesto": "#10f5d2",
    "🤖 Creación de Contenido": "#38bdf8",
    "📅 Programación de Publicaciones": "#a855f7",
    "🎪 Eventos": "#f59e0b",
    "📊 Resultados": "#22c55e",
    "📁 Almacén Creativo": "#f472b6",
    "👥 Equipo y Permisos": "#eab308",
    "🔐 Administrar Cuentas": "#fb7185",
}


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


def inicializar_estado_limpio_por_sesion():
    asegurar_db_en_session()

    if "usuario_activo" not in st.session_state:
        st.session_state.usuario_activo = None

    if "id_cuenta_activa" not in st.session_state:
        st.session_state.id_cuenta_activa = None

    if "es_super_admin_plataforma" not in st.session_state:
        st.session_state.es_super_admin_plataforma = False

    if "seccion_activa" not in st.session_state:
        st.session_state.seccion_activa = "💰 Presupuesto"

    if "tema_app" not in st.session_state:
        st.session_state.tema_app = "oscuro"

    if "fondo_clave" not in st.session_state:
        st.session_state.fondo_clave = "Negro sólido"

    if "mostrar_panel_izq" not in st.session_state:
        st.session_state.mostrar_panel_izq = True
    if "mostrar_panel_centro" not in st.session_state:
        st.session_state.mostrar_panel_centro = True
    if "mostrar_panel_der" not in st.session_state:
        st.session_state.mostrar_panel_der = True
    if "modo_espacio" not in st.session_state:
        st.session_state.modo_espacio = "Equilibrado"

    if "confirmar_borrado_id" not in st.session_state:
        st.session_state.confirmar_borrado_id = None


def autenticar_usuario_directo(correo_in, pass_in):
    """Busca el correo y contraseña directamente en Superadmin o en cualquier cuenta creada."""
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
.stFormSubmitButton > button {
    background-color: #0b2d29 !important;
    color: #ffffff !important;
    border: 1px solid #10f5d2 !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}
.stButton > button *,
.stFormSubmitButton > button * {
    color: #ffffff !important;
}
.stButton > button:hover,
.stFormSubmitButton > button:hover {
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
.stFormSubmitButton > button {{
    background-color: {btn_bg} !important;
    color: #ffffff !important;
    border: 1px solid {acento} !important;
    border-radius: 10px !important;
    font-weight: 700 !important;
    opacity: 1 !important;
}}
.stButton > button *,
.stFormSubmitButton > button * {{
    color: #ffffff !important;
}}
.stButton > button:hover,
.stFormSubmitButton > button:hover {{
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


def render_portada_acceso_directo():
    """Portada inicial única: cualquier usuario (Admin o miembro creado) entra directo con su correo y contraseña."""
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
                            permitidos = obtener_secciones_usuario(usr_ok, es_sa)
                            st.session_state.seccion_activa = permitidos[0] if permitidos else "💰 Presupuesto"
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
                        # Verificar que el correo no exista ya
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
                            st.session_state.seccion_activa = FUNCIONES_BASE[0]
                            st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def obtener_secciones_usuario(usuario, es_super_admin):
    if es_super_admin:
        return list(FUNCIONES_BASE) + ["👥 Equipo y Permisos", "🔐 Administrar Cuentas"]

    rol = usuario.get("rol", "Usuario")
    if rol == "Administrador":
        return list(FUNCIONES_BASE) + ["👥 Equipo y Permisos"]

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


def render_controles_espacio_y_paneles():
    with st.expander("📐 Desplegar / Ajustar Espacio de Paneles", expanded=False):
        c1, c2, c3, c4 = st.columns([1.2, 1.2, 1.2, 1.6])
        with c1:
            st.session_state.mostrar_panel_izq = st.checkbox(
                "Marcas y Token",
                value=st.session_state.mostrar_panel_izq,
                key="chk_panel_izq",
            )
        with c2:
            st.session_state.mostrar_panel_centro = st.checkbox(
                "Centro y Funciones",
                value=st.session_state.mostrar_panel_centro,
                key="chk_panel_centro",
            )
        with c3:
            st.session_state.mostrar_panel_der = st.checkbox(
                "Alertas",
                value=st.session_state.mostrar_panel_der,
                key="chk_panel_der",
            )
        with c4:
            st.session_state.modo_espacio = st.selectbox(
                "Espacio central",
                ["Equilibrado", "Ampliar Centro", "Compacto"],
                index=["Equilibrado", "Ampliar Centro", "Compacto"].index(st.session_state.modo_espacio),
                key="sel_modo_espacio",
            )


def render_topbar_usuario_y_fondos():
    c_izq, c_der = st.columns([2.2, 3.0])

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
        s1, s2, s3 = st.columns([1.1, 1.6, 1])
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
            if st.button("Cerrar Sesión", use_container_width=True):
                st.session_state.usuario_activo = None
                st.session_state.id_cuenta_activa = None
                st.session_state.es_super_admin_plataforma = False
                st.session_state.confirmar_borrado_id = None
                st.rerun()


def render_panel_izquierdo_config_y_marcas():
    asegurar_db_en_session()
    db = st.session_state.db

    with st.expander("⚙️ Configuración y Creación de Marcas", expanded=True):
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
        st.markdown("**🏷️ Gestión y Creación de Marcas**")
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
            for k in estructura_marca_vacia():
                db[k] = db["marcas"][marca_elegida][k]
            guardar_json(DATOS_MARKETING_FILE, dict(db))
            st.rerun()

        nueva_marca = st.text_input("Crear nueva marca:", key="input_nueva_marca")
        if st.button("➕ Crear / Enlazar Marca", key="btn_guardar_marca", use_container_width=True):
            limpia = nueva_marca.strip()
            if limpia and limpia not in db["marcas"]:
                db["marcas"][limpia] = estructura_marca_vacia()
                db["marca_activa"] = limpia
                st.session_state.marca_activa = limpia
                for k in estructura_marca_vacia():
                    db[k] = db["marcas"][limpia][k]
                guardar_json(DATOS_MARKETING_FILE, dict(db))
                st.rerun()


def render_gestion_equipo_y_permisos():
    """Permite al Administrador crear usuarios con acceso directo y elegir exactamente qué módulos ve cada uno."""
    st.markdown("### 👥 Gestión de Equipo y Permisos de Acceso")
    st.caption(
        "Crea los usuarios de tu equipo y marca qué apartados puede ver cada uno. "
        "Una vez creados, entran directamente desde la portada inicial de **PERFECT POINT** con su correo y contraseña."
    )

    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    if not cuentas:
        st.info("No hay cuentas registradas aún.")
        return

    if st.session_state.es_super_admin_plataforma:
        opciones_cta = {f"{c.get('admin_nombre')} ({c.get('id_cuenta')})": c.get("id_cuenta") for c in cuentas}
        etiqueta_sel = st.selectbox("Selecciona cuenta a administrar:", list(opciones_cta.keys()))
        cuenta = obtener_cuenta_por_id(opciones_cta[etiqueta_sel])
    else:
        cuenta = obtener_cuenta_por_id(st.session_state.id_cuenta_activa)

    if not cuenta:
        st.warning("No se encontró la cuenta activa.")
        return

    usuarios = cuenta.get("usuarios", [])
    limite = int(cuenta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO))
    st.info(f"Cupo actual de la cuenta: **{len(usuarios)}/{limite} usuarios**")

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
                elif len(usuarios) >= limite:
                    cuenta.setdefault("solicitudes_extra", []).append(
                        {
                            "nombre": nom_u.strip(),
                            "correo": cor_u.strip(),
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        }
                    )
                    guardar_cuenta_actualizada(cuenta)
                    st.error(
                        f"Alcanzaste el límite de {limite} usuarios del plan. "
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
        with st.container(border=True):
            st.markdown(f"**{usr.get('nombre')}** (`{usr.get('correo')}`) — *{usr.get('rol')}*")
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
    """Panel exclusivo de Superadministrador con ajuste de cupos y borrado con alerta de confirmación."""
    st.markdown("### 🔐 Administración de Cuentas, Usuarios y Pruebas")
    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])

    if not cuentas:
        st.info("Aún no hay cuentas de clientes registradas.")
        return

    for idx_c, cta in enumerate(list(cuentas)):
        id_cta = cta.get("id_cuenta")
        with st.container(border=True):
            h1, h2 = st.columns([3.2, 1.2])
            with h1:
                st.markdown(
                    f"**Cuenta:** `{id_cta}` — **Admin:** {cta.get('admin_nombre')} ({cta.get('admin_correo')})"
                )
                st.caption(
                    f"Usuarios: {len(cta.get('usuarios', []))}/{cta.get('limite_usuarios', 3)} • "
                    f"Solicitudes extra: {len(cta.get('solicitudes_extra', []))} • "
                    f"Actualizado: {cta.get('actualizado')}"
                )
            with h2:
                if st.button("🗑️ Borrar cuenta", key=f"ask_del_cta_{id_cta}_{idx_c}", use_container_width=True):
                    st.session_state.confirmar_borrado_id = f"CTA::{id_cta}"
                    st.rerun()

            # Alerta de confirmación para borrar cuenta completa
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

            nuevo_lim = st.number_input(
                "Ajustar límite de usuarios de esta cuenta",
                min_value=1,
                max_value=100,
                value=int(cta.get("limite_usuarios", 3)),
                step=1,
                key=f"super_lim_final_{id_cta}_{idx_c}",
            )
            if nuevo_lim != cta.get("limite_usuarios"):
                cta["limite_usuarios"] = int(nuevo_lim)
                guardar_cuenta_actualizada(cta)
                st.success("Límite actualizado.")

            # Listado de usuarios individuales de la cuenta con borrado confirmado
            usuarios_cta = cta.get("usuarios", [])
            if usuarios_cta:
                st.markdown("**Usuarios dentro de esta cuenta:**")
                for idx_u, usr in enumerate(list(usuarios_cta)):
                    u_id = usr.get("id", f"u-{idx_u}")
                    u_col1, u_col2 = st.columns([3.2, 1.2])
                    with u_col1:
                        st.write(f"• **{usr.get('nombre')}** (`{usr.get('correo')}`) — *{usr.get('rol')}*")
                    with u_col2:
                        if st.button("🗑️ Borrar usuario", key=f"ask_del_usr_{id_cta}_{u_id}_{idx_u}", use_container_width=True):
                            st.session_state.confirmar_borrado_id = f"USR::{id_cta}::{u_id}"
                            st.rerun()

                    if st.session_state.confirmar_borrado_id == f"USR::{id_cta}::{u_id}":
                        st.warning(
                            f"⚠️ **¿Estás seguro que quieres borrarlo?** El usuario **{usr.get('nombre')}** "
                            f"(`{usr.get('correo')}`) perderá el acceso."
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
                        activas.insert(
                            0,
                            {
                                "id": f"al-{int(datetime.now().timestamp() * 1000)}",
                                "nivel": nv,
                                "categoria": cat,
                                "titulo": tit.strip(),
                                "mensaje": msg.strip(),
                                "creado_por": autor_actual,
                                "fecha_creacion": datetime.now().strftime("%Y-%m-%d %H:%M"),
                                "programada_para": prog_dt,
                            },
                        )
                        todas_alertas[id_cuenta]["activas"] = activas
                        guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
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
                estado_prog = "Programada" if prog_str > ahora_str else "Activa"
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
        "💰 Presupuesto": "modulos.modulo1",
        "🤖 Creación de Contenido": "modulos.modulo2",
        "📅 Programación de Publicaciones": "modulos.modulo3",
        "🎪 Eventos": "modulos.modulo4",
        "📊 Resultados": "modulos.modulo5",
        "📁 Almacén Creativo": "modulos.modulo6",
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
    render_controles_espacio_y_paneles()

    paneles_visibles = [
        ("izq", st.session_state.mostrar_panel_izq),
        ("centro", st.session_state.mostrar_panel_centro),
        ("der", st.session_state.mostrar_panel_der),
    ]
    activos = [p[0] for p in paneles_visibles if p[1]]

    if not activos:
        st.info("Todos los paneles están ocultos. Abre 'Desplegar / Ajustar Espacio de Paneles' arriba para mostrarlos.")
        return

    modo = st.session_state.modo_espacio
    if len(activos) == 3:
        pesos = [1.0, 3.4, 1.15] if modo == "Ampliar Centro" else ([1.3, 2.7, 1.35] if modo == "Compacto" else [1.15, 3.1, 1.25])
    elif len(activos) == 2:
        pesos = [1.2, 3.8] if "centro" in activos else [1.0, 1.0]
    else:
        pesos = [1.0]

    columnas = st.columns(pesos)
    idx_col = 0

    if st.session_state.mostrar_panel_izq:
        with columnas[idx_col]:
            render_panel_izquierdo_config_y_marcas()
        idx_col += 1

    if st.session_state.mostrar_panel_centro:
        with columnas[idx_col]:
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
            if seleccion == "👥 Equipo y Permisos":
                render_gestion_equipo_y_permisos()
            elif seleccion == "🔐 Administrar Cuentas" and st.session_state.es_super_admin_plataforma:
                render_admin_cuentas_super_admin()
            else:
                ejecutar_modulo_existente(seleccion)
        idx_col += 1

    if st.session_state.mostrar_panel_der:
        with columnas[idx_col]:
            render_micro_alertas_en_pantalla()


if __name__ == "__main__":
    main()