from datetime import datetime
import streamlit as st


def render_seccion_equipo_permisos(
    cargar_json_fn,
    guardar_cuenta_fn,
    obtener_cuenta_fn,
    archivo_cuentas,
    max_usuarios_basico,
    super_admin_usuario,
    super_admin_correo,
    iconos_marketing,
    funciones_base,
    beneficios_disponibles,
):
    es_super = st.session_state.es_super_admin_plataforma
    ocultar_priv = st.session_state.ocultar_info_sensible

    if "mostrar_form_nuevo_perfil" not in st.session_state:
        st.session_state.mostrar_form_nuevo_perfil = False

    st.markdown("### 👥 Equipo y Permisos de Acceso")
    if es_super:
        st.caption(
            "Como **Superadministrador**, gestiona los perfiles de cada cuenta. "
            "En cuentas de usuarios/clientes solo se muestran su Administrador y los perfiles que ellos creen."
        )
    else:
        st.caption(
            "Haz clic en un espacio con **+** para agregar un usuario a tu equipo y definir qué apartados puede ver."
        )

    cuentas = cargar_json_fn(archivo_cuentas, [])
    if es_super and not any(c.get("id_cuenta") == "cta-super-admin-equipo" for c in cuentas):
        cta_propia = {
            "id_cuenta": "cta-super-admin-equipo",
            "admin_nombre": super_admin_usuario,
            "admin_correo": super_admin_correo,
            "usuarios_actuales": 0,
            "limite_usuarios": None,
            "usuarios": [],
            "solicitudes_extra": [],
            "actualizado": datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        cuentas.insert(0, cta_propia)
        guardar_cuenta_fn(cta_propia)

    if not cuentas:
        st.info("No hay cuentas registradas aún.")
        return

    if es_super:
        opciones_cta = {f"{c.get('admin_nombre')} ({c.get('id_cuenta')})": c.get("id_cuenta") for c in cuentas}
        etiqueta_sel = st.selectbox("Selecciona cuenta / equipo a administrar:", list(opciones_cta.keys()))
        cuenta_id_sel = opciones_cta[etiqueta_sel]
        st.session_state.id_cuenta_activa = cuenta_id_sel
        cuenta = obtener_cuenta_fn(cuenta_id_sel)
    else:
        cuenta = obtener_cuenta_fn(st.session_state.id_cuenta_activa)

    if not cuenta:
        st.warning("No se encontró la cuenta activa.")
        return

    es_cuenta_propia_super = cuenta.get("id_cuenta") == "cta-super-admin-equipo"
    usuarios = list(cuenta.get("usuarios", []))
    limite_raw = cuenta.get("limite_usuarios", max_usuarios_basico)
    es_ilimitado = es_super or (limite_raw is None)

    usuarios_limpios = [
        u for u in usuarios
        if u.get("rol") != "Superadministrador"
        and u.get("correo", "").strip().lower() != super_admin_correo.lower()
    ]

    if es_cuenta_propia_super:
        super_perfil = {
            "id": "usr-super-admin-anclado",
            "nombre": super_admin_usuario,
            "correo": super_admin_correo,
            "rol": "Superadministrador",
            "icono": "Analítica / Métricas",
            "permisos": list(funciones_base),
        }
        lista_ordenada = [super_perfil] + usuarios_limpios
        otros_usuarios = usuarios_limpios
    else:
        lista_ordenada = usuarios_limpios
        otros_usuarios = usuarios_limpios

    if es_ilimitado:
        st.info(f"Perfiles en este equipo: **{len(lista_ordenada)} (Ilimitados para Superadministrador)**")
    else:
        st.info(f"Cupo actual de la cuenta: **{len(lista_ordenada)}/{int(limite_raw)} usuarios**")

    with st.expander("🎁 Beneficios del Perfil y Visibilidad de Información (Admin)", expanded=False):
        ocultar_chk = st.checkbox(
            "🙈 Ocultar correos y datos sensibles en pantalla",
            value=st.session_state.ocultar_info_sensible,
            key="admin_chk_ocultar_info_sensible",
        )
        st.session_state.ocultar_info_sensible = ocultar_chk
        ocultar_priv = ocultar_chk

        st.markdown("**Beneficios activos para este perfil:**")
        b_cols = st.columns(3)
        beneficios_sel = []
        for idx_b, ben in enumerate(beneficios_disponibles):
            with b_cols[idx_b % 3]:
                activo_b = ben in st.session_state.beneficios_activos
                if st.checkbox(ben, value=activo_b, key=f"admin_ben_perfil_{idx_b}"):
                    beneficios_sel.append(ben)
        st.session_state.beneficios_activos = beneficios_sel

    st.markdown("#### Perfiles del equipo (Estilo Netflix)")
    perfiles_cols = st.columns(3)

    for idx_n, usr_n in enumerate(lista_ordenada):
        fa_i = iconos_marketing.get(usr_n.get("icono", ""), "fa-user-check")
        cor_vis = "••••••@••••••" if ocultar_priv else usr_n.get("correo", "")
        es_sa_item = usr_n.get("rol") == "Superadministrador"
        borde_extra = "border: 1.5px solid #10f5d2; box-shadow: 0 0 14px rgba(16,245,210,0.22);" if es_sa_item else ""

        with perfiles_cols[idx_n % 3]:
            st.markdown(
                f"""<div class="pp-netflix-card" style="{borde_extra}">
<div style="display:flex; align-items:center; gap:12px;">
<div class="pp-netflix-avatar"><i class="fa-solid {fa_i}"></i></div>
<div>
<div style="font-weight:800; font-size:0.96rem;">{usr_n.get("nombre", "Usuario")}</div>
<div style="font-size:0.78rem; color:#10f5d2; font-weight:700;">{usr_n.get("rol", "Miembro de Equipo")}</div>
<div style="font-size:0.74rem; opacity:0.7;">{cor_vis}</div>
</div>
</div>
</div>""",
                unsafe_allow_html=True,
            )

    huecos_vacios = max(1, (3 - (len(lista_ordenada) % 3)) % 3)
    for h_idx in range(huecos_vacios):
        col_pos = (len(lista_ordenada) + h_idx) % 3
        with perfiles_cols[col_pos]:
            st.markdown(
                """<div class="pp-netflix-card" style="border: 1px dashed rgba(16,245,210,0.55); text-align:center; padding:12px;">
<div style="font-size:1.35rem; font-weight:900; color:#10f5d2; line-height:1;">+</div>
<div style="font-size:0.78rem; opacity:0.85; margin-top:2px;">Espacio vacío disponible</div>
</div>""",
                unsafe_allow_html=True,
            )
            if st.button("➕ Agregar perfil", key=f"btn_plus_perfil_{h_idx}", use_container_width=True):
                st.session_state.mostrar_form_nuevo_perfil = True
                st.rerun()

    if st.session_state.mostrar_form_nuevo_perfil:
        with st.container(border=True):
            cab_f, cab_x = st.columns([4, 1])
            with cab_f:
                st.markdown("#### ➕ Nuevo Perfil de Usuario")
            with cab_x:
                if st.button("✖ Cerrar", key="btn_cerrar_form_perfil"):
                    st.session_state.mostrar_form_nuevo_perfil = False
                    st.rerun()

            with st.form("form_crear_miembro_permisos_mod", clear_on_submit=True):
                c1, c2 = st.columns(2)
                with c1:
                    nom_u = st.text_input("Nombre del usuario")
                    cor_u = st.text_input("Correo electrónico de acceso")
                with c2:
                    pas_u = st.text_input("Contraseña de acceso", type="password")
                    ico_u = st.selectbox("Ícono", list(iconos_marketing.keys()))

                st.markdown("**Selecciona qué pantallas puede ver este usuario:**")
                perm_cols = st.columns(3)
                permisos_elegidos = []
                for idx_p, mod_nombre in enumerate(funciones_base):
                    with perm_cols[idx_p % 3]:
                        if st.checkbox(mod_nombre, value=True, key=f"mod_new_perm_{idx_p}"):
                            permisos_elegidos.append(mod_nombre)

                guardar_u = st.form_submit_button("Crear Usuario con estos Permisos", use_container_width=True)

                if guardar_u:
                    c_limpio = cor_u.strip().lower()
                    if not nom_u.strip() or not c_limpio or not pas_u.strip():
                        st.warning("Completa nombre, correo y contraseña.")
                    elif not permisos_elegidos:
                        st.warning("Selecciona al menos una pantalla para este usuario.")
                    elif (not es_ilimitado) and len(otros_usuarios) >= int(limite_raw):
                        cuenta.setdefault("solicitudes_extra", []).append(
                            {
                                "nombre": nom_u.strip(),
                                "correo": cor_u.strip(),
                                "fecha": datetime.now().strftime("%Y-%m-%d %H:%M"),
                            }
                        )
                        guardar_cuenta_fn(cuenta)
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
                            "beneficios": list(beneficios_disponibles),
                            "ocultar_sensible": False,
                            "guia_vista": False,
                        }
                        cuenta["usuarios"].append(nuevo_u)
                        guardar_cuenta_fn(cuenta)
                        st.session_state.mostrar_form_nuevo_perfil = False
                        st.success(f"Usuario **{nuevo_u['nombre']}** creado.")
                        st.rerun()

    st.divider()
    st.markdown("#### Usuarios activos y edición de permisos")
    for idx_u, usr in enumerate(otros_usuarios):
        correo_mostrado = "••••••@••••••" if ocultar_priv else usr.get("correo", "")
        with st.container(border=True):
            st.markdown(f"**{usr.get('nombre')}** (`{correo_mostrado}`) — *{usr.get('rol')}*")
            if usr.get("rol") == "Administrador":
                st.caption("El Administrador tiene acceso completo a los módulos de su cuenta.")
            else:
                actuales = usr.get("permisos", list(funciones_base))
                nuevos_perm = []
                p_cols = st.columns(3)
                for idx_m, mod_n in enumerate(funciones_base):
                    with p_cols[idx_m % 3]:
                        checked = st.checkbox(
                            mod_n,
                            value=(mod_n in actuales),
                            key=f"mod_edit_perm_{usr['id']}_{idx_m}",
                        )
                        if checked:
                            nuevos_perm.append(mod_n)

                if st.button("💾 Guardar cambios de permisos", key=f"mod_save_perm_{usr['id']}_{idx_u}"):
                    if not nuevos_perm:
                        st.warning("Debe tener al menos un apartado activo.")
                    else:
                        usr["permisos"] = nuevos_perm
                        guardar_cuenta_fn(cuenta)
                        st.success(f"Permisos actualizados para {usr.get('nombre')}.")
                        st.rerun()