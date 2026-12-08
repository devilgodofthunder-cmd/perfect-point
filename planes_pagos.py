# planes_pagos.py
import urllib.parse
from datetime import datetime, timedelta
import streamlit as st

DIAS_PRUEBA_GRATIS = 12
IVA_TASA = 0.16
PRECIO_USUARIO_EXTRA = 150.0
USUARIOS_BASE_INCLUIDOS = 3

PLANES_PERFECT_POINT = {
    "lite": {
        "id": "lite",
        "nombre": "PERFECT POINT LITE",
        "badge": "Agil & Puntual",
        "color": "#38bdf8",
        "enfoque": "Solución ágil y puntual para resolver 1 área específica.",
        "perfil": "Freelancers, marcas pequeñas o negocios (1 a 3 personas).",
        "precio_mensual": 590.0,
        "precio_anual": 5900.0,
        "ahorro_anual": 1180.0,
        "setup_base": 0.0,
        "setup_texto": "$0 MXN (Sin costo de setup)",
        "usuarios_base": 3,
        "beneficios": [
            "1 módulo a elegir (Resultados y PDFs, Prospección y briefs, o Archivo creativo y eventos)",
            "3 usuarios base incluidos ($150 MXN/mes por adicional)",
            "Carga estandarizada por plantillas de Excel y Google Sheets",
            "Alertas estándar del módulo contratado",
            "Roles básicos (Administrador y Operativo)",
            "Soporte estándar vía correo y tickets (48h hábiles)",
            "🎁 Plan Anual: ¡2 meses GRATIS! (Pagas 10 meses y ahorras $1,180 MXN + IVA)",
        ],
    },
    "business": {
        "id": "business",
        "nombre": "PERFECT POINT BUSINESS ★",
        "badge": "MÁS POPULAR",
        "color": "#10f5d2",
        "enfoque": "Suite completa estandarizada para agencias y equipos de marketing.",
        "perfil": "Agencias boutique/medianas y departamentos internos (3 a 10 personas).",
        "precio_mensual": 1690.0,
        "precio_anual": 16900.0,
        "ahorro_anual": 3380.0,
        "setup_base": 0.0,
        "setup_texto": "$0 MXN (Onboarding estándar incluido)",
        "usuarios_base": 3,
        "beneficios": [
            "Suite completa estándar (Resultados generales, Top 5 IA, Archivo creativo, Eventos, Prospección, Presupuestos y Recordatorios)",
            "3 usuarios base incluidos ($150 MXN/mes por adicional)",
            "Módulo Top 5 con Inteligencia Artificial incluido",
            "Conectores nativos con Meta Ads y Google Ads + sincronización dinámica Sheets",
            "Automatizaciones estandarizadas en Make y n8n",
            "Roles por cliente, gestor de cuenta y administrador",
            "Soporte prioritario por correo y canal comercial (24h hábiles)",
            "🎁 Plan Anual: ¡2 meses GRATIS! (Pagas 10 meses y ahorras $3,380 MXN + IVA)",
        ],
    },
    "pro": {
        "id": "pro",
        "nombre": "PERFECT POINT PRO (A MEDIDA)",
        "badge": "Enterprise / A Medida",
        "color": "#f59e0b",
        "enfoque": "Operación integral a la medida con herramientas y módulos exclusivos.",
        "perfil": "Agencias consolidadas, franquicias o empresas multi-marca (5 a 25+ personas).",
        "precio_mensual": 3490.0,
        "precio_anual": 34900.0,
        "ahorro_anual": 6980.0,
        "setup_base": 4500.0,
        "setup_texto": "Desde $4,500 MXN (Cobro único de implementación/personalización) + Mensualidad",
        "usuarios_base": 3,
        "beneficios": [
            "Suite completa estándar + módulos y herramientas exclusivas construidas a tu medida",
            "3 usuarios base incluidos ($150 MXN/mes por adicional) con esquema jerárquico granular",
            "Personalización total de KPIs, métricas, diseño de reportes y calibración de IA",
            "Sincronización bidireccional continua y webhooks abiertos a ERPs/CRMs externos",
            "Desarrollo y mantenimiento continuo de flujos personalizados en Make / n8n",
            "Soporte premium dedicado",
            "⚙️ Nota de inversión: La implementación/personalización (desde $4,500 MXN) es 1 cobro único inicial, independiente de la mensualidad o anualidad del plan",
            "🎁 Plan Anual: ¡2 meses GRATIS! (Pagas 10 meses y ahorras $6,980 MXN + IVA)",
        ],
    },
}

