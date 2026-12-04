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
    if os.path.exists(ruta):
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
    if "tema_app" not in st.session_state:
        st.session_state.tema_app = "oscuro"  # "oscuro" | "claro"
    if "fondo_clave" not in st.session_state:
        st.session_state.fondo_clave = "pp negro.jpg"
    if "usuario_activo" not in st.session_state:
        st.session_state.usuario_activo = None
    if "seccion_activa" not in st.session_state:
        st.session_state.seccion_activa = "1. Presupuesto y Gastos"

    datos_u = cargar_json(
        USUARIOS_FILE,
        {
            "admin_email": "contacto@pointgridmx.com",
            "limite_usuarios": MAX_USUARIOS_PLAN_BASICO,
            "usuarios": [
                {
                    "id": "u-1",
                    "nombre": "Luis González",
                    "correo": "contacto@pointgridmx.com",
                    "rol": "Administrador",
                    "icono": "Analítica / Métricas",
                }
            ],
            "solicitudes_extra": [],
        },
    )
    st.session_state.datos_usuarios = datos_u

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
    st.session_state.alertas = cargar_json(ALERTAS_FILE, alertas_default)


def aplicar_estilos(tema, fondo_archivo):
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

            /* Capa de fondo personalizado al 25% de opacidad */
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

            .pp-hero-blur {{
                backdrop-filter: blur(10px);
                background: {bg_card};
                border: 1px solid {borde_suave};
                border-radius: 18px;
                padding: 18px 22px;
                margin-bottom: 14px;
            }}

            .pp-title-brand {{
                font-size: 1.65rem;
                font-weight: 900;
                letter-spacing: 1.5px;
                color: {texto_principal};
                margin: 0;
            }}

            .pp-title-brand span {{
                color: {acento};
            }}

            .pp-sub-brand {{
                font-size: 0.85rem;
                text-transform: uppercase;
                letter-spacing: 2px;
                color: {acento};
                font-weight: 700;
                margin-top: 2px;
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

            /* Micro-pantallas de alerta con foquito luminoso */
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


def render_cabecera_y_controles():
    col_izq, col_der = st.columns([3, 2])
    with col_izq:
        u = st.session_state.usuario_activo
        if u:
            icono_fa = ICONOS_MARKETING.get(u.get("icono", ""), "fa-user-check")
            st.markdown(
                f"""
                <div class="pp-user-pill">
                    <i class="fa-solid {icono_fa}"></i>
                    <span>{u["nombre"]}</span>
                    <span style="opacity:0.7; font-size:0.78rem;">({u["rol"]})</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="pp-user-pill">
                    <i class="fa-solid fa-users"></i>
                    <span>Selecciona o crea un perfil</span>
                </div>
                """,
                unsafe_allow_html=True,
            )

    with col_der:
        c1, c2, c3 = st.columns([1.2, 1.4, 1])
        with c1:
            modo = st.selectbox(
                "Tema",
                ["oscuro", "claro"],
                index=0 if st.session_state.tema_app == "oscuro" else 1,
                label_visibility="collapsed",
            )
            st.session_state.tema_app = modo
        with c2:
            fondos_disp = ["pp negro.jpg", "pp blanco.jpg", "pp verde.jpg"]
            idx_f = fondos_disp.index(st.session_state.fondo_clave) if st.session_state.fondo_clave in fondos_disp else 0
            st.session_state.fondo_clave = st.selectbox(
                "Fondo",
                fondos_disp,
                index=idx_f,
                label_visibility="collapsed",
            )
        with c3:
            if st.session_state.usuario_activo:
                if st.button("Perfiles", use_container_width=True):
                    st.session_state.usuario_activo = None
                    st.rerun()


def render_logo_principal():
    logo_b64 = img_a_base64("LOGO Y TARJETAS POINT GRID (1).png")
    col_l, col_t = st.columns([1, 4])
    with col_l:
        if logo_b64:
            # Si el PNG aún tiene fondo blanco sólido, blend screen/multiply ayuda según el tema
            blend = "mix-blend-mode: multiply;" if st.session_state.tema_app == "claro" else "border-radius: 12px;"
            st.markdown(
                f'<img src="data:image/png;base64,{logo_b64}" style="width:76px; height:76px; object-fit:contain; {blend}" alt="Perfect Point Logo">',
                unsafe_allow_html=True,
            )
    with col_t:
        st.markdown(
            """
            <div class="pp-hero-blur">
                <p class="pp-title-brand">POINT GRID <span>MEDIA AGENCY</span></p>
                <p class="pp-sub-brand">PERFECT POINT</p>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_pantalla_usuarios_netflix():
    render_logo_principal()
    datos = st.session_state.datos_usuarios
    usuarios = datos["usuarios"]
    limite = datos["limite_usuarios"]

    st.markdown("### ¿Quién está trabajando hoy?")
    st.caption(
        f"Plan base: hasta **{limite} usuarios** ({len(usuarios)}/{limite} ocupados). "
        "Para sumar más usuarios, se registra la solicitud y el administrador lo habilita tras confirmar el pago."
    )

    # Tarjetas de perfiles estilo Netflix
    if usuarios:
        cols = st.columns(min(len(usuarios), 3))
        for i, usr in enumerate(usuarios):
            with cols[i % 3]:
                icono_fa = ICONOS_MARKETING.get(usr.get("icono", ""), "fa-user")
                st.markdown(
                    f"""
                    <div class="pp-hero-blur" style="text-align:center;">
                        <div style="font-size:2rem; color:#00ffcc; margin-bottom:6px;">
                            <i class="fa-solid {icono_fa}"></i>
                        </div>
                        <div style="font-weight:800; font-size:1.05rem;">{usr["nombre"]}</div>
                        <div style="font-size:0.8rem; opacity:0.75;">{usr["correo"]}</div>
                        <div style="font-size:0.75rem; color:#00ffcc; margin-top:4px;">{usr["rol"]}</div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if st.button(f"Entrar como {usr['nombre']}", key=f"entrar_{usr['id']}", use_container_width=True):
                    st.session_state.usuario_activo = usr
                    st.rerun()

    st.divider()
    st.markdown("#### Crear nuevo perfil de usuario")

    with st.form("form_nuevo_perfil", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            nombre = st.text_input("Nombre del usuario")
            correo = st.text_input("Correo electrónico")
        with c2:
            contrasena = st.text_input("Contraseña", type="password")
            icono_sel = st.selectbox("Ícono de marketing", list(ICONOS_MARKETING.keys()))

        rol_sel = st.selectbox("Rol", ["Editor / Operación", "Analista / Creativo", "Administrador"])
        submitted = st.form_submit_button("Guardar perfil")

        if submitted:
            if not nombre.strip() or not correo.strip() or not contrasena.strip():
                st.warning("Completa nombre, correo y contraseña.")
            elif len(usuarios) >= limite:
                datos["solicitudes_extra"].append(
                    {
                        "nombre": nombre.strip(),
                        "correo": correo.strip(),
                        "rol": rol_sel,
                        "icono": icono_sel,
                        "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                        "estado": "Pendiente de pago / aprobación admin",
                    }
                )
                guardar_json(USUARIOS_FILE, datos)
                st.error(
                    f"Ya alcanzaste el límite de {limite} usuarios del plan básico. "
                    "Se envió la notificación al administrador para agregar este usuario con costo extra una vez confirmado el pago."
                )
            else:
                nuevo_usr = {
                    "id": f"u-{len(usuarios) + 1}-{int(datetime.now().timestamp())}",
                    "nombre": nombre.strip(),
                    "correo": correo.strip(),
                    "rol": rol_sel,
                    "icono": icono_sel,
                }
                datos["usuarios"].append(nuevo_usr)
                guardar_json(USUARIOS_FILE, datos)
                st.session_state.usuario_activo = nuevo_usr
                st.success(f"Perfil '{nuevo_usr['nombre']}' creado.")
                st.rerun()


def render_micro_alertas():
    st.markdown("### Centro de Alertas")
    alertas = st.session_state.alertas

    with st.expander("Nueva micro-alerta en pantalla", expanded=False):
        with st.form("form_nueva_alerta", clear_on_submit=True):
            tipo_alerta = st.selectbox(
                "Tipo y foquito",
                [
                    ("verde", "Recordatorio (Foco Verde)"),
                    ("amarillo", "Aviso (Foco Amarillo)"),
                    ("rojo", "Urgencia (Foco Rojo)"),
                ],
                format_func=lambda x: x[1],
            )
            titulo_a = st.text_input("Título corto")
            msg_a = st.text_area("Detalle de la alerta", height=70)
            if st.form_submit_button("Mostrar alerta"):
                if titulo_a.strip() and msg_a.strip():
                    nivel = tipo_alerta[0]
                    etiqueta = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nivel]
                    alertas.insert(
                        0,
                        {
                            "id": f"a-{int(datetime.now().timestamp() * 1000)}",
                            "nivel": nivel,
                            "categoria": etiqueta,
                            "titulo": titulo_a.strip(),
                            "mensaje": msg_a.strip(),
                            "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            "activa": True,
                        },
                    )
                    guardar_json(ALERTAS_FILE, alertas)
                    st.rerun()

    activas = [a for a in alertas if a.get("activa", True)]
    if not activas:
        st.info("Sin alertas activas en este momento.")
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
        if st.button("Marcar atendida", key=f"atender_{alerta['id']}_{idx}"):
            alerta["activa"] = False
            guardar_json(ALERTAS_FILE, alertas)
            st.rerun()


def render_panel_admin_usuarios():
    st.markdown("### Administración de Usuarios y Cupos")
    datos = st.session_state.datos_usuarios

    c1, c2 = st.columns(2)
    with c1:
        st.metric("Usuarios activos", len(datos["usuarios"]))
    with c2:
        nuevo_limite = st.number_input(
            "Cupo máximo de usuarios (Plan base = 3)",
            min_value=1,
            max_value=50,
            value=int(datos["limite_usuarios"]),
            step=1,
        )
        if nuevo_limite != datos["limite_usuarios"]:
            datos["limite_usuarios"] = int(nuevo_limite)
            guardar_json(USUARIOS_FILE, datos)
            st.success("Cupo actualizado.")

    st.markdown("#### Solicitudes de usuarios extra pendientes")
    pendientes = datos.get("solicitudes_extra", [])
    if not pendientes:
        st.caption("No hay solicitudes pendientes de usuarios adicionales.")
    else:
        for i, sol in enumerate(list(pendientes)):
            st.markdown(
                f"**{sol['nombre']}** ({sol['correo']}) — Rol: *{sol['rol']}* — Ícono: *{sol['icono']}*"
            )
            col_a, col_b = st.columns(2)
            with col_a:
                if st.button("Confirmar pago y sumar usuario", key=f"aprobar_sol_{i}"):
                    if len(datos["usuarios"]) >= datos["limite_usuarios"]:
                        datos["limite_usuarios"] += 1
                    datos["usuarios"].append(
                        {
                            "id": f"u-extra-{int(datetime.now().timestamp())}-{i}",
                            "nombre": sol["nombre"],
                            "correo": sol["correo"],
                            "rol": sol["rol"],
                            "icono": sol["icono"],
                        }
                    )
                    datos["solicitudes_extra"].pop(i)
                    guardar_json(USUARIOS_FILE, datos)
                    st.success("Usuario agregado al equipo.")
                    st.rerun()
            with col_b:
                if st.button("Descartar solicitud", key=f"rechazar_sol_{i}"):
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
        st.info(f"Módulo `{ruta_mod}` cargado. Si usa una función de entrada distinta a `run()`, avísame su nombre para conectarlo directo.")
    except ModuleNotFoundError:
        st.warning(f"No se encontró `{ruta_mod}` en la carpeta `modulos/`.")
    except Exception as exc:
        st.error(f"Error al ejecutar `{ruta_mod}`: {exc}")


def main():
    inicializar_estado()
    aplicar_estilos(st.session_state.tema_app, st.session_state.fondo_clave)
    render_cabecera_y_controles()

    if not st.session_state.usuario_activo:
        render_pantalla_usuarios_netflix()
        return

    render_logo_principal()

    # Navegación horizontal superior (sin barra lateral izquierda)
    secciones = [
        "1. Presupuesto y Gastos",
        "2. Generador IA",
        "3. Parrilla y Publicación",
        "4. Eventos y Briefs",
        "5. Resultados y Analítica",
        "6. Almacén Creativo & PDF",
        "Usuarios / Admin",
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

    col_main, col_alertas = st.columns([3.2, 1.3])
    with col_main:
        if seleccion == "Usuarios / Admin":
            render_panel_admin_usuarios()
        else:
            cargar_modulo_trabajo(seleccion)

    with col_alertas:
        render_micro_alertas()


if __name__ == "__main__":
    main()