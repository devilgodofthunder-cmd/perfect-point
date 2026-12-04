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

USUARIOS_FILE = "usuarios_perfect_point.json"
ALERTAS_FILE = "alertas_perfect_point.json"
MAX_USUARIOS_PLAN_BASICO = 3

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


def inicializar_estado():
    datos_u = cargar_json(
        USUARIOS_FILE,
        {
            "admin_creado": False,
            "admin_email": "",
            "limite_usuarios": MAX_USUARIOS_PLAN_BASICO,
            "usuarios": [],
            "solicitudes_extra": [],
        },
    )
    if "datos_usuarios" not in st.session_state:
        st.session_state.datos_usuarios = datos_u

    if "vista_previa" not in st.session_state:
        st.session_state.vista_previa = "perfiles" if datos_u.get("admin_creado") and datos_u.get("usuarios") else "inicio_admin"

    if "usuario_activo" not in st.session_state:
        st.session_state.usuario_activo = None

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
            "mensaje": "Verifica rendimiento de campañas y presupuesto diario antes del cierre.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
        {
            "id": "a-2",
            "nivel": "amarillo",
            "categoria": "Aviso",
            "titulo": "Aprobación de parrilla semanal",
            "mensaje": "Pendiente validar piezas creativas y copys programados.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
        {
            "id": "a-3",
            "nivel": "verde",
            "categoria": "Recordatorio",
            "titulo": "Respaldo de reportes y briefs",
            "mensaje": "Actualiza métricas y archivos en el almacén creativo.",
            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "activa": True,
        },
    ]
    if "alertas" not in st.session_state:
        st.session_state.alertas = cargar_json(ALERTAS_FILE, alertas_default)


def aplicar_estilos_pre_app():
    """Estilo limpio y difuminado para inicio y selección de perfiles (sin fondos de patrón al 25%)."""
    st.markdown(
        """
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.1/css/all.min.css">
        <style>
            [data-testid="stSidebar"] { display: none; }

            .stApp {
                background: radial-gradient(circle at 50% 15%, #132a25 0%, #090b0b 55%, #050606 100%);
                color: #f4f7f6;
            }

            .block-container {
                padding-top: 2rem;
                padding-bottom: 2.5rem;
            }

            .pp-banner-top {
                max-width: 680px;
                margin: 0 auto 22px auto;
                padding: 20px 26px;
                border-radius: 18px;
                background: linear-gradient(135deg, rgba(16, 26, 25, 0.9), rgba(14, 54, 48, 0.72));
                border: 1px solid rgba(0, 255, 204, 0.28);
                backdrop-filter: blur(12px);
                text-align: center;
                box-shadow: 0 14px 36px rgba(0, 0, 0, 0.55);
            }

            .pp-banner-top h1 {
                margin: 0;
                font-size: 1.65rem;
                font-weight: 800;
                color: #ffffff;
                letter-spacing: 0.6px;
            }

            .pp-banner-top p {
                margin: 6px 0 0 0;
                font-size: 0.9rem;
                color: #9fb8b2;
            }

            .pp-glass-card {
                background: rgba(16, 19, 19, 0.86);
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 16px;
                padding: 22px;
                backdrop-filter: blur(12px);
                margin-bottom: 14px;
            }

            .pp-netflix-tile {
                background: rgba(20, 24, 24, 0.92);
                border: 1px solid rgba(0, 255, 204, 0.25);
                border-radius: 14px;
                padding: 18px 14px;
                text-align: center;
                transition: transform 0.2s ease, border-color 0.2s ease;
                margin-bottom: 10px;
            }

            .pp-netflix-tile:hover {
                transform: translateY(-3px);
                border-color: #00ffcc;
            }

            .pp-netflix-avatar {
                width: 62px;
                height: 62px;
                border-radius: 14px;
                margin: 0 auto 10px auto;
                display: flex;
                align-items: center;
                justify-content: center;
                background: rgba(0, 255, 204, 0.12);
                border: 1px solid rgba(0, 255, 204, 0.45);
                color: #00ffcc;
                font-size: 1.5rem;
            }
        </style>
        """,
        unsafe_allow_html=True,
    )


def aplicar_estilos_app_activa(tema, fondo_archivo):
    """Estilo de la plataforma ya con usuario dentro: permite personalizar fondos al 25% de opacidad."""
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
                padding-top: 1.2rem;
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