CONFIG_PAGOS_DEFAULT = {
    "banco_nombre": "BBVA / STP",
    "beneficiario": "Point Grid Media Agency",
    "clabe": "012180000000000000",
    "link_pago_lite": "",
    "link_pago_business": "",
    "link_pago_pro": "",
    "whatsapp_ventas": "525667462837",
}


def calcular_cotizacion_plan(
    plan_id: str,
    ciclo: str = "mensual",
    usuarios_totales: int = 3,
    setup_pro_personalizado: float | None = None,
    incluir_iva: bool = True,
) -> dict:
    plan = PLANES_PERFECT_POINT.get(plan_id, PLANES_PERFECT_POINT["business"])
    usuarios_tot = max(USUARIOS_BASE_INCLUIDOS, int(usuarios_totales))
    usuarios_extra = max(0, usuarios_tot - USUARIOS_BASE_INCLUIDOS)
    costo_extra_mensual = usuarios_extra * PRECIO_USUARIO_EXTRA

    es_anual = str(ciclo).lower() == "anual"
    if es_anual:
        base_plan = plan["precio_anual"]
        # En plan anual se pagan 10 meses (2 meses de cortesía también reflejados)
        extra_periodo = costo_extra_mensual * 10
        ahorro_ciclo = plan["ahorro_anual"] + (costo_extra_mensual * 2)
        mrr_equivalente = (plan["precio_anual"] / 12.0) + costo_extra_mensual
    else:
        base_plan = plan["precio_mensual"]
        extra_periodo = costo_extra_mensual
        ahorro_ciclo = 0.0
        mrr_equivalente = plan["precio_mensual"] + costo_extra_mensual

    if plan_id == "pro":
        setup_unico = float(setup_pro_personalizado) if setup_pro_personalizado is not None else plan["setup_base"]
    else:
        setup_unico = 0.0

    subtotal_recurrente = base_plan + extra_periodo
    subtotal_primer_pago = subtotal_recurrente + setup_unico
    iva_primer_pago = subtotal_primer_pago * IVA_TASA if incluir_iva else 0.0
    total_primer_pago = subtotal_primer_pago + iva_primer_pago

    iva_recurrente = subtotal_recurrente * IVA_TASA if incluir_iva else 0.0
    total_recurrente = subtotal_recurrente + iva_recurrente

    arr_sin_iva = (mrr_equivalente * 12.0) + setup_unico
    arr_con_iva = arr_sin_iva * (1.0 + IVA_TASA)

    return {
        "plan_id": plan_id,
        "plan_nombre": plan["nombre"],
        "ciclo": "Anual (2 meses gratis)" if es_anual else "Mensual",
        "es_anual": es_anual,
        "usuarios_totales": usuarios_tot,
        "usuarios_extra": usuarios_extra,
        "costo_extra_mensual": costo_extra_mensual,
        "base_plan": base_plan,
        "extra_periodo": extra_periodo,
        "setup_unico": setup_unico,
        "ahorro_ciclo": ahorro_ciclo,
        "subtotal_recurrente": subtotal_recurrente,
        "total_recurrente": total_recurrente,
        "subtotal_primer_pago": subtotal_primer_pago,
        "iva_primer_pago": iva_primer_pago,
        "total_primer_pago": total_primer_pago,
        "mrr_sin_iva": mrr_equivalente,
        "mrr_con_iva": mrr_equivalente * (1.0 + IVA_TASA),
        "arr_sin_iva": arr_sin_iva,
        "arr_con_iva": arr_con_iva,
    }


