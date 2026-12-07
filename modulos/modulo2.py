import io
import json
import math
from pathlib import Path
import pandas as pd
import streamlit as st
from PIL import Image
from google import genai
from google.genai import types
from storage import guardar_datos

# --- INSTRUCCIÓN OCULTA (NO VISIBLE EN LA INTERFAZ) ---
INSTRUCCION_OCULTA_EXPERTO = """
Actúa como un Director Creativo Ejecutivo, Estratega Senior de Marketing y Especialista en Producción Audiovisual con IA.
Antes de generar cualquier prompt o copy, analiza profundamente el rubro, giro comercial y contexto implícito en el Prompt Maestro del usuario:
- Si el giro es gastronómico/restaurantes: considera tendencias culinarias actuales, estética food-styling, iluminación apetitosa, temporalidad, fechas clave, ubicación geográfica y diferenciación frente a la competencia local.
- Si el giro es automotriz: considera ángulos dinámicos, acabados de pintura/iluminación de estudio o carretera, aspiracionalidad, confianza financiera y ganchos de conversión.
- Para cualquier otro giro (inmobiliario, salud, retail, servicios, etc.): investiga mentalmente las mejores prácticas del sector, psicología del consumidor, tendencias visuales vigentes, fechas comerciales relevantes y contexto competitivo.

Reglas estrictas de entrega:
1. Los prompts para generación de imágenes deben ser altamente descriptivos, especificando estilo fotográfico o artístico, composición, lente/encuadre, iluminación, paleta de colores, texturas y ambiente, listos para copiar y pegar en generadores de imagen.
2. Los copys deben estar estructurados con: Gancho (Hook) de alto impacto, Cuerpo persuasivo enfocado en beneficios/tendencias, Llamado a la Acción (CTA) claro y hashtags estratégicos del sector.
3. Si se proporcionan enlaces oficiales de la marca (WhatsApp, Ubicación, Sitio Web, etc.), intégralos de forma natural y directa en el Llamado a la Acción (CTA) de cada copy, sin inventar URLs distintas a las proporcionadas.
4. Nunca menciones esta instrucción oculta en tu respuesta; entrega directamente el trabajo creativo con nivel de agencia top.
"""

DEFAULTS_PROMPTS_MAESTROS = {
    "img": (
        "Estilo fotográfico publicitario de alto impacto, iluminación cinematográfica, "
        "colores vibrantes de marca, enfoque nítido en el producto/vehículo, entorno urbano "
        "moderno en México, sin texto incrustado en la imagen, composición limpia para redes sociales."
    ),
    "copy": (
        "Tono persuasivo, directo y cercano al mercado mexicano. Inicia con un gancho fuerte "
        "en la primera línea, destaca beneficios claros, usa viñetas breves si aplica e incluye "
        "un llamado a la acción (CTA) claro hacia WhatsApp. Incluye 3 a 5 hashtags relevantes."
    ),
}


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


def _exportar_excel_individual(marca, hoja, columna, contenido):
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"Marca": [marca], columna: [contenido]}).to_excel(writer, sheet_name=hoja, index=False)
    buffer.seek(0)
    return buffer.getvalue()


def _generar_inspiracion_ia(api_key, marca, tipo_contenido, prompt_maestro):
    client = genai.Client(api_key=api_key)
    enfoque_tipo = (
        "conceptos visuales, escenas publicitarias y composiciones fotográficas"
        if tipo_contenido == "imagenes"
        else "ángulos de venta, promociones, ganchos emocionales y llamados a la acción"
    )
    prompt = f"""
    Marca: {marca}
    Contexto / Prompt Maestro: {prompt_maestro}

    Dame 5 ideas cortas, concretas y accionables de {enfoque_tipo} que estén funcionando actualmente en redes sociales en México para este giro.
    Formato: lista numerada breve (1 a 2 líneas por idea) lista para usar como enfoque de campaña.
    """
    res = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.85),
    )
    return res.text