def render_encabezado_marca():
    """Encabezado con logo sin recuadro blanco contrastante y título PERFECT POINT."""
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    logo_html = (
        f'<img src="data:image/png;base64,{logo_b64}" '
        f'style="height:44px; width:auto; object-fit:contain; mix-blend-mode:lighten; vertical-align:middle; margin-right:10px;" alt="PP">'
        if logo_b64
        else ""
    )
    st.markdown(
        f"""
        <div class="pp-banner-top">
            <h1>{logo_html}PERFECT POINT</h1>
            <p>Presupuestos • Generador IA • Parrillas • Eventos • Analítica • Almacén Creativo</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_inicio_creacion_admin():
    """Pantalla inicial limpia para guardar datos y crear el primer usuario Administrador."""
    render_encabezado_marca()
    datos = st.session_state.datos_usuarios

    if datos.get("admin_creado") and datos.get("usuarios"):
        st.session_state.vista_previa = "perfiles"
        st.rerun()

    col_sp1, col_form, col_sp2 = st.columns([1, 2, 1])
    with col_form:
        st.markdown('<div class="pp-glass-card">', unsafe_allow_html=True)
        st.markdown("### Crear Cuenta Administradora")
        st.caption(
            "Guarda tus datos de inicio para crear el usuario **Administrador** de esta cuenta. "
            "Después pasarás a la selección de perfiles y creación de usuarios."
        )

        with st.form("form_admin_inicial"):
            nombre_admin = st.text_input("Nombre de Usuario o Agencia", placeholder="Ej. Luis González / Point Grid")
            correo_admin = st.text_input("Correo Electrónico", placeholder="contacto@pointgridmx.com")
            pass_admin = st.text_input("Contraseña de acceso", type="password", placeholder="Crea tu contraseña")
            icono_admin = st.selectbox("Ícono de perfil (Marketing)", list(ICONOS_MARKETING.keys()))
            enviar = st.form_submit_button("Guardar y Crear Administrador", use_container_width=True)

            if enviar:
                if not nombre_admin.strip() or not correo_admin.strip() or not pass_admin.strip():
                    st.warning("Completa nombre, correo y contraseña para crear el administrador.")
                else:
                    admin_user = {
                        "id": "u-admin-1",
                        "nombre": nombre_admin.strip(),
                        "correo": correo_admin.strip(),
                        "contrasena": pass_admin.strip(),
                        "rol": "Administrador",
                        "icono": icono_admin,
                    }
                    datos["admin_creado"] = True
                    datos["admin_email"] = correo_admin.strip()
                    datos["usuarios"] = [admin_user]
                    guardar_json(USUARIOS_FILE, datos)
                    st.session_state.vista_previa = "perfiles"
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def render_pantalla_perfiles_y_usuarios():
    """Pantalla estilo Netflix con el usuario administrador creado a la izquierda y creación de usuarios a la derecha."""
    render_encabezado_marca()
    datos = st.session_state.datos_usuarios
    usuarios = datos.get("usuarios", [])
    limite = datos.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)

    admin_actual = next((u for u in usuarios if u.get("rol") == "Administrador"), usuarios[0] if usuarios else None)
    if admin_actual:
        st.success(f"Usuario Administrador creado y activo: **{admin_actual['nombre']}** ({admin_actual['correo']})")

    col_izq, col_der = st.columns([1.25, 1])

    with col_izq:
        st.markdown('<div class="pp-glass-card">', unsafe_allow_html=True)
        st.markdown("### ¿Quién eres? Elige tu perfil")
        st.caption(
            f"Plan base: **{limite} usuarios** ({len(usuarios)}/{limite} creados). "
            "Elige un perfil para entrar desde **PERFECT POINT**."
        )

        if usuarios:
            cols = st.columns(min(len(usuarios), 3))
            for idx, usr in enumerate(usuarios):
                with cols[idx % 3]:
                    fa_cls = ICONOS_MARKETING.get(usr.get("icono", ""), "fa-user")
                    st.markdown(
                        f"""
                        <div class="pp-netflix-tile">
                            <div class="pp-netflix-avatar">
                                <i class="fa-solid {fa_cls}"></i>
                            </div>
                            <div style="font-weight:800; font-size:0.98rem;">{usr["nombre"]}</div>
                            <div style="font-size:0.76rem; color:#9fb8b2; word-break:break-word;">{usr["correo"]}</div>
                            <div style="font-size:0.72rem; color:#00ffcc; margin-top:4px;">{usr["rol"]}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    if st.button(f"Entrar • {usr['nombre']}", key=f"perfil_entrar_{usr['id']}", use_container_width=True):
                        st.session_state.usuario_activo = usr
                        st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)

    with col_der:
        st.markdown('<div class="pp-glass-card">', unsafe_allow_html=True)
        st.markdown("### Crear tus usuarios")
        st.caption(
            "Agrega usuarios con su **nombre** y **correo** para entrar a **PERFECT POINT**. "
            "Si superas los 3 usuarios del plan básico, se notifica al administrador para agregarlo con costo extra tras confirmar el pago."
        )

        with st.form("form_crear_usuario_lado_derecho", clear_on_submit=True):
            nombre_u = st.text_input("Nombre del usuario")
            correo_u = st.text_input("Correo electrónico")
            pass_u = st.text_input("Contraseña", type="password")
            rol_u = st.selectbox("Rol", ["Editor / Operación", "Analista / Creativo", "Administrador"])
            icono_u = st.selectbox("Ícono de marketing", list(ICONOS_MARKETING.keys()))
            crear_btn = st.form_submit_button("Guardar usuario", use_container_width=True)

            if crear_btn:
                if not nombre_u.strip() or not correo_u.strip() or not pass_u.strip():
                    st.warning("Ingresa nombre, correo y contraseña.")
                elif len(usuarios) >= limite:
                    datos["solicitudes_extra"].append(
                        {
                            "nombre": nombre_u.strip(),
                            "correo": correo_u.strip(),
                            "contrasena": pass_u.strip(),
                            "rol": rol_u,
                            "icono": icono_u,
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "estado": "Pendiente de pago / aprobación admin",
                        }
                    )
                    guardar_json(USUARIOS_FILE, datos)
                    st.warning(
                        f"Límite de {limite} usuarios alcanzado. Se registró la solicitud de **{nombre_u.strip()}** "
                        "para que el administrador lo sume tras confirmar el pago del usuario adicional."
                    )
                else:
                    nuevo_u = {
                        "id": f"u-{len(usuarios) + 1}-{int(datetime.now().timestamp())}",
                        "nombre": nombre_u.strip(),
                        "correo": correo_u.strip(),
                        "contrasena": pass_u.strip(),
                        "rol": rol_u,
                        "icono": icono_u,
                    }
                    datos["usuarios"].append(nuevo_u)
                    guardar_json(USUARIOS_FILE, datos)
                    st.success(f"Usuario **{nuevo_u['nombre']}** creado. Ya puede entrar desde su perfil.")
                    st.rerun()

        st.markdown("</div>", unsafe_allow_html=True)


