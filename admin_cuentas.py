# admin_cuentas.py
from datetime import datetime, timedelta
import streamlit as st
from planes_pagos import (
    CONFIG_PAGOS_DEFAULT,
    DIAS_PRUEBA_GRATIS,
    PLANES_PERFECT_POINT,
    calcular_cotizacion_plan,
)


def _calcular_dias_prueba_restantes(cta: dict) -> tuple[int, str]:
    """Devuelve (dias_restantes, fecha_vence_str) para cuentas en prueba gratis."""
    ahora = datetime.now()
    vence_str = cta.get("fecha_fin_prueba", "")
    vence_dt = None

    if vence_str:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
            try:
                vence_dt = datetime.strptime(vence_str[:19], fmt)
                break
            except Exception:
                continue

    if vence_dt is None:
        # Inferir desde fecha_creacion o id_cuenta (cta-<timestamp>)
        creado_str = cta.get("fecha_creacion", "")
        base_dt = None
        if creado_str:
            for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
                try:
                    base_dt = datetime.strptime(creado_str[:19], fmt)
                    break
                except Exception:
                    continue
        if base_dt is None:
            id_cta = str(cta.get("id_cuenta", ""))
            partes = id_cta.split("-")
            if len(partes) >= 2 and partes[-1].isdigit():
                try:
                    base_dt = datetime.fromtimestamp(int(partes[-1]))
                except Exception:
                    base_dt = ahora
            else:
                base_dt = ahora
        vence_dt = base_dt + timedelta(days=DIAS_PRUEBA_GRATIS)

    segundos = (vence_dt - ahora).total_seconds()
    dias_rest = max(0, int((segundos + 86399) // 86400)) if segundos > 0 else 0
    return dias_rest, vence_dt.strftime("%Y-%m-%d")


def render_seccion_admin_cuentas(
    cargar_json_fn,
    guardar_json_fn,
    guardar_cuenta_fn,
    archivo_cuentas,
    max_usuarios_basico,
    super_admin_correo="",
):
    ocultar_priv = st.session_state.ocultar_info_sensible
    st.markdown("### 🔐 Admin de Cuentas, Pruebas Gratis e Ingresos")

    cuentas = cargar_json_fn(archivo_cuentas, [])
    ordenes_globales = cargar_json_fn("ordenes_pagos_pp.json", [])
    if not isinstance(ordenes_globales, list):
        ordenes_globales = []

    # =========================================================================
    # 1. RESUMEN FINANCIERO Y CONTADOR GLOBAL DE PRUEBAS / SUSCRIPCIONES
    # =========================================================================
    total_en_prueba = 0
    total_pruebas_vencidas = 0
    total_contratadas = 0
    ingreso_mensual_sin_iva = 0.0
    ingreso_mensual_con_iva = 0.0
    proyeccion_anual_sin_iva = 0.0
    proyeccion_anual_con_iva = 0.0
    setup_unico_mes_sin_iva = 0.0

    for cta in cuentas:
        id_cta = cta.get("id_cuenta")
        es_cta_super = id_cta == "cta-super-admin-equipo" or (
            super_admin_correo and cta.get("admin_correo", "").strip().lower() == super_admin_correo.lower()
        )
        if es_cta_super:
            continue

        estado_sub = cta.get("estado_suscripcion", "prueba")
        plan_id = cta.get("plan_id", "business")
        ciclo = cta.get("ciclo_pago", "mensual")
        usrs_cnt = max(3, int(cta.get("limite_usuarios") or len(cta.get("usuarios", [])) or 3))
        setup_pagado = float(cta.get("setup_pro_monto", 0.0))

        if estado_sub == "activa":
            total_contratadas += 1
            cot = calcular_cotizacion_plan(
                plan_id=plan_id,
                ciclo=ciclo,
                usuarios_totales=usrs_cnt,
                setup_pro_personalizado=setup_pagado if plan_id == "pro" else 0.0,
                incluir_iva=True,
            )
            ingreso_mensual_sin_iva += cot["mrr_sin_iva"]
            ingreso_mensual_con_iva += cot["mrr_con_iva"]
            proyeccion_anual_sin_iva += cot["arr_sin_iva"]
            proyeccion_anual_con_iva += cot["arr_con_iva"]
            if plan_id == "pro":
                setup_unico_mes_sin_iva += setup_pagado
        else:
            dias_r, _ = _calcular_dias_prueba_restantes(cta)
            if dias_r > 0:
                total_en_prueba += 1
            else:
                total_pruebas_vencidas += 1

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "⏳ En Prueba Gratis",
        f"{total_en_prueba} cuenta(s)",
        delta=f"{total_pruebas_vencidas} vencida(s)" if total_pruebas_vencidas else "Al día",
        delta_color="inverse" if total_pruebas_vencidas else "normal",
    )
    m2.metric("✅ Cuentas Contratadas", f"{total_contratadas} activa(s)")
    m3.metric(
        "💵 Ingreso del Mes (MRR)",
        f"${ingreso_mensual_sin_iva:,.2f} MXN",
        delta=f"${ingreso_mensual_con_iva:,.2f} con IVA",
    )
    m4.metric(
        "📈 Proyección Anual (ARR)",
        f"${proyeccion_anual_sin_iva:,.2f} MXN",
        delta=f"${proyeccion_anual_con_iva:,.2f} con IVA",
    )

    if setup_unico_mes_sin_iva > 0:
        st.caption(
            f"⚙️ Incluye **${setup_unico_mes_sin_iva:,.2f} MXN** (+ IVA) por cobros únicos de implementación/personalización en Plan Pro."
        )

    st.divider()

    tab_cuentas, tab_ordenes, tab_config_pagos = st.tabs([
        "🏢 Cuentas, Pruebas y Planes",
        f"💳 Pagos y Activaciones ({sum(1 for o in ordenes_globales if o.get('estatus') != 'Aprobado')})",
        "⚙️ Configurar Links de Pago y SPEI",
    ])

    # =========================================================================
    # TAB 1: GESTIÓN DE CUENTAS, DÍAS DE PRUEBA Y CÁLCULO INDIVIDUAL
    # =========================================================================
    with tab_cuentas:
        if not cuentas:
            st.info("Aún no hay cuentas de clientes registradas.")
        else:
            for idx_c, cta in enumerate(list(cuentas)):
                id_cta = cta.get("id_cuenta")
                lim_actual = cta.get("limite_usuarios", max_usuarios_basico)
                lim_texto = "Ilimitado" if lim_actual is None else str(lim_actual)
                correo_admin_txt = "••••••@••••••" if ocultar_priv else cta.get("admin_correo", "")
                es_cta_super = id_cta == "cta-super-admin-equipo" or (
                    super_admin_correo and cta.get("admin_correo", "").strip().lower() == super_admin_correo.lower()
                )

                estado_sub = cta.get("estado_suscripcion", "prueba")
                plan_id = cta.get("plan_id", "business")
                ciclo_pago = cta.get("ciclo_pago", "mensual")
                setup_pro_monto = float(cta.get("setup_pro_monto", 0.0))

                with st.container(border=True):
                    h1, h2 = st.columns([3.2, 1.2])
                    with h1:
                        if es_cta_super:
                            badge_estado = "👑 SUPERADMIN PLATAFORMA"
                        elif estado_sub == "activa":
                            plan_nom = PLANES_PERFECT_POINT.get(plan_id, {}).get("nombre", plan_id.upper())
                            badge_estado = f"✅ CONTRATADA • {plan_nom} ({ciclo_pago.upper()})"
                        else:
                            dias_rest, fecha_vence = _calcular_dias_prueba_restantes(cta)
                            if dias_rest > 0:
                                badge_estado = f"⏳ PRUEBA GRATIS: Quedan {dias_rest} día(s) (vence {fecha_vence})"
                            else:
                                badge_estado = f"🔴 PRUEBA VENCIDA (venció {fecha_vence})"

                        st.markdown(
                            f"**Cuenta:** `{id_cta}` — **Admin:** {cta.get('admin_nombre')} ({correo_admin_txt})  \n"
                            f"**Estatus:** `{badge_estado}`"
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

                    # Controles comerciales y de prueba gratis (solo para cuentas de clientes)
                    if not es_cta_super:
                        with st.expander("💼 Gestionar Prueba Gratis / Contratación e Ingresos de esta Cuenta", expanded=(estado_sub != "activa")):
                            p_c1, p_c2, p_c3, p_c4 = st.columns([1.2, 1.4, 1.1, 1.1])
                            nuevo_estado = p_c1.selectbox(
                                "Estado:",
                                ["prueba", "activa", "suspendida"],
                                index=["prueba", "activa", "suspendida"].index(estado_sub if estado_sub in ("prueba", "activa", "suspendida") else "prueba"),
                                key=f"est_sub_{id_cta}_{idx_c}",
                            )
                            nuevo_plan_id = p_c2.selectbox(
                                "Plan:",
                                ["lite", "business", "pro"],
                                format_func=lambda x: PLANES_PERFECT_POINT[x]["nombre"],
                                index=["lite", "business", "pro"].index(plan_id if plan_id in ("lite", "business", "pro") else "business"),
                                key=f"plan_sub_{id_cta}_{idx_c}",
                            )
                            nuevo_ciclo = p_c3.selectbox(
                                "Ciclo:",
                                ["mensual", "anual"],
                                format_func=lambda x: "Anual (2 meses gratis)" if x == "anual" else "Mensual",
                                index=1 if ciclo_pago == "anual" else 0,
                                key=f"ciclo_sub_{id_cta}_{idx_c}",
                            )
                            dias_ext = p_c4.number_input(
                                "Días prueba / vigencia:",
                                min_value=0,
                                max_value=365,
                                value=_calcular_dias_prueba_restantes(cta)[0] if nuevo_estado == "prueba" else (365 if nuevo_ciclo == "anual" else 30),
                                step=1,
                                key=f"dias_sub_{id_cta}_{idx_c}",
                            )

                            nuevo_setup = setup_pro_monto
                            if nuevo_plan_id == "pro":
                                nuevo_setup = st.number_input(
                                    "Setup / Personalización Pro (Cobro único MXN sin IVA):",
                                    min_value=0.0,
                                    max_value=200000.0,
                                    value=float(setup_pro_monto if setup_pro_monto > 0 else 4500.0),
                                    step=500.0,
                                    key=f"setup_sub_{id_cta}_{idx_c}",
                                )

                            usrs_calc = int(lim_actual) if lim_actual is not None else max(3, len(cta.get("usuarios", [])))
                            cot_cta = calcular_cotizacion_plan(
                                plan_id=nuevo_plan_id,
                                ciclo=nuevo_ciclo,
                                usuarios_totales=usrs_calc,
                                setup_pro_personalizado=nuevo_setup if nuevo_plan_id == "pro" else 0.0,
                                incluir_iva=True,
                            )

                            st.info(
                                f"📊 **Proyección de esta cuenta ({usrs_calc} usuarios):** "
                                f"Ingreso mensual (MRR): **${cot_cta['mrr_sin_iva']:,.2f} MXN** (${cot_cta['mrr_con_iva']:,.2f} c/IVA) • "
                                f"Proyección anual (ARR): **${cot_cta['arr_sin_iva']:,.2f} MXN** (${cot_cta['arr_con_iva']:,.2f} c/IVA)"
                            )

                            if st.button("💾 Guardar Estatus Comercial de la Cuenta", key=f"save_com_{id_cta}_{idx_c}", use_container_width=True):
                                cta["estado_suscripcion"] = nuevo_estado
                                cta["plan_id"] = nuevo_plan_id
                                cta["ciclo_pago"] = nuevo_ciclo
                                cta["setup_pro_monto"] = float(nuevo_setup) if nuevo_plan_id == "pro" else 0.0
                                if nuevo_estado == "prueba":
                                    cta["fecha_fin_prueba"] = (datetime.now() + timedelta(days=int(dias_ext))).strftime("%Y-%m-%d %H:%M:%S")
                                else:
                                    cta["fecha_fin_suscripcion"] = (datetime.now() + timedelta(days=int(dias_ext))).strftime("%Y-%m-%d %H:%M:%S")
                                guardar_cuenta_fn(cta)
                                st.success("Condiciones comerciales guardadas y proyección actualizada.")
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

    # =========================================================================
    # TAB 2: ÓRDENES DE PAGO RECIBIDAS DESDE LA VITRINA DE PLANES
    # =========================================================================
    with tab_ordenes:
        st.markdown("#### 💳 Órdenes y Comprobantes de Pago")
        if not ordenes_globales:
            st.info("Aún no se han registrado pagos desde el apartado de Planes y Precios.")
        else:
            for idx_o, ord_item in enumerate(reversed(ordenes_globales)):
                oid = ord_item.get("id_orden", f"ord-{idx_o}")
                est_o = ord_item.get("estatus", "Pendiente de validación")
                with st.container(border=True):
                    oc1, oc2 = st.columns([3.2, 1.3])
                    with oc1:
                        st.markdown(
                            f"**{oid}** — **{ord_item.get('nombre')}** (`{ord_item.get('correo')}`)  \n"
                            f"Plan: **{ord_item.get('plan_nombre')}** ({ord_item.get('ciclo', '').upper()}) • "
                            f"Usuarios: **{ord_item.get('usuarios_totales', 3)}** • "
                            f"Total: **${float(ord_item.get('total_primer_pago', 0)):,.2f} MXN** (c/IVA)"
                        )
                        st.caption(
                            f"Método: {ord_item.get('metodo_pago')} • Ref/RFC: `{ord_item.get('referencia') or 'N/A'}` • "
                            f"Fecha: {ord_item.get('fecha')} • Estatus: **{est_o}**"
                        )
                    with oc2:
                        if est_o == "Aprobado":
                            st.success("✅ Activo")
                        else:
                            if st.button("✅ Aprobar y Activar", key=f"aprob_ord_{oid}_{idx_o}", use_container_width=True):
                                ord_item["estatus"] = "Aprobado"
                                guardar_json_fn("ordenes_pagos_pp.json", ordenes_globales)

                                # Activar automáticamente la cuenta del cliente si existe
                                correo_o = ord_item.get("correo", "").strip().lower()
                                cuentas_act = cargar_json_fn(archivo_cuentas, [])
                                for cta_o in cuentas_act:
                                    if cta_o.get("admin_correo", "").strip().lower() == correo_o:
                                        cta_o["estado_suscripcion"] = "activa"
                                        cta_o["plan_id"] = ord_item.get("plan_id", "business")
                                        cta_o["ciclo_pago"] = ord_item.get("ciclo", "mensual")
                                        cta_o["limite_usuarios"] = int(ord_item.get("usuarios_totales", 3))
                                        cta_o["setup_pro_monto"] = float(ord_item.get("setup_unico", 0.0))
                                        dias_v = 365 if ord_item.get("ciclo") == "anual" else 30
                                        cta_o["fecha_fin_suscripcion"] = (datetime.now() + timedelta(days=dias_v)).strftime("%Y-%m-%d %H:%M:%S")
                                        guardar_cuenta_fn(cta_o)
                                        break
                                st.success("Pago aprobado y cuenta activada.")
                                st.rerun()

    # =========================================================================
    # TAB 3: CONFIGURACIÓN DE LINKS DE PAGO Y DATOS BANCARIOS SPEI
    # =========================================================================
    with tab_config_pagos:
        st.markdown("#### ⚙️ Configurar Pasarela y Datos Bancarios")
        st.caption("Estos datos se muestran automáticamente en la vitrina pública de Planes y Pagos.")
        cfg_p = cargar_json_fn("config_pagos_pp.json", CONFIG_PAGOS_DEFAULT)
        if not isinstance(cfg_p, dict):
            cfg_p = dict(CONFIG_PAGOS_DEFAULT)

        with st.form("form_cfg_pagos_super"):
            b_nom = st.text_input("Banco:", value=cfg_p.get("banco_nombre", "BBVA / STP"))
            b_ben = st.text_input("Beneficiario:", value=cfg_p.get("beneficiario", "Point Grid Media Agency"))
            b_clabe = st.text_input("CLABE Interbancaria (18 dígitos):", value=cfg_p.get("clabe", ""))
            l_lite = st.text_input("Enlace de pago Stripe/MercadoPago — Plan Lite (opcional):", value=cfg_p.get("link_pago_lite", ""))
            l_bus = st.text_input("Enlace de pago Stripe/MercadoPago — Plan Business (opcional):", value=cfg_p.get("link_pago_business", ""))
            l_pro = st.text_input("Enlace de pago Stripe/MercadoPago — Plan Pro (opcional):", value=cfg_p.get("link_pago_pro", ""))
            wa_v = st.text_input("WhatsApp Ventas (ej. 525667462837):", value=cfg_p.get("whatsapp_ventas", "525667462837"))

            if st.form_submit_button("💾 Guardar Configuración de Cobros", use_container_width=True):
                guardar_json_fn(
                    "config_pagos_pp.json",
                    {
                        "banco_nombre": b_nom.strip(),
                        "beneficiario": b_ben.strip(),
                        "clabe": b_clabe.strip(),
                        "link_pago_lite": l_lite.strip(),
                        "link_pago_business": l_bus.strip(),
                        "link_pago_pro": l_pro.strip(),
                        "whatsapp_ventas": wa_v.strip(),
                    },
                )
                st.success("Configuración de pagos guardada.")
                st.rerun()