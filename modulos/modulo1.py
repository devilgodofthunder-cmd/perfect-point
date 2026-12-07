import json
import os
from datetime import datetime
from pathlib import Path
import streamlit as st
import pandas as pd
from google import genai
from storage import guardar_datos


def _persistir_todo(db):
    """Guarda en storage y respalda en disco local para evitar pérdida de datos."""
    try:
        guardar_datos(db)
    except Exception:
        pass

    try:
        serializado = json.dumps(dict(db), ensure_ascii=False, indent=2)
        with open("datos_marketing.json", "w", encoding="utf-8") as f:
            f.write(serializado)
        backup_dir = Path.home() / ".perfect_point_data"
        backup_dir.mkdir(parents=True, exist_ok=True)
        with open(backup_dir / "datos_marketing.json", "w", encoding="utf-8") as f:
            f.write(serializado)
    except Exception:
        pass


def _asegurar_stock_marca(db, nombre_marca):
    if "stock_inventario" not in db or not isinstance(db["stock_inventario"], dict):
        db["stock_inventario"] = {}
    if nombre_marca not in db["stock_inventario"] or not isinstance(db["stock_inventario"][nombre_marca], list):
        db["stock_inventario"][nombre_marca] = []
    return db["stock_inventario"][nombre_marca]


def _sumar_a_stock(db, nombre_marca, articulo, cantidad, unidad, origen_pago=""):
    lista_stock = _asegurar_stock_marca(db, nombre_marca)
    art_limpio = articulo.strip()
    if not art_limpio or cantidad <= 0:
        return

    ahora_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    existente = next((item for item in lista_stock if item.get("articulo", "").strip().lower() == art_limpio.lower()), None)

    if existente:
        existente["cantidad"] = int(existente.get("cantidad", 0)) + int(cantidad)
        if unidad:
            existente["unidad"] = unidad
        existente["ultima_actualizacion"] = ahora_str
        existente.setdefault("historial", []).append({
            "fecha": ahora_str,
            "tipo": "Entrada (+)",
            "cantidad": int(cantidad),
            "detalle": origen_pago or "Compra registrada en Presupuesto",
        })
    else:
        lista_stock.append({
            "articulo": art_limpio,
            "cantidad": int(cantidad),
            "unidad": unidad or "piezas",
            "minimo_alerta": 50,
            "ultima_actualizacion": ahora_str,
            "historial": [
                {
                    "fecha": ahora_str,
                    "tipo": "Entrada (+)",
                    "cantidad": int(cantidad),
                    "detalle": origen_pago or "Compra registrada en Presupuesto",
                }
            ],
        })