def render_vitrina_planes_y_pagos(
    cargar_json_fn,
    guardar_json_fn,
    archivo_cuentas: str,
    archivo_config_pagos: str = "config_pagos_pp.json",
    cuenta_activa: dict | None = None,
    guardar_cuenta_fn=None,
):
    cfg_pagos = cargar_json_fn(archivo_config_pagos, CONFIG_PAGOS_DEFAULT)
    if not isinstance(cfg_pagos, dict):
        cfg_pagos = dict(CONFIG_PAGOS_DEFAULT)
    for k_def, v_def in CONFIG_PAGOS_DEFAULT.items():
        cfg_pagos.setdefault(k_def, v_def)

    st.markdown(
        """
        <div style="background:linear-gradient(135deg, rgba(11,16,16,0.96), rgba(11,45,41,0.92));
                    border:1px solid rgba(16,245,210,0.45); border-radius:16px; padding:20px 24px; margin-bottom:18px;">
            <div style="font-size:0.8rem; font-weight:800; letter-spacing:1.6px; color:#10f5d2; text-transform:uppercase;">
                💎 Planes y Licenciamiento PERFECT POINT (MXN + IVA)
            </div>
            <h2 style="margin:6px 0 4px 0; color:#ffffff; font-size:1.75rem;">
                Elige el plan ideal para escalar tu agencia o marca
            </h2>
            <p style="margin:0; color:#cbd5e1; font-size:0.92rem;">
                Todos los planes incluyen <b>3 usuarios base</b> y <b>12 días de prueba gratis</b>.
                En contratación <b>Anual obtienes 2 meses GRATIS</b> (pagas solo 10 mensualidades). Precios más 16% IVA (Facturación CFDI en México).
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c_top1, c_top2 = st.columns([1.4, 2.2])
    with c_top1:
        ciclo_sel = st.radio(
            "Modalidad de facturación:",
            ["Mensual", "Anual (🎁 2 meses gratis)"],
            horizontal=True,
            key="pp_vitrina_ciclo_radio",
        )
    es_anual_ui = ciclo_sel.startswith("Anual")

    with c_top2:
        usuarios_cot = st.slider(
            "¿Cuántos usuarios necesita tu equipo? (3 base incluidos, +$150 MXN/mes por usuario extra):",
            min_value=3,
            max_value=30,
            value=3,
            step=1,
            key="pp_vitrina_usuarios_slider",
        )

    # 3 Tarjetas Comparativas
    cols_planes = st.columns(3, gap="medium")
    orden_ids = ["lite", "business", "pro"]

    for idx_p, pid in enumerate(orden_ids):
        p = PLANES_PERFECT_POINT[pid]
        cot = calcular_cotizacion_plan(
            plan_id=pid,
            ciclo="anual" if es_anual_ui else "mensual",
            usuarios_totales=usuarios_cot,
            incluir_iva=True,
        )
        borde_card = f"2px solid {p['color']}" if pid == "business" else f"1px solid {p['color']}66"
        precio_mostrar = f"${p['precio_anual']:,.0f}" if es_anual_ui else f"${p['precio_mensual']:,.0f}"
        periodo_mostrar = "MXN / año + IVA" if es_anual_ui else "MXN / mes + IVA"

        with cols_planes[idx_p]:
            st.markdown(
                f"""
                <div style="background:#0b1010; border:{borde_card}; border-radius:16px; padding:18px; min-height:540px;">
                    <div style="display:inline-block; background:{p['color']}22; color:{p['color']};
                                border:1px solid {p['color']}; border-radius:999px; padding:3px 12px;
                                font-size:0.74rem; font-weight:800; margin-bottom:8px;">
                        {p['badge']}
                    </div>
                    <h3 style="margin:0 0 6px 0; color:#ffffff; font-size:1.18rem;">{p['nombre']}</h3>
                    <p style="color:#94a3b8; font-size:0.82rem; min-height:38px;">{p['enfoque']}</p>
                    <div style="margin:12px 0; padding:12px; background:rgba(255,255,255,0.03); border-radius:12px;">
                        <div style="font-size:1.85rem; font-weight:900; color:{p['color']}; line-height:1.1;">
                            {precio_mostrar}
                        </div>
                        <div style="font-size:0.78rem; color:#cbd5e1; margin-top:2px;">{periodo_mostrar}</div>
                        <div style="font-size:0.78rem; color:#22c55e; font-weight:700; margin-top:6px;">
                            🎁 Anual: Ahorras ${p['ahorro_anual']:,.0f} MXN (2 meses gratis)
                        </div>
                    </div>
                    <div style="font-size:0.78rem; color:#f8fafc; background:rgba(16,245,210,0.08);
                                border-left:3px solid {p['color']}; padding:8px 10px; border-radius:6px; margin-bottom:10px;">
                        <b>Setup / Implementación:</b> {p['setup_texto']}
                    </div>
                    <div style="font-size:0.8rem; color:#e2e8f0;">
                        <b>Tu cotización ({usuarios_cot} usuarios):</b><br>
                        • Primer pago (con IVA): <b>${cot['total_primer_pago']:,.2f} MXN</b><br>
                        {"• Pago recurrente posterior (con IVA): <b>$" + f"{cot['total_recurrente']:,.2f}" + " MXN</b>" if pid == "pro" else ""}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander(f"📋 Ver todo lo que incluye {p['nombre']}", expanded=(pid == "business")):
                st.caption(f"👥 **Perfil ideal:** {p['perfil']}")
                for ben in p["beneficios"]:
                    st.markdown(f"✅ {ben}")

    st.divider()

    # =========================================================================
    # CHECKOUT / CONTRATACIÓN Y FORMAS DE PAGO DIRECTAS
    # =========================================================================
    st.markdown("### 💳 Contratar Plan y Realizar Pago")
    st.caption("Selecciona tu plan, revisa el desglose exacto (incluyendo diferencia entre implementación única y mensualidad en Plan Pro) y elige tu forma de pago.")

    ck1, ck2 = st.columns([1.35, 1.65], gap="large")

    with ck1:
        plan_elegido_lbl = st.selectbox(
            "1. Plan a contratar:",
            [
                "PERFECT POINT LITE ($590/mes)",
                "PERFECT POINT BUSINESS ★ ($1,690/mes)",
                "PERFECT POINT PRO (A MEDIDA) ($3,490/mes + Setup único)",
            ],
            index=1,
            key="checkout_plan_sel",
        )
        if "LITE" in plan_elegido_lbl:
            pid_chk = "lite"
        elif "PRO" in plan_elegido_lbl:
            pid_chk = "pro"
        else:
            pid_chk = "business"

        ciclo_chk = st.radio(
            "2. Ciclo de pago:",
            ["Mensual", "Anual (Ahorra 2 mensualidades)"],
            index=1 if es_anual_ui else 0,
            horizontal=True,
            key="checkout_ciclo_radio",
        )
        es_anual_chk = ciclo_chk.startswith("Anual")

        usrs_chk = st.number_input(
            "3. Total de usuarios (3 incluidos):",
            min_value=3,
            max_value=50,
            value=int(usuarios_cot),
            step=1,
            key="checkout_usrs_num",
        )

        setup_custom = 4500.0
        if pid_chk == "pro":
            st.info(
                "⚙️ **Importante sobre Plan Pro:** La cuota de **implementación y personalización a la medida** "
                "(desde $4,500 MXN + IVA) es **1 solo cobro único** al arrancar. Tu mensualidad (o anualidad) "
                "es independiente y corresponde al uso continuo de la plataforma."
            )
            setup_custom = st.number_input(
                "Monto acordado de Implementación / Setup único (MXN sin IVA):",
                min_value=4500.0,
                max_value=150000.0,
                value=4500.0,
                step=500.0,
                key="checkout_setup_pro_num",
            )

        cot_final = calcular_cotizacion_plan(
            plan_id=pid_chk,
            ciclo="anual" if es_anual_chk else "mensual",
            usuarios_totales=int(usrs_chk),
            setup_pro_personalizado=setup_custom if pid_chk == "pro" else 0.0,
            incluir_iva=True,
        )

        with st.container(border=True):
            st.markdown("#### 🧾 Resumen de Inversión")
            st.write(f"**Plan:** {cot_final['plan_nombre']}")
            st.write(f"**Modalidad:** {cot_final['ciclo']}")
            st.write(f"**Licencia base ({cot_final['usuarios_totales']} usuarios):** ${cot_final['subtotal_recurrente']:,.2f} MXN")
            if pid_chk == "pro":
                st.write(f"**Implementación / Personalización (Cobro único):** ${cot_final['setup_unico']:,.2f} MXN")
            if cot_final["ahorro_ciclo"] > 0:
                st.success(f"🎁 **Ahorro anual aplicado (2 meses gratis):** ${cot_final['ahorro_ciclo']:,.2f} MXN")
            st.write(f"**IVA (16%):** ${cot_final['iva_primer_pago']:,.2f} MXN")
            st.markdown(f"### Total a pagar hoy: `${cot_final['total_primer_pago']:,.2f} MXN`")
            if pid_chk == "pro":
                st.caption(
                    f"A partir del siguiente periodo pagarás únicamente tu licencia recurrente: "
                    f"**${cot_final['total_recurrente']:,.2f} MXN** (IVA incluido) {'al año' if es_anual_chk else 'al mes'}."
                )

    with ck2:
        metodo_pago = st.selectbox(
            "4. Elige tu forma de pago:",
            [
                "💳 Tarjeta de Crédito / Débito (Enlace de Pago en Línea)",
                "🏦 Transferencia Electrónica SPEI (México)",
                "🧾 Solicitar Factura CFDI y Liga de Pago Personalizada",
            ],
            key="checkout_metodo_sel",
        )

        link_directo = cfg_pagos.get(f"link_pago_{pid_chk}", "").strip()

        if metodo_pago.startswith("💳"):
            with st.container(border=True):
                st.markdown("**Pago con Tarjeta (Visa / Mastercard / AMEX)**")
                if link_directo:
                    st.write("Haz clic en el botón de abajo para completar tu pago seguro en línea y luego registra tu referencia:")
                    st.link_button(
                        f"💳 Pagar ${cot_final['total_primer_pago']:,.2f} MXN en Línea",
                        link_directo,
                        use_container_width=True,
                    )
                else:
                    st.info(
                        "Pago procesado vía pasarela segura (Stripe / Mercado Pago). "
                        "Completa tus datos abajo para generar tu orden y recibir tu enlace de cobro inmediato."
                    )

        elif metodo_pago.startswith("🏦"):
            with st.container(border=True):
                st.markdown("**Datos para Transferencia SPEI (MXN)**")
                st.write(f"• **Banco:** {cfg_pagos.get('banco_nombre')}")
                st.write(f"• **Beneficiario:** {cfg_pagos.get('beneficiario')}")
                st.code(cfg_pagos.get("clabe"), language="text")
                st.write(f"• **Monto exacto (IVA incluido):** `${cot_final['total_primer_pago']:,.2f} MXN`")
                st.caption("Usa el nombre de tu empresa o correo como concepto de pago.")

        else:
            with st.container(border=True):
                st.markdown("**Facturación CFDI y Orden de Compra**")
                st.write("Registra tu solicitud abajo con tus datos fiscales o requerimiento y activamos tu cuenta de inmediato.")

        st.markdown("#### 📩 Registrar Pago / Activar Cuenta")
        nombre_def = cuenta_activa.get("admin_nombre", "") if cuenta_activa else ""
        correo_def = cuenta_activa.get("admin_correo", "") if cuenta_activa else ""

        with st.form("form_registrar_pago_pp"):
            nom_cli = st.text_input("Nombre o Empresa:", value=nombre_def, placeholder="Ej. Agencia Impulso MX")
            cor_cli = st.text_input("Correo de la cuenta:", value=correo_def, placeholder="admin@tuempresa.com")
            tel_cli = st.text_input("WhatsApp de contacto:", placeholder="55 1234 5678")
            ref_pago = st.text_input(
                "Folio / Referencia de pago o RFC (si requieres factura):",
                placeholder="Ej. SPEI-984321 o RFC XAXX010101000",
            )
            enviar_orden = st.form_submit_button("✅ Confirmar Pago / Solicitar Activación", use_container_width=True)

            if enviar_orden:
                if not nom_cli.strip() or not cor_cli.strip():
                    st.warning("Por favor ingresa tu nombre/empresa y correo electrónico.")
                else:
                    ahora_str = datetime.now().strftime("%Y-%m-%d %I:%M %p")
                    orden = {
                        "id_orden": f"ORD-{int(datetime.now().timestamp())}",
                        "fecha": ahora_str,
                        "nombre": nom_cli.strip(),
                        "correo": cor_cli.strip().lower(),
                        "telefono": tel_cli.strip(),
                        "plan_id": pid_chk,
                        "plan_nombre": cot_final["plan_nombre"],
                        "ciclo": "anual" if es_anual_chk else "mensual",
                        "usuarios_totales": int(usrs_chk),
                        "setup_unico": cot_final["setup_unico"],
                        "subtotal_primer_pago": cot_final["subtotal_primer_pago"],
                        "total_primer_pago": cot_final["total_primer_pago"],
                        "mrr_sin_iva": cot_final["mrr_sin_iva"],
                        "arr_sin_iva": cot_final["arr_sin_iva"],
                        "metodo_pago": metodo_pago,
                        "referencia": ref_pago.strip(),
                        "estatus": "Pendiente de validación",
                    }

                    # Guardar en historial global de órdenes y vincular a la cuenta si ya existe
                    ordenes_globales = cargar_json_fn("ordenes_pagos_pp.json", [])
                    if not isinstance(ordenes_globales, list):
                        ordenes_globales = []
                    ordenes_globales.append(orden)
                    guardar_json_fn("ordenes_pagos_pp.json", ordenes_globales)

                    cuentas = cargar_json_fn(archivo_cuentas, [])
                    for cta in cuentas:
                        if cta.get("admin_correo", "").strip().lower() == cor_cli.strip().lower():
                            cta.setdefault("ordenes_pago", []).append(orden)
                            if guardar_cuenta_fn:
                                guardar_cuenta_fn(cta)
                            break

                    st.success(
                        f"¡Listo, **{nom_cli.strip()}**! Tu orden `{orden['id_orden']}` por "
                        f"**${cot_final['total_primer_pago']:,.2f} MXN** quedó registrada."
                    )
                    msg_wa = urllib.parse.quote(
                        f"Hola, acabo de registrar mi pago/orden {orden['id_orden']} en PERFECT POINT "
                        f"({cot_final['plan_nombre']} - {cot_final['ciclo']} por ${cot_final['total_primer_pago']:,.2f} MXN). "
                        f"Correo: {cor_cli.strip()} | Ref: {ref_pago.strip()}"
                    )
                    wa_num = cfg_pagos.get("whatsapp_ventas", "525667462837")
                    st.link_button(
                        "📲 Enviar comprobante por WhatsApp para activación express",
                        f"https://wa.me/{wa_num}?text={msg_wa}",
                        use_container_width=True,
                    )