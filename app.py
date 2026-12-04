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

ALERTAS_FILE = "alertas_perfect_point.json"
REGISTRO_COMPRADORES_FILE = "cuentas_clientes_pp.json"
MAX_USUARIOS_PLAN_BASICO = 3

# Credenciales de acceso exclusivo para TI (Super Administrador de toda la plataforma)
SUPER_ADMIN_CLAVE = os.environ.get("PP_SUPER_ADMIN_KEY", "POINTGRID-SUPER-2026")

ICONOS_MARKETING = {
    "Megáfono / Campañas": "fa-bullhorn",
    "Analítica / Métricas": "fa-chart-line",
    "Ads / Segmentación": "fa-crosshairs",
    "Creatividad / IA": "fa-wand-magic-sparkles",
    "Branding / Marca": "fa-gem",
    "Redes / Comunidad": "fa-hashtag",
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
    """Garantiza que st.session_state.db exista para evitar errores como 'has no attribute db'."""
    if "db" not in st.session_state or st.session_state.db is None:
        datos_guardados = cargar_json("datos_marketing.json", {})
        try:
            import storage  # noqa: F401
            for fn in ("cargar_db", "get_db", "init_db", "crear_db"):
                if hasattr(storage, fn) and callable(getattr(storage, fn)):
                    st.session_state.db = getattr(storage, fn)()
                    return
        except Exception:
            pass

        # Estructura fallback compatible con diccionarios o acceso por atributos
        class _DBFallback(dict):
            def __getattr__(self, name):
                return self.get(name)

            def __setattr__(self, name, value):
                self[name] = value

        st.session_state.db = _DBFallback(
            datos_guardados if isinstance(datos_guardados, dict) else {"datos": datos_guardados}
        )


def inicializar_estado_limpio_por_sesion():
    """Cada nueva sesión arranca limpia (sin datos personales precargados)."""
    asegurar_db_en_session()

    if "cuenta_cliente" not in st.session_state:
        # Cada visitante/comprador empieza con su propia cuenta vacía en sesión
        st.session_state.cuenta_cliente = {
            "id_cuenta": f"cta-{int(datetime.now().timestamp())}",
            "admin_creado": False,
            "admin_usuario": None,
            "limite_usuarios": MAX_USUARIOS_PLAN_BASICO,
            "usuarios": [],
            "solicitudes_extra": [],
            "es_demo": True,
        }

    if "usuario_activo" not in st.session_state:
        st.session_state.usuario_activo = None

    if "es_super_admin_plataforma" not in st.session_state:
        st.session_state.es_super_admin_plataforma = False

    if "seccion_activa" not in st.session_state:
        st.session_state.seccion_activa = "1. Presupuesto y Gastos"

    if "tema_app" not in st.session_state:
        st.session_state.tema_app = "oscuro"

    if "fondo_clave" not in st.session_state:
        st.session_state.fondo_clave = "pp negro.jpg"

    alertas_default = [
        {
            "id": "a-1",
            "nivel": "rojo",
            "categoria": "Urgencia",
            "titulo": "Revisión de pauta activa",
            "mensaje": "Verifica rendimiento de campañas y presupuesto diario.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
        {
            "id": "a-2",
            "nivel": "amarillo",
            "categoria": "Aviso",
            "titulo": "Aprobación de parrilla semanal",
            "mensaje": "Revisa piezas creativas y copys pendientes.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
        {
            "id": "a-3",
            "nivel": "verde",
            "categoria": "Recordatorio",
            "titulo": "Respaldo de reportes y briefs",
            "mensaje": "Mantén al día tus archivos en el almacén creativo.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
    ]
    if "alertas_sesion" not in st.session_state:
        st.session_state.alertas_sesion = alertas_default


def registrar_cuenta_en_super_admin(cuenta):
    """Guarda un resumen de la cuenta del comprador para que tú (Super Admin) la gestiones."""
    cuentas_globales = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    admin_u = cuenta.get("admin_usuario") or {}
    registro = {
        "id_cuenta": cuenta.get("id_cuenta"),
        "admin_nombre": admin_u.get("nombre", "Sin nombre"),
        "admin_correo": admin_u.get("correo", ""),
        "usuarios_actuales": len(cuenta.get("usuarios", [])),
        "limite_usuarios": cuenta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO),
        "solicitudes_extra": cuenta.get("solicitudes_extra", []),
        "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    cuentas_globales = [c for c in cuentas_globales if c.get("id_cuenta") != registro["id_cuenta"]]
    cuentas_globales.append(registro)
    guardar_json(REGISTRO_COMPRADORES_FILE, cuentas_globales)


def aplicar_estilos_pre_app():
    st.markdown(
        """
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
        <style>
            [data-testid="stSidebar"] { display: none; }

            .stApp {
                background: radial-gradient(circle at 50% 10%, #142f2a 0%, #090c0c 58%, #050606 100%);
                color: #f4f7f6;
            }

            .block-container {
                padding-top: 1.4rem;
                padding-bottom: 2.5rem;
                max-width: 1120px;
            }

            .pp-hero-box {
                background: linear-gradient(135deg, rgba(15, 24, 23, 0.92), rgba(12, 48, 42, 0.75));
                border: 1px solid rgba(0, 255, 204, 0.3);
                border-radius: 20px;
                padding: 22px 26px;
                backdrop-filter: blur(12px);
                margin-bottom: 20px;
                box-shadow: 0 16px 40px rgba(0, 0, 0, 0.55);
            }

            .pp-brand-heading {
                font-size: 2.1rem;
                font-weight: 900;
                letter-spacing: 1.5px;
                color: #ffffff;
                margin: 0;
                line-height: 1.1;
            }

            .pp-brand-sub {
                color: #00ffcc;
                font-size: 0.92rem;
                font-weight: 700;
                letter-spacing: 2px;
                text-transform: uppercase;
                margin-top: 6px;
            }

            .pp-card-panel {
                background: rgba(15, 18, 18, 0.88);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 16px;
                padding: 20px 22px;
                backdrop-filter: blur(12px);
                margin-bottom: 16px;
            }

            .pp-nf-card {
                background: rgba(20, 25, 25, 0.95);
                border: 1px solid rgba(0, 255, 204, 0.25);
                border-radius: 14px;
                padding: 16px 12px;
                text-align: center;
                transition: transform 0.2s ease, border-color 0.2s ease;
            }

            .pp-nf-card:hover {
                transform: translateY(-4px);
                border-color: #00ffcc;
            }

            .pp-nf-icon {
                width: 58px;
                height: 58px;
                border-radius: 14px;
                margin: 0 auto 10px auto;
                display: flex;
                align-items: center;
                justify-content: center;
                background: rgba(0, 255, 204, 0.14);
                border: 1px solid rgba(0, 255, 204, 0.45);
                color: #00ffcc;
                font-size: 1.45rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def aplicar_estilos_app_activa(tema, fondo_archivo):
    es_claro = tema == "claro"
    bg_base = "#f4f7f6" if es_claro else "#060808"
    bg_card = "rgba(255, 255, 255, 0.88)" if es_claro else "rgba(13, 18, 17, 0.88)"
    texto_principal = "#0b1110" if es_claro else "#f3f7f6"
    texto_suave = "#475569" if es_claro else "#9fb0ac"
    borde_suave = "rgba(15, 23, 42, 0.14)" if es_claro else "rgba(0, 255, 204, 0.22)"
    acento = "#00b894" if es_claro else "#00ffcc"

    b64_fondo = img_a_base64(fondo_archivo)
    fondo_css = (
        f"background-image: url('data:image/jpeg;base64,{b64_fondo}'); background-size: 320px; background-repeat: repeat;"
        if b64_fondo
        else "background: none;"
    )

    st.markdown(
        f"""
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
        <style>
            [data-testid="stSidebar"] {{ display: none; }}

            .stApp {{
                background-color: {bg_base};
                color: {texto_principal};
            }}

            .pp-bg-layer {{
                position: fixed;
                inset: 0;
                {fondo_css}
                opacity: 0.25;
                pointer-events: none;
                z-index: 0;
            }}

            .block-container {{
                position: relative;
                z-index: 1;
                padding-top: 1.1rem;
                padding-bottom: 2.5rem;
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
                font-size: 0.88rem;
            }}

            .pp-user-pill i {{
                color: {acento};
            }}

            .pp-alerta-card {{
                background: {bg_card};
                border: 1px solid {borde_suave};
                border-radius: 14px;
                padding: 12px 14px;
                margin-bottom: 10px;
                backdrop-filter: blur(8px);
            }}

            .pp-alerta-header {{
                display: flex;
                align-items: center;
                gap: 9px;
                font-weight: 800;
                font-size: 0.92rem;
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
                font-size: 0.84rem;
                color: {texto_suave};
                margin: 5px 0 4px 21px;
            }}

            .pp-alerta-meta {{
                font-size: 0.73rem;
                color: {texto_suave};
                margin-left: 21px;
            }}
        </style>
        <div class="pp-bg-layer"></div>
        """,
        unsafe_allow_html=True,
    )


def render_encabezado_grande():
    """Logo grande y destacado junto al título PERFECT POINT."""
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    st.markdown('<div class="pp-hero-box">', unsafe_allow_html=True)
    c_logo, c_txt = st.columns([1.2, 4.8])
    with c_logo:
        if logo_b64:
            st.markdown(
                f'<img src="data:image/png;base64,{logo_b64}" '
                f'style="width:128px; height:128px; object-fit:contain; border-radius:16px; background:#ffffff; padding:6px;" '
                f'alt="Logo PERFECT POINT">',
                unsafe_allow_html=True,
            )
    with c_txt:
        st.markdown(
            """
            <p class="pp-brand-heading">PERFECT POINT</p>
            <p class="pp-brand-sub">Point Grid Media Agency • Gestión de Marketing Multi-Marca</p>
            """,
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def render_acceso_super_admin_modal():
    """Acceso privado para el dueño de la plataforma (gestiona todas las cuentas vendidas y cupos)."""
    with st.expander("Acceso Super Administrador de la Plataforma (Dueño)", expanded=False):
        clave = st.text_input("Clave de Super Administrador", type="password", key="clave_super_admin")
        if st.button("Entrar como Super Administrador"):
            if clave == SUPER_ADMIN_CLAVE:
                st.session_state.es_super_admin_plataforma = True
                st.rerun()
            else:
                st.error("Clave de Super Administrador incorrecta.")


def render_panel_super_admin_plataforma():
    """Panel exclusivo del dueño de la app para administrar todas las cuentas y usuarios extra."""
    render_encabezado_grande()
    st.markdown("### Super Administrador — Gestión de Cuentas y Usuarios")
    col_top1, col_top2 = st.columns([3, 1])
    with col_top1:
        st.caption("Administra cuentas activas, confirma pagos y amplía el cupo de usuarios por cliente.")
    with col_top2:
        if st.button("Salir de Super Admin", use_container_width=True):
            st.session_state.es_super_admin_plataforma = False
            st.rerun()

    cuentas = cargar_json(REGISTRO_COMPRADORES_FILE, [])
    if not cuentas:
        st.info("Aún no hay cuentas de compradores registradas en este entorno.")
    else:
        for idx, cta in enumerate(cuentas):
            with st.container(border=True):
                st.markdown(
                    f"**Cuenta:** `{cta.get('id_cuenta')}` — **Admin:** {cta.get('admin_nombre')} ({cta.get('admin_correo')})"
                )
                st.caption(
                    f"Usuarios: {cta.get('usuarios_actuales', 0)}/{cta.get('limite_usuarios', 3)} • "
                    f"Solicitudes extra: {len(cta.get('solicitudes_extra', []))} • "
                    f"Actualizado: {cta.get('actualizado')}"
                )
                nuevo_lim = st.number_input(
                    "Ajustar límite de usuarios de esta cuenta",
                    min_value=1,
                    max_value=100,
                    value=int(cta.get("limite_usuarios", 3)),
                    step=1,
                    key=f"super_lim_{idx}",
                )
                if nuevo_lim != cta.get("limite_usuarios"):
                    cta["limite_usuarios"] = int(nuevo_lim)
                    guardar_json(REGISTRO_COMPRADORES_FILE, cuentas)
                    if st.session_state.cuenta_cliente.get("id_cuenta") == cta.get("id_cuenta"):
                        st.session_state.cuenta_cliente["limite_usuarios"] = int(nuevo_lim)
                    st.success("Límite actualizado.")


def render_paso1_crear_admin_comprador():
    """Pantalla limpia inicial para que cada comprador/prospecto cree su usuario administrador de cuenta."""
    render_encabezado_grande()
    render_acceso_super_admin_modal()

    col_l, col_c, col_r = st.columns([1, 2.2, 1])
    with col_c:
        st.markdown('<div class="pp-card-panel">', unsafe_allow_html=True)
        st.markdown("### Crea tu Usuario Administrador")
        st.caption(
            "Inicia tu espacio de **PERFECT POINT** como nuevo usuario/demo. "
            "Tu plan base incluye **3 usuarios** (tú como administrador de tu cuenta + 2 usuarios)."
        )

        with st.form("form_crear_admin_cliente"):
            nombre = st.text_input("Nombre o Marca / Agencia", placeholder="Ej. Mi Marca / Nombre del Administrador")
            correo = st.text_input("Correo electrónico", placeholder="admin@tumarca.com")
            password = st.text_input("Contraseña", type="password", placeholder="Crea una contraseña")
            icono = st.selectbox("Ícono de marketing", list(ICONOS_MARKETING.keys()))
            guardar = st.form_submit_button("Crear Administrador de Cuenta", use_container_width=True)

            if guardar:
                if not nombre.strip() or not correo.strip() or not password.strip():
                    st.warning("Completa nombre, correo y contraseña.")
                else:
                    admin_perfil = {
                        "id": "usr-admin-1",
                        "nombre": nombre.strip(),
                        "correo": correo.strip(),
                        "password": password.strip(),
                        "rol": "Administrador de Cuenta",
                        "icono": icono,
                    }
                    cuenta = st.session_state.cuenta_cliente
                    cuenta["admin_creado"] = True
                    cuenta["admin_usuario"] = admin_perfil
                    cuenta["usuarios"] = [admin_perfil]
                    registrar_cuenta_en_super_admin(cuenta)
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def render_paso2_perfiles_y_creacion_abajo():
    """Arriba: perfil administrador ya creado. Abajo: perfiles estilo Netflix + creación de usuarios."""
    render_encabezado_grande()
    render_acceso_super_admin_modal()

    cuenta = st.session_state.cuenta_cliente
    admin_u = cuenta.get("admin_usuario") or {}
    usuarios = cuenta.get("usuarios", [])
    limite = cuenta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)

    # 1. Bloque superior: confirmación del Administrador creado
    st.markdown('<div class="pp-card-panel">', unsafe_allow_html=True)
    c_info, c_reset = st.columns([3.5, 1.5])
    with c_info:
        st.success(
            f"Usuario Administrador creado: **{admin_u.get('nombre', '')}** "
            f"({admin_u.get('correo', '')}) • Cupo del plan base: **{len(usuarios)}/{limite} usuarios**"
        )
    with c_reset:
        if st.button("Reiniciar demo / nueva cuenta", use_container_width=True):
            for k in ("cuenta_cliente", "usuario_activo", "alertas_sesion"):
                if k in st.session_state:
                    del st.session_state[k]
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    # 2. Bloque inferior interactivo estilo Netflix: elegir perfil y crear usuarios ahí mismo
    st.markdown('<div class="pp-card-panel">', unsafe_allow_html=True)
    st.markdown("### ¿Quién va a entrar? Perfiles de tu cuenta")
    st.caption("Selecciona un perfil para ingresar a **PERFECT POINT** o crea tus usuarios (hasta 3 en el plan base).")

    if usuarios:
        cols = st.columns(min(len(usuarios), 3))
        for i, usr in enumerate(usuarios):
            with cols[i % 3]:
                fa_icon = ICONOS_MARKETING.get(usr.get("icono", ""), "fa-user")
                st.markdown(
                    f"""
                    <div class="pp-nf-card">
                        <div class="pp-nf-icon"><i class="fa-solid {fa_icon}"></i></div>
                        <div style="font-weight:800; font-size:1rem;">{usr["nombre"]}</div>
                        <div style="font-size:0.78rem; color:#9fb8b2; word-break:break-word;">{usr["correo"]}</div>
                        <div style="font-size:0.74rem; color:#00ffcc; margin-top:4px;">{usr["rol"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"Entrar • {usr['nombre']}", key=f"btn_entrar_{usr['id']}", use_container_width=True):
                    st.session_state.usuario_activo = usr
                    st.rerun()

    st.divider()
    st.markdown("#### + Crear nuevo usuario en esta cuenta")

    with st.form("form_crear_usuario_netflix", clear_on_submit=True):
        f1, f2 = st.columns(2)
        with f1:
            nom_u = st.text_input("Nombre del usuario")
            cor_u = st.text_input("Correo electrónico")
        with f2:
            pas_u = st.text_input("Contraseña", type="password")
            ico_u = st.selectbox("Ícono de marketing", list(ICONOS_MARKETING.keys()))

        rol_u = st.selectbox("Rol del usuario", ["Editor / Operación", "Analista / Creativo"])
        btn_crear_u = st.form_submit_button("Guardar usuario", use_container_width=True)

        if btn_crear_u:
            if not nom_u.strip() or not cor_u.strip() or not pas_u.strip():
                st.warning("Completa nombre, correo y contraseña.")
            elif len(usuarios) >= limite:
                cuenta["solicitudes_extra"].append(
                    {
                        "nombre": nom_u.strip(),
                        "correo": cor_u.strip(),
                        "password": pas_u.strip(),
                        "rol": rol_u,
                        "icono": ico_u,
                        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                    }
                )
                registrar_cuenta_en_super_admin(cuenta)
                st.error(
                    f"Alcanzaste el límite de {limite} usuarios del plan básico. "
                    "Se envió la solicitud de usuario adicional (con costo extra) al Super Administrador para aprobarla tras confirmar el pago."
                )
            else:
                nuevo_u = {
                    "id": f"usr-{len(usuarios) + 1}-{int(datetime.now().timestamp())}",
                    "nombre": nom_u.strip(),
                    "correo": cor_u.strip(),
                    "password": pas_u.strip(),
                    "rol": rol_u,
                    "icono": ico_u,
                }
                cuenta["usuarios"].append(nuevo_u)
                registrar_cuenta_en_super_admin(cuenta)
                st.success(f"Usuario **{nuevo_u['nombre']}** creado.")
                st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)


def render_topbar_usuario_y_fondos():
    """Arriba a la izquierda: usuario activo. Arriba a la derecha: personalización de fondos al 25%."""
    c_izq, c_der = st.columns([2.2, 2.8])

    with c_izq:
        u = st.session_state.usuario_activo
        fa_icon = ICONOS_MARKETING.get(u.get("icono", ""), "fa-user-check")
        st.markdown(
            f"""
            <div class="pp-user-pill">
                <i class="fa-solid {fa_icon}"></i>
                <span>{u["nombre"]}</span>
                <span style="opacity:0.75; font-size:0.78rem;">• {u["rol"]}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with c_der:
        s1, s2, s3 = st.columns([1.1, 1.5, 1])
        with s1:
            st.session_state.tema_app = st.selectbox(
                "Modo",
                ["oscuro", "claro"],
                index=0 if st.session_state.tema_app == "oscuro" else 1,
                label_visibility="collapsed",
            )
        with s2:
            fondos = ["pp negro.jpg", "pp blanco.jpg", "pp verde.jpg"]
            idx_f = fondos.index(st.session_state.fondo_clave) if st.session_state.fondo_clave in fondos else 0
            st.session_state.fondo_clave = st.selectbox(
                "Fondo personalizado",
                fondos,
                index=idx_f,
                label_visibility="collapsed",
            )
        with s3:
            if st.button("Perfiles", use_container_width=True):
                st.session_state.usuario_activo = None
                st.rerun()


def render_micro_alertas_en_pantalla():
    """Micro-pantallas en la misma vista con foquito luminoso verde, amarillo o rojo."""
    st.markdown("### Alertas en Pantalla")
    alertas = st.session_state.alertas_sesion

    with st.expander("Nueva alerta (Verde / Amarilla / Roja)", expanded=False):
        with st.form("form_alerta_pantalla", clear_on_submit=True):
            sel_nivel = st.selectbox(
                "Foquito",
                [
                    ("verde", "Verde • Recordatorio"),
                    ("amarillo", "Amarillo • Aviso"),
                    ("rojo", "Rojo • Urgencia"),
                ],
                format_func=lambda x: x[1],
            )
            tit = st.text_input("Título")
            msg = st.text_area("Mensaje", height=70)
            if st.form_submit_button("Lanzar alerta"):
                if tit.strip() and msg.strip():
                    nv = sel_nivel[0]
                    cat = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nv]
                    alertas.insert(
                        0,
                        {
                            "id": f"al-{int(datetime.now().timestamp() * 1000)}",
                            "nivel": nv,
                            "categoria": cat,
                            "titulo": tit.strip(),
                            "mensaje": msg.strip(),
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "activa": True,
                        },
                    )
                    st.rerun()

    activas = [a for a in alertas if a.get("activa", True)]
    if not activas:
        st.caption("Sin alertas activas.")
        return

    for idx, a in enumerate(activas):
        nv = a.get("nivel", "verde")
        st.markdown(
            f"""
            <div class="pp-alerta-card">
                <div class="pp-alerta-header">
                    <span class="pp-foco pp-foco-{nv}"></span>
                    <span>{a["categoria"]}: {a["titulo"]}</span>
                </div>
                <div class="pp-alerta-msg">{a["mensaje"]}</div>
                <div class="pp-alerta-meta">{a["fecha"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Atendida", key=f"btn_alerta_{a['id']}_{idx}"):
            a["activa"] = False
            st.rerun()


def render_admin_de_cuenta_comprador():
    """Gestión de usuarios de la cuenta del comprador (máx. 3 en plan base + solicitud de extra)."""
    cuenta = st.session_state.cuenta_cliente
    usuarios = cuenta.get("usuarios", [])
    limite = cuenta.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)

    st.markdown("### Usuarios de tu Cuenta")
    st.info(
        f"Plan base: **{len(usuarios)}/{limite} usuarios activos**. "
        "Si requieres más de 3 usuarios, se registra la solicitud con costo extra para aprobación del Super Administrador."
    )

    for u in usuarios:
        st.markdown(f"- **{u['nombre']}** ({u['correo']}) — *{u['rol']}* — Ícono: *{u['icono']}*")

    if cuenta.get("solicitudes_extra"):
        st.markdown("#### Solicitudes de usuarios extra enviadas")
        for s in cuenta["solicitudes_extra"]:
            st.markdown(f"- **{s['nombre']}** ({s['correo']}) — Pendiente de pago y aprobación")


def ejecutar_modulo_existente(nombre_seccion):
    asegurar_db_en_session()
    mapa = {
        "1. Presupuesto y Gastos": "modulos.modulo1",
        "2. Generador IA": "modulos.modulo2",
        "3. Parrilla y Publicación": "modulos.modulo3",
        "4. Eventos y Briefs": "modulos.modulo4",
        "5. Resultados y Analítica": "modulos.modulo5",
        "6. Almacén Creativo & PDF": "modulos.modulo6",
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

    if st.session_state.es_super_admin_plataforma:
        aplicar_estilos_pre_app()
        render_panel_super_admin_plataforma()
        return

    if not st.session_state.usuario_activo:
        aplicar_estilos_pre_app()
        cuenta = st.session_state.cuenta_cliente
        if not cuenta.get("admin_creado") or not cuenta.get("usuarios"):
            render_paso1_crear_admin_comprador()
        else:
            render_paso2_perfiles_y_creacion_abajo()
        return

    # Adentro de la app: fondos al 25%, navegación superior, 6 módulos y alertas en pantalla
    aplicar_estilos_app_activa(st.session_state.tema_app, st.session_state.fondo_clave)
    render_topbar_usuario_y_fondos()

    st.markdown("## PERFECT POINT")
    secciones = [
        "1. Presupuesto y Gastos",
        "2. Generador IA",
        "3. Parrilla y Publicación",
        "4. Eventos y Briefs",
        "5. Resultados y Analítica",
        "6. Almacén Creativo & PDF",
        "Usuarios de Cuenta",
    ]
    seleccion = st.radio(
        "Módulos",
        secciones,
        index=secciones.index(st.session_state.seccion_activa) if st.session_state.seccion_activa in secciones else 0,
        horizontal=True,
        label_visibility="collapsed",
    )
    st.session_state.seccion_activa = seleccion

    st.divider()

    c_mod, c_al = st.columns([3.2, 1.3])
    with c_mod:
        if seleccion == "Usuarios de Cuenta":
            render_admin_de_cuenta_comprador()
        else:
            ejecutar_modulo_existente(seleccion)
    with c_al:
        render_micro_alertas_en_pantalla()


if __name__ == "__main__":
    main()