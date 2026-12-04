import streamlit as st


def render_seccion_admin_cuentas(
    cargar_json_fn,
    guardar_json_fn,
    guardar_cuenta_fn,
    archivo_cuentas,
    max_usuarios_basico,
    super_admin_correo="",
):
    ocultar_priv = st.session_state.ocultar_info_sensible
    st.markdown("### 🔐 Admin de Cuentas, Usuarios y Pruebas")
    cuentas = cargar_json_fn(archivo_cuentas, [])

    if not cuentas:
        st.info("Aún no hay cuentas de clientes registradas.")
        return

    for idx_c, cta in enumerate(list(cuentas)):
        id_cta = cta.get("id_cuenta")
        lim_actual = cta.get("limite_usuarios", max_usuarios_basico)
        lim_texto = "Ilimitado" if lim_actual is None else str(lim_actual)
        correo_admin_txt = "••••••@••••••" if ocultar_priv else cta.get("admin_correo", "")
        es_cta_super = id_cta == "cta-super-admin-equipo" or (
            super_admin_correo and cta.get("admin_correo", "").strip().lower() == super_admin_correo.lower()
        )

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
                if es_cta_super:
                    st.caption("🔒 Protegida")
                elif st.button("🗑️ Borrar cuenta", key=f"mod_ask_del_cta_{id_cta}_{idx_c}", use_container_width=True):
                    st.session_state.confirmar_borrado_id = f"CTA::{id_cta}"
                    st.rerun()

            if not es_cta_super and st.session_state.confirmar_borrado_id == f"CTA::{id_cta}":
                st.warning(
                    f"⚠️ **¿Estás seguro que quieres borrarlo?** Se eliminará la cuenta **{cta.get('admin_nombre')}** "
                    "y todos sus usuarios asociados de forma permanente."
                )
                c_si, c_no = st.columns(2)
                with c_si:
                    if st.button("✅ Sí, borrar definitivamente", key=f"mod_conf_del_cta_{id_cta}", use_container_width=True):
                        restantes = [c for c in cuentas if c.get("id_cuenta") != id_cta]
                        guardar_json_fn(archivo_cuentas, restantes)
                        st.session_state.confirmar_borrado_id = None
                        st.success("Cuenta eliminada.")
                        st.rerun()
                with c_no:
                    if st.button("❌ Cancelar", key=f"mod_canc_del_cta_{id_cta}", use_container_width=True):
                        st.session_state.confirmar_borrado_id = None
                        st.rerun()

            if lim_actual is not None:
                nuevo_lim = st.number_input(
                    "Ajustar límite de usuarios de esta cuenta",
                    min_value=1,
                    max_value=100,
                    value=int(lim_actual),
                    step=1,
                    key=f"mod_super_lim_final_{id_cta}_{idx_c}",
                )
                if nuevo_lim != int(lim_actual):
                    cta["limite_usuarios"] = int(nuevo_lim)
                    guardar_cuenta_fn(cta)
                    st.success("Límite actualizado.")

            usuarios_cta = cta.get("usuarios", [])
            if usuarios_cta:
                st.markdown("**Usuarios dentro de esta cuenta:**")
                for idx_u, usr in enumerate(list(usuarios_cta)):
                    u_id = usr.get("id", f"u-{idx_u}")
                    correo_u_txt = "••••••@••••••" if ocultar_priv else usr.get("correo", "")
                    es_usr_super = usr.get("rol") == "Superadministrador" or (
                        super_admin_correo and usr.get("correo", "").strip().lower() == super_admin_correo.lower()
                    )
                    u_col1, u_col2 = st.columns([3.2, 1.2])
                    with u_col1:
                        st.write(f"• **{usr.get('nombre')}** (`{correo_u_txt}`) — *{usr.get('rol')}*")
                    with u_col2:
                        if es_usr_super:
                            st.caption("🔒 Superadmin")
                        elif st.button("🗑️ Borrar usuario", key=f"mod_ask_del_usr_{id_cta}_{u_id}_{idx_u}", use_container_width=True):
                            st.session_state.confirmar_borrado_id = f"USR::{id_cta}::{u_id}"
                            st.rerun()

                    if not es_usr_super and st.session_state.confirmar_borrado_id == f"USR::{id_cta}::{u_id}":
                        st.warning(
                            f"⚠️ **¿Estás seguro que quieres borrarlo?** El usuario **{usr.get('nombre')}** "
                            f"(`{correo_u_txt}`) perderá el acceso."
                        )
                        u_si, u_no = st.columns(2)
                        with u_si:
                            if st.button("✅ Sí, borrar usuario", key=f"mod_conf_del_usr_{id_cta}_{u_id}", use_container_width=True):
                                cta["usuarios"] = [u for u in usuarios_cta if u.get("id") != u_id]
                                guardar_cuenta_fn(cta)
                                st.session_state.confirmar_borrado_id = None
                                st.success("Usuario borrado.")
                                st.rerun()
                        with u_no:
                            if st.button("❌ Cancelar", key=f"mod_canc_del_usr_{id_cta}_{u_id}", use_container_width=True):
                                st.session_state.confirmar_borrado_id = None
                                st.rerun()