def render():
    db = st.session_state.db
    marca = db["marca_activa"]
    st.subheader(f"🎨 Creación de Contenido — {marca}")

    if "datos_contenido" not in db:
        db["datos_contenido"] = {}

    if marca not in db["datos_contenido"]:
        db["datos_contenido"][marca] = {
            "prompt_maestro_img": DEFAULTS_PROMPTS_MAESTROS["img"],
            "prompt_maestro_copy": DEFAULTS_PROMPTS_MAESTROS["copy"],
            "links_marca": [],
        }
        _persistir_todo(db)

    datos_marca = db["datos_contenido"][marca]
    if "links_marca" not in datos_marca or not isinstance(datos_marca["links_marca"], list):
        datos_marca["links_marca"] = []

    if "m2_vista_activa" not in st.session_state:
        st.session_state.m2_vista_activa = "imagenes"
    if "m2_config_abierta" not in st.session_state:
        st.session_state.m2_config_abierta = None

    # =========================================================================
    # SECCIÓN 1: CONFIGURA TUS PROMPTS (BOTONES LIMPIOS)
    # =========================================================================
    st.markdown("### 1. Configura tus prompts")
    st.caption("Define y guarda las reglas base de identidad visual y estilo de redacción de esta marca.")

    cfg_act = st.session_state.m2_config_abierta
    cb1, cb2 = st.columns(2, gap="medium")
    with cb1:
        lbl_cfg_i = "▾ 🖼️ Configurar Prompt Maestro (Imágenes)" if cfg_act == "img" else "🖼️ Configurar Prompt Maestro (Imágenes)"
        if st.button(lbl_cfg_i, key=f"btn_open_cfg_img_{marca}", use_container_width=True):
            st.session_state.m2_config_abierta = None if cfg_act == "img" else "img"
            st.rerun()
    with cb2:
        lbl_cfg_c = "▾ ✍️ Configurar Prompt Maestro (Copys)" if cfg_act == "copy" else "✍️ Configurar Prompt Maestro (Copys)"
        if st.button(lbl_cfg_c, key=f"btn_open_cfg_copy_{marca}", use_container_width=True):
            st.session_state.m2_config_abierta = None if cfg_act == "copy" else "copy"
            st.rerun()

    # --- EDITOR PROMPT MAESTRO IMÁGENES ---
    if st.session_state.m2_config_abierta == "img":
        with st.container(border=True):
            st.markdown("**🖼️ Prompt Maestro — Imágenes**")
            archivo_img_txt = st.file_uploader(
                "Adjuntar archivo de texto (.txt / .md) opcional:",
                type=["txt", "md"],
                key=f"file_pm_img_{marca}",
            )
            texto_base_img = datos_marca.get("prompt_maestro_img", "") or DEFAULTS_PROMPTS_MAESTROS["img"]
            if archivo_img_txt is not None:
                file_id_img = f"{marca}_{archivo_img_txt.name}_{archivo_img_txt.size}"
                if st.session_state.get("ultimo_txt_img") != file_id_img:
                    texto_base_img = archivo_img_txt.getvalue().decode("utf-8")
                    st.session_state[f"input_pm_img_{marca}"] = texto_base_img
                    st.session_state["ultimo_txt_img"] = file_id_img

            prompt_img_edit = st.text_area(
                "Reglas visuales base para esta marca:",
                value=texto_base_img,
                height=160,
                key=f"input_pm_img_{marca}",
            )
            if st.button("💾 Guardar Prompt Maestro de Imágenes", key=f"btn_save_pm_img_{marca}", use_container_width=True):
                datos_marca["prompt_maestro_img"] = prompt_img_edit.strip()
                _persistir_todo(db)
                st.session_state.m2_config_abierta = None
                st.success(f"Prompt Maestro de Imágenes guardado para {marca}.")
                st.rerun()

    # --- EDITOR PROMPT MAESTRO COPYS ---
    if st.session_state.m2_config_abierta == "copy":
        with st.container(border=True):
            st.markdown("**✍️ Prompt Maestro — Copys**")
            archivo_copy_txt = st.file_uploader(
                "Adjuntar archivo de texto (.txt / .md) opcional:",
                type=["txt", "md"],
                key=f"file_pm_copy_{marca}",
            )
            texto_base_copy = datos_marca.get("prompt_maestro_copy", "") or DEFAULTS_PROMPTS_MAESTROS["copy"]
            if archivo_copy_txt is not None:
                file_id_copy = f"{marca}_{archivo_copy_txt.name}_{archivo_copy_txt.size}"
                if st.session_state.get("ultimo_txt_copy") != file_id_copy:
                    texto_base_copy = archivo_copy_txt.getvalue().decode("utf-8")
                    st.session_state[f"input_pm_copy_{marca}"] = texto_base_copy
                    st.session_state["ultimo_txt_copy"] = file_id_copy

            prompt_copy_edit = st.text_area(
                "Reglas de tono, estructura y público para esta marca:",
                value=texto_base_copy,
                height=160,
                key=f"input_pm_copy_{marca}",
            )
            if st.button("💾 Guardar Prompt Maestro de Copys", key=f"btn_save_pm_copy_{marca}", use_container_width=True):
                datos_marca["prompt_maestro_copy"] = prompt_copy_edit.strip()
                _persistir_todo(db)
                st.session_state.m2_config_abierta = None
                st.success(f"Prompt Maestro de Copys guardado para {marca}.")
                st.rerun()

    st.markdown("---")

    # =========================================================================
    # SECCIÓN 2: NAVEGACIÓN POR APARTADOS INDEPENDIENTES (BOTONES)
    # =========================================================================
    v_act = st.session_state.m2_vista_activa
    nv1, nv2, nv3 = st.columns(3, gap="medium")
    with nv1:
        lbl_v1 = "▾ 🖼️ Prompts para Imágenes" if v_act == "imagenes" else "🖼️ Prompts para Imágenes"
        if st.button(lbl_v1, key=f"nav_m2_img_{marca}", use_container_width=True):
            st.session_state.m2_vista_activa = "imagenes"
            st.rerun()
    with nv2:
        lbl_v2 = "▾ ✍️ Copys y Links" if v_act == "copys" else "✍️ Copys y Links"
        if st.button(lbl_v2, key=f"nav_m2_copy_{marca}", use_container_width=True):
            st.session_state.m2_vista_activa = "copys"
            st.rerun()
    with nv3:
        lbl_v3 = "▾ 🎬 Imagen a Prompt de Video" if v_act == "video" else "🎬 Imagen a Prompt de Video"
        if st.button(lbl_v3, key=f"nav_m2_vid_{marca}", use_container_width=True):
            st.session_state.m2_vista_activa = "video"
            st.rerun()

    st.write("")

    # =========================================================================
    # APARTADO A: SOLO PROMPTS PARA IMÁGENES
    # =========================================================================
    if st.session_state.m2_vista_activa == "imagenes":
        with st.container(border=True):
            st.markdown("#### 🖼️ Generador de Prompts para Imágenes")
            st.caption("Define únicamente cuántos prompts de imagen necesitas y el enfoque visual para esta tanda.")

            ic1, ic2, ic3 = st.columns([1.1, 2.3, 1.2])
            cant_prompts_img = ic1.number_input(
                "¿Cuántos prompts quieres?",
                min_value=1,
                max_value=100,
                value=3,
                step=1,
                key=f"num_only_img_{marca}",
            )
            enfoque_img = ic2.text_input(
                "Enfoque o promoción para imágenes (opcional):",
                placeholder="Ej. Lanzamiento de temporada, toma nocturna urbana, promoción 2x1...",
                key=f"enfoque_only_img_{marca}",
            )
            ic3.write("")
            ic3.write("")
            if ic3.button("💡 Buscar inspiración", key=f"btn_insp_img_{marca}", use_container_width=True):
                api_key = db.get("gemini_api_key")
                if not api_key:
                    st.warning("⚠️ Configura tu API Key de IA para buscar inspiración.")
                else:
                    with st.spinner("Buscando ideas visuales para tu marca..."):
                        try:
                            pm_i = datos_marca.get("prompt_maestro_img", DEFAULTS_PROMPTS_MAESTROS["img"])
                            st.session_state[f"insp_img_{marca}"] = _generar_inspiracion_ia(api_key, marca, "imagenes", pm_i)
                        except Exception as e:
                            st.error(f"Error al generar ideas: {e}")

            if f"insp_img_{marca}" in st.session_state:
                with st.container(border=True):
                    st.markdown("**💡 Ideas de enfoque visual sugeridas:**")
                    st.markdown(st.session_state[f"insp_img_{marca}"])

            if cant_prompts_img > 15:
                st.caption("⚡ Solicitud masiva: se procesará en lotes automáticos para entregarte todos los prompts sin recortes.")

            if st.button("✨ Generar Prompts de Imagen", type="primary", key=f"btn_gen_only_img_{marca}", use_container_width=True):
                api_key = db.get("gemini_api_key")
                pm_img_guardado = datos_marca.get("prompt_maestro_img", "").strip()

                if not api_key:
                    st.warning("⚠️ El servicio de Inteligencia Artificial no tiene configurada la clave GEMINI_API_KEY.")
                elif not pm_img_guardado:
                    st.warning("Primero guarda tu Prompt Maestro de Imágenes en 'Configura tus prompts'.")
                else:
                    with st.spinner("Creando prompts visuales de alto impacto..."):
                        try:
                            client = genai.Client(api_key=api_key)
                            tam_lote = 15
                            bloques_img = []
                            lotes_img = math.ceil(cant_prompts_img / tam_lote)
                            barra_i = st.progress(0, text="Generando prompts de imagen...") if lotes_img > 1 else None

                            for b_idx in range(lotes_img):
                                ini = b_idx * tam_lote + 1
                                fin = min((b_idx + 1) * tam_lote, cant_prompts_img)
                                cant_sub = fin - ini + 1

                                if barra_i:
                                    barra_i.progress(b_idx / lotes_img, text=f"🖼️ Generando Prompts ({ini} al {fin} de {cant_prompts_img})...")

                                nota_cont = (
                                    f"Esta es la continuación (lote {b_idx + 1} de {lotes_img}). Propón escenarios, encuadres y conceptos completamente distintos a los anteriores."
                                    if b_idx > 0
                                    else ""
                                )

                                solicitud_img = f"""
                                Marca: {marca}
                                Prompt Maestro de Imágenes: {pm_img_guardado}
                                Enfoque o promoción específica actual: {enfoque_img if enfoque_img.strip() else 'Contenido visual estratégico de alto impacto según tendencias actuales del sector'}
                                {nota_cont}

                                Genera exactamente {cant_sub} prompts diferentes, creativos y detallados para generación de imágenes con IA.
                                Numéralos claramente del Prompt {ini} al Prompt {fin} y asegúrate de que cada uno explore un ángulo visual distinto pero fiel al Prompt Maestro.
                                """
                                res_img = client.models.generate_content(
                                    model="gemini-2.5-flash",
                                    contents=solicitud_img,
                                    config=types.GenerateContentConfig(
                                        system_instruction=INSTRUCCION_OCULTA_EXPERTO,
                                        temperature=0.8,
                                    ),
                                )
                                bloques_img.append(res_img.text)

                            if barra_i:
                                barra_i.empty()

                            st.session_state[f"res_only_img_{marca}"] = "\n\n---\n\n".join(bloques_img)
                            st.success(f"¡{cant_prompts_img} prompt(s) de imagen generados con éxito!")
                        except Exception as e:
                            st.error(f"Error al conectar con Gemini: {str(e)}")

        res_img_txt = st.session_state.get(f"res_only_img_{marca}")
        if res_img_txt:
            dl1, dl2 = st.columns(2)
            excel_img = _exportar_excel_individual(marca, "Prompts Imagen", "Prompts de Imagen", res_img_txt)
            dl1.download_button(
                label="📥 Descargar Prompts en Excel (.xlsx)",
                data=excel_img,
                file_name=f"Prompts_Imagen_{marca.replace(' ', '_')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
            dl2.download_button(
                label="📄 Descargar Prompts en Texto (.txt)",
                data=res_img_txt.encode("utf-8"),
                file_name=f"Prompts_Imagen_{marca.replace(' ', '_')}.txt",
                mime="text/plain",
                use_container_width=True,
            )
            with st.container(border=True):
                st.markdown("#### 🖼️ Prompts de Imagen Generados")
                st.markdown(res_img_txt)

    # =========================================================================
    # APARTADO B: SOLO COPYS + GESTOR DE LINKS GUARDADOS
    # =========================================================================
    elif st.session_state.m2_vista_activa == "copys":
        # --- BLOQUE DE LINKS GUARDADOS PARA COPYS ---
        with st.container(border=True):
            st.markdown("#### 🔗 Links guardados para tus Copys")
            st.caption("Guarda tus enlaces frecuentes (WhatsApp `wa.me`, ubicación Maps, página web, catálogo) para insertarlos automáticamente en tus copys.")

            lk1, lk2, lk3 = st.columns([1.5, 2.5, 1.0])
            link_etiqueta = lk1.text_input("Nombre del enlace:", placeholder="Ej. WhatsApp Ventas / Ubicación", key=f"lk_lbl_{marca}")
            link_url = lk2.text_input("URL o enlace:", placeholder="Ej. https://wa.me/525512345678", key=f"lk_url_{marca}")
            lk3.write("")
            lk3.write("")
            if lk3.button("➕ Guardar link", key=f"btn_add_lk_{marca}", use_container_width=True):
                if link_etiqueta.strip() and link_url.strip():
                    datos_marca["links_marca"].append({
                        "etiqueta": link_etiqueta.strip(),
                        "url": link_url.strip(),
                    })
                    _persistir_todo(db)
                    st.success("Enlace guardado.")
                    st.rerun()
                else:
                    st.warning("Escribe el nombre y la URL del enlace.")

            links_guardados = datos_marca.get("links_marca", [])
            links_activos_para_copy = []

            if links_guardados:
                for idx_l, lk in enumerate(links_guardados):
                    lc1, lc2, lc3 = st.columns([3.2, 1.6, 0.5])
                    usar_lk = lc1.checkbox(
                        f"**{lk['etiqueta']}**: `{lk['url']}`",
                        value=True,
                        key=f"chk_use_lk_{marca}_{idx_l}",
                    )
                    if usar_lk:
                        links_activos_para_copy.append(f"{lk['etiqueta']}: {lk['url']}")
                    lc2.caption("Incluir en el copy")
                    if lc3.button("🗑️", key=f"del_lk_{marca}_{idx_l}", help="Eliminar enlace"):
                        datos_marca["links_marca"].pop(idx_l)
                        _persistir_todo(db)
                        st.rerun()
            else:
                st.info("Aún no tienes links guardados para esta marca.")

        # --- GENERADOR EXCLUSIVO DE COPYS ---
        with st.container(border=True):
            st.markdown("#### ✍️ Generador de Copys")
            st.caption("Define cuántos copys necesitas, su enfoque o promoción y los enlaces seleccionados arriba se integrarán en el texto.")

            cc1, cc2, cc3 = st.columns([1.1, 2.3, 1.2])
            cant_copys = cc1.number_input(
                "¿Cuántos copys quieres?",
                min_value=1,
                max_value=100,
                value=3,
                step=1,
                key=f"num_only_copy_{marca}",
            )
            enfoque_copy = cc2.text_input(
                "Enfoque o promoción para copys (opcional):",
                placeholder="Ej. Meses sin intereses, envío gratis, agenda tu cita hoy...",
                key=f"enfoque_only_copy_{marca}",
            )
            cc3.write("")
            cc3.write("")
            if cc3.button("💡 Buscar inspiración", key=f"btn_insp_copy_{marca}", use_container_width=True):
                api_key = db.get("gemini_api_key")
                if not api_key:
                    st.warning("⚠️ Configura tu API Key de IA para buscar inspiración.")
                else:
                    with st.spinner("Buscando ganchos y promociones..."):
                        try:
                            pm_c = datos_marca.get("prompt_maestro_copy", DEFAULTS_PROMPTS_MAESTROS["copy"])
                            st.session_state[f"insp_copy_{marca}"] = _generar_inspiracion_ia(api_key, marca, "copys", pm_c)
                        except Exception as e:
                            st.error(f"Error al generar ideas: {e}")

            if f"insp_copy_{marca}" in st.session_state:
                with st.container(border=True):
                    st.markdown("**💡 Ideas de ángulos comerciales sugeridos:**")
                    st.markdown(st.session_state[f"insp_copy_{marca}"])

            if cant_copys > 15:
                st.caption("⚡ Solicitud masiva: se procesará en lotes automáticos para entregarte todos los copys sin recortes.")

            if st.button("✨ Generar Copys con Enlaces", type="primary", key=f"btn_gen_only_copy_{marca}", use_container_width=True):
                api_key = db.get("gemini_api_key")
                pm_copy_guardado = datos_marca.get("prompt_maestro_copy", "").strip()

                if not api_key:
                    st.warning("⚠️ El servicio de Inteligencia Artificial no tiene configurada la clave GEMINI_API_KEY.")
                elif not pm_copy_guardado:
                    st.warning("Primero guarda tu Prompt Maestro de Copys en 'Configura tus prompts'.")
                else:
                    with st.spinner("Redactando copys persuasivos..."):
                        try:
                            client = genai.Client(api_key=api_key)
                            tam_lote = 15
                            bloques_copy = []
                            lotes_copy = math.ceil(cant_copys / tam_lote)
                            barra_c = st.progress(0, text="Generando copys...") if lotes_copy > 1 else None

                            bloque_links_prompt = (
                                "Enlaces oficiales obligatorios a integrar dentro del llamado a la acción (CTA) de cada copy:\n"
                                + "\n".join(f"- {item}" for item in links_activos_para_copy)
                                if links_activos_para_copy
                                else "No se adjuntaron enlaces externos; usa un llamado a la acción directo."
                            )

                            for b_idx in range(lotes_copy):
                                ini = b_idx * tam_lote + 1
                                fin = min((b_idx + 1) * tam_lote, cant_copys)
                                cant_sub = fin - ini + 1

                                if barra_c:
                                    barra_c.progress(b_idx / lotes_copy, text=f"✍️ Generando Copys ({ini} al {fin} de {cant_copys})...")

                                nota_cont_c = (
                                    f"Esta es la continuación (lote {b_idx + 1} de {lotes_copy}). Usa ganchos y ángulos comerciales nuevos distintos a los anteriores."
                                    if b_idx > 0
                                    else ""
                                )

                                solicitud_copy = f"""
                                Marca: {marca}
                                Prompt Maestro de Copys: {pm_copy_guardado}
                                Enfoque o promoción específica actual: {enfoque_copy if enfoque_copy.strip() else 'Contenido estratégico general orientado a engagement y conversión'}
                                {bloque_links_prompt}
                                {nota_cont_c}

                                Genera exactamente {cant_sub} copys listos para publicar en redes sociales.
                                Numéralos claramente del Copy {ini} al Copy {fin}. Cada uno debe incluir Gancho, Cuerpo, CTA (integrando textualmente los enlaces indicados arriba si los hay) y Hashtags.
                                """
                                res_copy = client.models.generate_content(
                                    model="gemini-2.5-flash",
                                    contents=solicitud_copy,
                                    config=types.GenerateContentConfig(
                                        system_instruction=INSTRUCCION_OCULTA_EXPERTO,
                                        temperature=0.8,
                                    ),
                                )
                                bloques_copy.append(res_copy.text)

                            if barra_c:
                                barra_c.empty()

                            st.session_state[f"res_only_copy_{marca}"] = "\n\n---\n\n".join(bloques_copy)
                            st.success(f"¡{cant_copys} copy(s) generados con éxito!")
                        except Exception as e:
                            st.error(f"Error al conectar con Gemini: {str(e)}")

        res_copy_txt = st.session_state.get(f"res_only_copy_{marca}")
        if res_copy_txt:
            dl1, dl2 = st.columns(2)
            excel_copy = _exportar_excel_individual(marca, "Copys", "Copys Generados", res_copy_txt)
            dl1.download_button(
                label="📥 Descargar Copys en Excel (.xlsx)",
                data=excel_copy,
                file_name=f"Copys_{marca.replace(' ', '_')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
            dl2.download_button(
                label="📄 Descargar Copys en Texto (.txt)",
                data=res_copy_txt.encode("utf-8"),
                file_name=f"Copys_{marca.replace(' ', '_')}.txt",
                mime="text/plain",
                use_container_width=True,
            )
            with st.container(border=True):
                st.markdown("#### ✍️ Copys Generados")
                st.markdown(res_copy_txt)

    # =========================================================================
    # APARTADO C: CONVERTIDOR DE IMAGEN A PROMPT DE VIDEO
    # =========================================================================
    elif st.session_state.m2_vista_activa == "video":
        with st.container(border=True):
            st.markdown("#### 🎬 Convertidor de Imagen a Prompt de Video")
            st.caption("Sube una imagen de referencia y la IA creará el prompt técnico de animación y cámara para generadores de video (Veo, Runway, Kling, Sora).")

            imagen_video = st.file_uploader(
                "Sube la imagen base para sacar el prompt de video:",
                type=["png", "jpg", "jpeg", "webp"],
                key=f"uploader_video_{marca}",
            )

            if imagen_video is not None:
                v_col1, v_col2 = st.columns([1, 2])
                img_pil = Image.open(imagen_video)

                with v_col1:
                    st.image(img_pil, caption="Imagen de referencia", use_container_width=True)

                with v_col2:
                    indicacion_mov = st.text_input(
                        "¿Qué acción o movimiento de cámara deseas? (opcional):",
                        placeholder="Ej. Acercamiento cinematográfico lento, movimiento sutil de luz y ambiente para Reel vertical...",
                        key=f"mov_video_{marca}",
                    )
                    idioma_video = st.selectbox(
                        "Idioma del prompt de video:",
                        ["Inglés (Recomendado para Veo / Runway / Kling)", "Español"],
                        key=f"idioma_vid_{marca}",
                    )

                    if st.button("🎬 Generar Prompt de Video", type="primary", key=f"btn_gen_vid_{marca}", use_container_width=True):
                        api_key = db.get("gemini_api_key")
                        if not api_key:
                            st.warning("⚠️ El servicio de Inteligencia Artificial no tiene configurada la clave GEMINI_API_KEY.")
                        else:
                            with st.spinner("Analizando composición visual y diseñando dirección de cámara..."):
                                try:
                                    client = genai.Client(api_key=api_key)
                                    prompt_vision = f"""
                                    Analiza detalladamente esta imagen y crea un prompt maestro de 'Image-to-Video' para animarla con inteligencia artificial.
                                    Marca / Contexto: {marca}
                                    Indicaciones adicionales del usuario: {indicacion_mov if indicacion_mov else 'Movimiento natural, fluido y altamente atractivo para redes sociales.'}
                                    Idioma de salida requerido para el prompt final: {idioma_video}.

                                    Estructura tu respuesta así:
                                    1. **Prompt listo para copiar y pegar** (en un bloque limpio, describiendo sujeto, acción dinámica, movimiento de cámara, iluminación, atmósfera y calidad cinematográfica).
                                    2. **Notas de dirección** (breve explicación en español de por qué ese movimiento funciona para retener atención en los primeros 3 segundos).
                                    """
                                    res_vid = client.models.generate_content(
                                        model="gemini-2.5-flash",
                                        contents=[img_pil, prompt_vision],
                                        config=types.GenerateContentConfig(
                                            system_instruction=INSTRUCCION_OCULTA_EXPERTO,
                                            temperature=0.7,
                                        ),
                                    )
                                    st.session_state[f"res_video_{marca}"] = res_vid.text
                                except Exception as e:
                                    st.error(f"Error al procesar la imagen con Gemini: {str(e)}")

                    if f"res_video_{marca}" in st.session_state:
                        st.markdown("#### 🎥 Prompt de Video Resultante")
                        st.markdown(st.session_state[f"res_video_{marca}"])