def render_barra_superior_y_fondos():
    """Arriba a la izquierda: usuario activo. Arriba a la derecha: personalización de fondos (solo dentro de la app)."""
    col_izq, col_der = st.columns([2.2, 2.8])

    with col_izq:
        u = st.session_state.usuario_activo
        fa_cls = ICONOS_MARKETING.get(u.get("icono", ""), "fa-user-check")
        st.markdown(
            f"""
            <div class="pp-user-pill">
                <i class="fa-solid {fa_cls}"></i>
                <span>{u["nombre"]}</span>
                <span style="opacity:0.72; font-size:0.78rem;">• {u["rol"]}</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_der:
        c1, c2, c3 = st.columns([1.1, 1.5, 1])
        with c1:
            st.session_state.tema_app = st.selectbox(
                "Modo",
                ["oscuro", "claro"],
                index=0 if st.session_state.tema_app == "oscuro" else 1,
                label_visibility="collapsed",
            )
        with c2:
            fondos = ["pp negro.jpg", "pp blanco.jpg", "pp verde.jpg"]
            idx_f = fondos.index(st.session_state.fondo_clave) if st.session_state.fondo_clave in fondos else 0
            st.session_state.fondo_clave = st.selectbox(
                "Fondo personalizado",
                fondos,
                index=idx_f,
                label_visibility="collapsed",
            )
        with c3:
            if st.button("Cambiar perfil", use_container_width=True):
                st.session_state.usuario_activo = None
                st.session_state.vista_previa = "perfiles"
                st.rerun()


def render_micro_alertas():
    """Micro-pantallas en la misma vista con foquito luminoso verde, amarillo o rojo."""
    st.markdown("### Alertas en Pantalla")
    alertas = st.session_state.alertas

    with st.expander("Crear alerta (Verde / Amarilla / Roja)", expanded=False):
        with st.form("form_alerta_local", clear_on_submit=True):
            nivel_sel = st.selectbox(
                "Foquito de alerta",
                [
                    ("verde", "Verde • Recordatorio"),
                    ("amarillo", "Amarillo • Aviso"),
                    ("rojo", "Rojo • Urgencia"),
                ],
                format_func=lambda x: x[1],
            )
            titulo = st.text_input("Título")
            detalle = st.text_area("Mensaje", height=70)
            if st.form_submit_button("Publicar alerta"):
                if titulo.strip() and detalle.strip():
                    nivel = nivel_sel[0]
                    etiqueta = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nivel]
                    alertas.insert(
                        0,
                        {
                            "id": f"a-{int(datetime.now().timestamp() * 1000)}",
                            "nivel": nivel,
                            "categoria": etiqueta,
                            "titulo": titulo.strip(),
                            "mensaje": detalle.strip(),
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "activa": True,
                        },
                    )
                    guardar_json(ALERTAS_FILE, alertas)
                    st.rerun()

    activas = [a for a in alertas if a.get("activa", True)]
    if not activas:
        st.caption("No hay alertas activas.")
        return

    for idx, alerta in enumerate(activas):
        nivel = alerta.get("nivel", "verde")
        st.markdown(
            f"""
            <div class="pp-alerta-card">
                <div class="pp-alerta-header">
                    <span class="pp-foco pp-foco-{nivel}"></span>
                    <span>{alerta["categoria"]}: {alerta["titulo"]}</span>
                </div>
                <div class="pp-alerta-msg">{alerta["mensaje"]}</div>
                <div class="pp-alerta-meta">{alerta["fecha"]}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Cerrar alerta", key=f"cerrar_alerta_{alerta['id']}_{idx}"):
            alerta["activa"] = False
            guardar_json(ALERTAS_FILE, alertas)
            st.rerun()


def render_admin_usuarios_app():
    st.markdown("### Control de Usuarios y Solicitudes Extra")
    datos = st.session_state.datos_usuarios

    c1, c2 = st.columns(2)
    with c1:
        st.metric("Usuarios activos", len(datos["usuarios"]))
    with c2:
        nuevo_cupo = st.number_input(
            "Cupo de usuarios (Plan base = 3)",
            min_value=1,
            max_value=50,
            value=int(datos.get("limite_usuarios", MAX_USUARIOS_PLAN_BASICO)),
            step=1,
        )
        if nuevo_cupo != datos.get("limite_usuarios"):
            datos["limite_usuarios"] = int(nuevo_cupo)
            guardar_json(USUARIOS_FILE, datos)
            st.success("Cupo actualizado.")

    st.markdown("#### Solicitudes de usuarios adicionales (por pago)")
    pendientes = datos.get("solicitudes_extra", [])
    if not pendientes:
        st.caption("Sin solicitudes pendientes de usuarios adicionales.")
    else:
        for i, sol in enumerate(list(pendientes)):
            st.markdown(f"**{sol['nombre']}** ({sol['correo']}) — Rol: *{sol['rol']}* — Ícono: *{sol['icono']}*")
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Confirmar pago y sumar usuario", key=f"sumar_extra_{i}"):
                    if len(datos["usuarios"]) >= datos["limite_usuarios"]:
                        datos["limite_usuarios"] += 1
                    datos["usuarios"].append(
                        {
                            "id": f"u-extra-{int(datetime.now().timestamp())}-{i}",
                            "nombre": sol["nombre"],
                            "correo": sol["correo"],
                            "contrasena": sol.get("contrasena", ""),
                            "rol": sol["rol"],
                            "icono": sol["icono"],
                        }
                    )
                    datos["solicitudes_extra"].pop(i)
                    guardar_json(USUARIOS_FILE, datos)
                    st.success("Usuario extra habilitado.")
                    st.rerun()
            with b2:
                if st.button("Rechazar", key=f"rechazar_extra_{i}"):
                    datos["solicitudes_extra"].pop(i)
                    guardar_json(USUARIOS_FILE, datos)
                    st.rerun()


def cargar_modulo_trabajo(nombre_seccion):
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
        st.warning(f"No se encontró `{ruta_mod}` en la carpeta `modulos/`.")
    except Exception as exc:
        st.error(f"Error al ejecutar `{ruta_mod}`: {exc}")


def main():
    inicializar_estado()

    # Antes de entrar a la app: estilo limpio difuminado (sin fondos al 25%)
    if not st.session_state.usuario_activo:
        aplicar_estilos_pre_app()
        datos = st.session_state.datos_usuarios
        if not datos.get("admin_creado") or not datos.get("usuarios"):
            render_inicio_creacion_admin()
        else:
            render_pantalla_perfiles_y_usuarios()
        return

    # Ya adentro en la app: fondos personalizados al 25% + 6 módulos + alertas en pantalla
    aplicar_estilos_app_activa(st.session_state.tema_app, st.session_state.fondo_clave)
    render_barra_superior_y_fondos()

    st.markdown("## PERFECT POINT")
    secciones = [
        "1. Presupuesto y Gastos",
        "2. Generador IA",
        "3. Parrilla y Publicación",
        "4. Eventos y Briefs",
        "5. Resultados y Analítica",
        "6. Almacén Creativo & PDF",
        "Admin Usuarios",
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

    col_trabajo, col_alertas = st.columns([3.2, 1.3])
    with col_trabajo:
        if seleccion == "Admin Usuarios":
            render_admin_usuarios_app()
        else:
            cargar_modulo_trabajo(seleccion)

    with col_alertas:
        render_micro_alertas()


if __name__ == "__main__":
    main()