def render():
    db = st.session_state.db
    marca = db["marca_activa"]
    st.subheader(f"💰 Presupuesto Inteligente — {marca}")

    if "datos_presupuesto" not in db:
        db["datos_presupuesto"] = {}

    def inicializar_marca(nombre_marca):
        if nombre_marca not in db["datos_presupuesto"]:
            db["datos_presupuesto"][nombre_marca] = {
                "conceptos": [
                    {
                        "Concepto": "Pauta Digital (Meta/Google)",
                        "Frecuencia": "Mensual",
                        "Monto_Periodo": 6000.0,
                        "Presupuesto_Mensual": 6000.0,
                        "Presupuesto_Anual": 72000.0,
                    },
                    {
                        "Concepto": "Producción Audiovisual",
                        "Frecuencia": "Trimestral",
                        "Monto_Periodo": 10500.0,
                        "Presupuesto_Mensual": 3500.0,
                        "Presupuesto_Anual": 42000.0,
                    },
                ],
                "gastos_reales": [],
            }
            _persistir_todo(db)
        _asegurar_stock_marca(db, nombre_marca)

    inicializar_marca(marca)
    datos = db["datos_presupuesto"][marca]

    if "ultimo_concepto_eliminado" not in st.session_state:
        st.session_state.ultimo_concepto_eliminado = None
    if "m1_panel_activo" not in st.session_state:
        st.session_state.m1_panel_activo = None

    # --- BOTÓN DESHACER ---
    if st.session_state.ultimo_concepto_eliminado and st.session_state.ultimo_concepto_eliminado.get("marca") == marca:
        rec = st.session_state.ultimo_concepto_eliminado
        col_undo1, col_undo2 = st.columns([3, 1])
        col_undo1.info(f"Partida eliminada recientemente: **{rec['concepto']['Concepto']}**")
        if col_undo2.button("↩️ Deshacer / Restaurar", use_container_width=True):
            datos["conceptos"].append(rec["concepto"])
            _persistir_todo(db)
            st.session_state.ultimo_concepto_eliminado = None
            st.success("Concepto restaurado exitosamente.")
            st.rerun()

    # --- BARRA DE BOTONES PRINCIPALES ATRACTIVOS ---
    panel_act = st.session_state.m1_panel_activo
    b1, b2, b3 = st.columns(3, gap="medium")
    with b1:
        lbl_proy = "▾ 📝 Proyección" if panel_act == "proyeccion" else "📝 Proyección"
        if st.button(lbl_proy, key="btn_toggle_proyeccion", use_container_width=True):
            st.session_state.m1_panel_activo = None if panel_act == "proyeccion" else "proyeccion"
            st.rerun()
    with b2:
        lbl_pago = "▾ 🧾 Registrar pago" if panel_act == "pago" else "🧾 Registrar pago"
        if st.button(lbl_pago, key="btn_toggle_registrar_pago", use_container_width=True):
            st.session_state.m1_panel_activo = None if panel_act == "pago" else "pago"
            st.rerun()
    with b3:
        lbl_ia = "▾ 🤖 Auditoría IA" if panel_act == "ia" else "🤖 Auditoría IA"
        if st.button(lbl_ia, key="btn_toggle_auditoria_ia", use_container_width=True):
            st.session_state.m1_panel_activo = None if panel_act == "ia" else "ia"
            st.rerun()

    # --- PANEL 1: PROYECCIÓN ---
    if st.session_state.m1_panel_activo == "proyeccion":
        with st.container(border=True):
            st.markdown("#### 📝 Proyección de Concepto")
            p1, p2, p3 = st.columns([2.2, 1.8, 1.5])
            concepto = p1.text_input("Concepto o partida:", placeholder="Ej. Impresión de Flyers / Pauta Meta", key="m1_proy_con")
            frecuencia = p2.selectbox(
                "Periodicidad:",
                ["Mensual", "Bimestral (cada 2 meses)", "Trimestral (cada 3 meses)", "Semestral (cada 6 meses)", "Pago único / Anual"],
                key="m1_proy_frec",
            )
            monto_periodo = p3.number_input("Monto por periodo ($):", min_value=0.0, step=100.0, key="m1_proy_monto")

            if frecuencia == "Mensual":
                p_mensual = monto_periodo
                p_anual = monto_periodo * 12
            elif frecuencia.startswith("Bimestral"):
                p_mensual = round(monto_periodo / 2, 2)
                p_anual = monto_periodo * 6
            elif frecuencia.startswith("Trimestral"):
                p_mensual = round(monto_periodo / 3, 2)
                p_anual = monto_periodo * 4
            elif frecuencia.startswith("Semestral"):
                p_mensual = round(monto_periodo / 6, 2)
                p_anual = monto_periodo * 2
            else:
                p_mensual = round(monto_periodo / 12, 2)
                p_anual = monto_periodo

            c_sub1, c_sub2, c_sub3 = st.columns([1.5, 1.5, 1.2])
            c_sub1.caption(f"Equivalente mensual: **${p_mensual:,.2f}**")
            c_sub2.caption(f"Costo anual total: **${p_anual:,.2f}**")
            if c_sub3.button("💾 Guardar Proyección", key="btn_guardar_proyeccion", use_container_width=True):
                if concepto.strip() and monto_periodo > 0:
                    if any(c["Concepto"].lower() == concepto.strip().lower() for c in datos["conceptos"]):
                        st.warning("Ese concepto ya existe en la lista.")
                    else:
                        datos["conceptos"].append({
                            "Concepto": concepto.strip(),
                            "Frecuencia": frecuencia.split(" ")[0],
                            "Monto_Periodo": monto_periodo,
                            "Presupuesto_Mensual": p_mensual,
                            "Presupuesto_Anual": p_anual,
                        })
                        _persistir_todo(db)
                        st.session_state.m1_panel_activo = None
                        st.success(f"Concepto '{concepto.strip()}' guardado.")
                        st.rerun()
                else:
                    st.warning("Escribe un concepto y un monto mayor a 0.")

    # --- PANEL 2: REGISTRAR PAGO + CONEXIÓN A STOCK ---
    if st.session_state.m1_panel_activo == "pago":
        with st.container(border=True):
            st.markdown("#### 🧾 Registrar Pago")
            lista_conceptos = [c["Concepto"] for c in datos["conceptos"]]

            r1, r2, r3, r4 = st.columns([2, 1.3, 1.3, 1.6])
            concepto_pago = r1.selectbox("Asignar al concepto:", lista_conceptos if lista_conceptos else ["Sin conceptos"], key="m1_pago_con")
            monto_real = r2.number_input("Monto pagado ($):", min_value=0.0, step=50.0, key="m1_pago_monto")
            mes_pago = r3.selectbox(
                "Mes de pago:",
                ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"],
                key="m1_pago_mes",
            )
            cobertura = r4.selectbox(
                "Cobertura:",
                ["1 mes (Mensual)", "2 meses (Bimestral)", "3 meses (Trimestral)", "6 meses (Semestral)", "Pago único / Todo el año"],
                key="m1_pago_cob",
            )

            archivo = st.file_uploader("Subir comprobante (opcional):", type=["pdf", "png", "jpg", "jpeg"], key="m1_pago_file")

            # --- OPCIÓN DE SUMAR A STOCK (CONECTADO CON MÓDULO 4 EVENTOS) ---
            op_c1, op_c2 = st.columns(2)
            sumar_stock = op_c1.checkbox("📦 Sumar este pago a Stock disponible (Eventos)", value=False, key="m1_chk_stock")
            dividir_gasto = op_c2.checkbox("🤝 Compartir este gasto con otras marcas", value=False, key="m1_chk_dividir")

            stock_articulo = ""
            stock_cantidad = 0
            stock_unidad = "piezas"
            repartir_stock = False

            if sumar_stock:
                with st.container(border=True):
                    st.caption("📦 **Ingreso automático al inventario de Eventos (Módulo 4)**")
                    s1, s2, s3 = st.columns([2.4, 1.2, 1.2])
                    stock_articulo = s1.text_input(
                        "Artículo / Material:",
                        placeholder="Ej. Flyers promocionales / Tazas / Lonas",
                        key="m1_stock_art",
                    )
                    stock_cantidad = s2.number_input("Cantidad a sumar:", min_value=1, step=10, value=100, key="m1_stock_cant")
                    stock_unidad = s3.selectbox("Unidad:", ["piezas", "paquetes", "cajas", "kits", "metros"], key="m1_stock_uni")
                    if dividir_gasto:
                        repartir_stock = st.checkbox("Dividir también la cantidad de stock entre las marcas participantes", value=True, key="m1_stock_rep")

            otras_marcas_disponibles = [m for m in db["marcas"].keys() if m != marca]
            marcas_seleccionadas = []
            if dividir_gasto:
                if otras_marcas_disponibles:
                    marcas_seleccionadas = st.multiselect("Marcas hermanas participantes:", otras_marcas_disponibles, key="m1_marcas_comp")
                    total_participantes = 1 + len(marcas_seleccionadas)
                    cuota = monto_real / total_participantes if total_participantes > 0 else monto_real
                    st.info(f"Dividido entre {total_participantes} marcas: **${cuota:,.2f} cada una**.")
                else:
                    st.warning("No hay más marcas registradas para compartir.")

            if st.button("💾 Guardar Pago", key="btn_guardar_pago_real", use_container_width=True):
                if not lista_conceptos or monto_real <= 0:
                    st.warning("Selecciona un concepto válido e ingresa un monto mayor a 0.")
                elif sumar_stock and not stock_articulo.strip():
                    st.warning("Escribe el nombre del artículo para sumarlo al stock disponible.")
                else:
                    nombre_archivo = archivo.name if archivo else "Sin archivo"
                    tipo_cobertura = cobertura.split(" ")[0] + (" meses" if "meses" in cobertura else " mes")
                    if "año" in cobertura:
                        tipo_cobertura = "Anual / Único"

                    nota_stock_txt = f" | +{int(stock_cantidad)} {stock_unidad} de {stock_articulo.strip()} en stock" if sumar_stock else ""

                    if dividir_gasto and marcas_seleccionadas:
                        participantes = 1 + len(marcas_seleccionadas)
                        monto_dividido = round(monto_real / participantes, 2)

                        datos["gastos_reales"].append({
                            "Concepto": f"{concepto_pago} (Compartido)",
                            "Monto": monto_dividido,
                            "Mes": mes_pago,
                            "Cobertura": tipo_cobertura,
                            "Comprobante": nombre_archivo,
                            "Nota": f"Dividido con: {', '.join(marcas_seleccionadas)}{nota_stock_txt}",
                        })

                        for m_dest in marcas_seleccionadas:
                            inicializar_marca(m_dest)
                            db["datos_presupuesto"][m_dest]["gastos_reales"].append({
                                "Concepto": f"{concepto_pago} (Compartido)",
                                "Monto": monto_dividido,
                                "Mes": mes_pago,
                                "Cobertura": tipo_cobertura,
                                "Comprobante": nombre_archivo,
                                "Nota": f"Gasto originado por {marca}{nota_stock_txt}",
                            })

                        if sumar_stock:
                            if repartir_stock:
                                cant_cada_una = max(1, int(stock_cantidad) // participantes)
                                _sumar_a_stock(db, marca, stock_articulo, cant_cada_una, stock_unidad, f"Pago compartido ({mes_pago})")
                                for m_dest in marcas_seleccionadas:
                                    _sumar_a_stock(db, m_dest, stock_articulo, cant_cada_una, stock_unidad, f"Pago compartido desde {marca} ({mes_pago})")
                            else:
                                _sumar_a_stock(db, marca, stock_articulo, stock_cantidad, stock_unidad, f"Pago compartido ({mes_pago})")

                        _persistir_todo(db)
                        st.session_state.m1_panel_activo = None
                        st.success("Gasto compartido registrado y sincronizado.")
                    else:
                        datos["gastos_reales"].append({
                            "Concepto": concepto_pago,
                            "Monto": monto_real,
                            "Mes": mes_pago,
                            "Cobertura": tipo_cobertura,
                            "Comprobante": nombre_archivo,
                            "Nota": f"Directo{nota_stock_txt}",
                        })
                        if sumar_stock:
                            _sumar_a_stock(db, marca, stock_articulo, stock_cantidad, stock_unidad, f"Pago {concepto_pago} ({mes_pago})")

                        _persistir_todo(db)
                        st.session_state.m1_panel_activo = None
                        st.success("Pago registrado correctamente.")
                    st.rerun()

    # --- MÉTRICAS DE CONTROL FINANCIERO ---
    df_conceptos = pd.DataFrame(datos["conceptos"])
    df_gastos = pd.DataFrame(datos["gastos_reales"])

    total_mensual = df_conceptos["Presupuesto_Mensual"].sum() if not df_conceptos.empty else 0.0
    total_anual = df_conceptos["Presupuesto_Anual"].sum() if not df_conceptos.empty else 0.0
    total_gastado = df_gastos["Monto"].sum() if not df_gastos.empty else 0.0

    # --- PANEL 3: AUDITORÍA IA GEMINI ---
    if st.session_state.m1_panel_activo == "ia":
        with st.container(border=True):
            st.markdown("#### 🤖 Auditoría Financiera con Gemini")
            api_key = db.get("gemini_api_key")
            if not api_key:
                st.warning("⚠️ Configura tu API Key de IA en el panel izquierdo para ejecutar el análisis.")
            else:
                if st.button("🚀 Ejecutar análisis financiero ahora", key="btn_run_gemini_fin", use_container_width=True):
                    with st.spinner("Gemini está evaluando los ciclos y anticipos de pago..."):
                        try:
                            client = genai.Client(api_key=api_key)
                            prompt = f"""
                            Eres director financiero y estratega de marketing.
                            Analiza la salud presupuestaria de la marca '{marca}':
                            - Base presupuestaria mensual prorrateada: ${total_mensual}
                            - Techo presupuestario anual: ${total_anual}
                            - Total gastado en caja: ${total_gastado}
                            - Detalle de conceptos proyectados con sus frecuencias: {df_conceptos.to_dict(orient='records')}
                            - Detalle de pagos reales efectuados con su cobertura: {df_gastos.to_dict(orient='records')}

                            Instrucciones:
                            1. Revisa si los gastos que parecen 'altos' corresponden en realidad a coberturas extendidas (trimestrales, semestrales o anuales).
                            2. Diagnostica si el ritmo de ejecución compromete el techo anual.
                            3. Entrega 3 recomendaciones puntuales de optimización de flujo de caja para esta marca y sus marcas vinculadas.
                            """
                            response = client.models.generate_content(
                                model="gemini-2.5-flash",
                                contents=prompt,
                            )
                            st.markdown(response.text)
                        except Exception as e:
                            st.error(f"Error con la API de Gemini: {str(e)}")

    st.markdown("---")
    m1, m2, m3 = st.columns(3)
    m1.metric("Presupuesto Mensual Base (Equivalente)", f"${total_mensual:,.2f}")
    m2.metric("Total Gastado Acumulado", f"${total_gastado:,.2f}")
    m3.metric("Presupuesto Anual Techo", f"${total_anual:,.2f}")

    if total_mensual > 0:
        if total_gastado > total_anual:
            st.error(f"🚨 **Exceso Crítico:** Se ha superado el presupuesto anual por ${(total_gastado - total_anual):,.2f}.")
        elif total_gastado > total_mensual:
            remanente_anual = total_anual - total_gastado
            st.warning(
                f"⚠️ **Atención:** Los pagos acumulados (${total_gastado:,.2f}) superan la base mensual de referencia (${total_mensual:,.2f}), "
                f"lo cual es usual si registraste pagos semestrales, trimestrales o anuales. **Te restan ${remanente_anual:,.2f} disponibles dentro del techo anual**."
            )
        else:
            st.success("✅ **Finanzas estables:** Todos los gastos están dentro de los márgenes previstos.")

    # --- TABLAS DE DETALLE ---
    t1, t2 = st.columns([5, 5])
    with t1:
        st.write("### Lista de Presupuestos")
        if datos["conceptos"]:
            h1, h2, h3, h4, h5 = st.columns([3, 2, 2, 2, 1])
            h1.caption("**Concepto**")
            h2.caption("**Frecuencia**")
            h3.caption("**Mensual Eq.**")
            h4.caption("**Techo Anual**")
            h5.caption("**Borrar**")

            for i, item in enumerate(datos["conceptos"]):
                c_nom, c_frec, c_men, c_anu, c_del = st.columns([3, 2, 2, 2, 1])
                c_nom.write(item["Concepto"])
                c_frec.write(item.get("Frecuencia", "Mensual"))
                c_men.write(f"${item['Presupuesto_Mensual']:,.2f}")
                c_anu.write(f"${item['Presupuesto_Anual']:,.2f}")

                if c_del.button("🗑️", key=f"del_btn_{i}", help=f"Eliminar {item['Concepto']}"):
                    st.session_state.ultimo_concepto_eliminado = {
                        "marca": marca,
                        "concepto": item,
                    }
                    datos["conceptos"].pop(i)
                    _persistir_todo(db)
                    st.rerun()
        else:
            st.info("No hay conceptos presupuestados.")

    with t2:
        st.write("### Historial de Pagos y Comprobantes")
        if not df_gastos.empty:
            st.dataframe(df_gastos, use_container_width=True)
        else:
            st.info("No hay pagos registrados para esta marca.")