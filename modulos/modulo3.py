import io
import os
import re
import json
import uuid
import time
import threading
from pathlib import Path
from datetime import datetime, date, timedelta
from urllib.parse import urlparse, parse_qs
import requests
import pandas as pd
import streamlit as st
from storage import (
    cargar_datos,
    guardar_datos,
    listar_todos_los_user_ids,
    obtener_carpeta_media_usuario,
)

EXTENSIONES_VIDEO = (".mp4", ".mov", ".avi", ".webm", ".mkv")
HORARIOS_DEFAULT = ["10:00", "12:00", "15:00", "18:00"]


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


def _es_url_publica(valor: str) -> bool:
    if not valor:
        return False
    return bool(re.match(r"^https?://", str(valor).strip(), re.IGNORECASE))


def _es_video(ruta_o_url: str) -> bool:
    if not ruta_o_url:
        return False
    limpio = str(ruta_o_url).split("?")[0].lower()
    return limpio.endswith(EXTENSIONES_VIDEO)


def _clave_orden_numerologico(nombre_archivo: str):
    """Ordena por numerología natural: 1.png, 2.png, 3.png ... 10.png, 11.png."""
    base = os.path.splitext(os.path.basename(str(nombre_archivo)))[0].strip()
    match_num = re.search(r"(\d+)", base)
    if match_num:
        return (0, int(match_num.group(1)), base.lower())
    return (1, 999999, base.lower())


def _extraer_numero_visible(nombre_archivo: str) -> str:
    base = os.path.splitext(os.path.basename(str(nombre_archivo)))[0].strip()
    match_num = re.search(r"(\d+)", base)
    return match_num.group(1) if match_num else "-"


def _termina_en_x(nombre_archivo: str) -> bool:
    base = os.path.splitext(os.path.basename(str(nombre_archivo)))[0].strip()
    return bool(re.search(r"[xX]$", base))


def _convertir_url_sheet_a_csv(url: str) -> str:
    if not url:
        return ""
    u = str(url).strip()
    if "export?format=csv" in u or "tqx=out:csv" in u:
        return u

    match_id = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", u)
    if not match_id:
        return u

    sheet_id = match_id.group(1)
    gid = "0"
    parsed = urlparse(u)
    qs = parse_qs(parsed.query)
    if "gid" in qs and qs["gid"]:
        gid = qs["gid"][0]
    else:
        match_gid = re.search(r"gid=([0-9]+)", u)
        if match_gid:
            gid = match_gid.group(1)

    return f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid}"


def _parsear_fecha_hora(texto_horario: str):
    if not texto_horario:
        return None
    s = str(texto_horario).strip()
    formatos = [
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%Y-%m-%dT%H:%M",
        "%Y-%m-%dT%H:%M:%S",
    ]
    for fmt in formatos:
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _publicar_en_facebook(page_id: str, access_token: str, copy_texto: str, ruta_o_url: str = "") -> dict:
    """Publica en Facebook Graph API (soporta texto, foto y video)."""
    if not page_id or not access_token:
        raise ValueError("Falta Facebook Page ID o Page Access Token.")

    es_vid = _es_video(ruta_o_url)
    url_publica = _es_url_publica(ruta_o_url)
    tiene_archivo_local = bool(ruta_o_url) and not url_publica and os.path.exists(ruta_o_url)

    if es_vid:
        endpoint = f"https://graph-video.facebook.com/v21.0/{page_id}/videos"
        payload = {"access_token": access_token, "description": copy_texto or ""}
        if tiene_archivo_local:
            with open(ruta_o_url, "rb") as f_vid:
                resp = requests.post(endpoint, data=payload, files={"source": f_vid}, timeout=120)
        elif url_publica:
            payload["file_url"] = ruta_o_url.strip()
            resp = requests.post(endpoint, data=payload, timeout=120)
        else:
            raise ValueError("No se encontró un archivo de video válido o URL pública.")
    elif url_publica or tiene_archivo_local:
        endpoint = f"https://graph.facebook.com/v21.0/{page_id}/photos"
        payload = {"access_token": access_token, "caption": copy_texto or ""}
        if tiene_archivo_local:
            with open(ruta_o_url, "rb") as f_img:
                resp = requests.post(endpoint, data=payload, files={"source": f_img}, timeout=60)
        else:
            payload["url"] = ruta_o_url.strip()
            resp = requests.post(endpoint, data=payload, timeout=60)
    else:
        endpoint = f"https://graph.facebook.com/v21.0/{page_id}/feed"
        payload = {"access_token": access_token, "message": copy_texto or ""}
        resp = requests.post(endpoint, data=payload, timeout=60)

    data = resp.json()
    if resp.status_code >= 400 or "error" in data:
        err_msg = data.get("error", {}).get("message", str(data))
        raise RuntimeError(f"Error FB API: {err_msg}")
    return data


def _publicar_en_instagram(ig_user_id: str, access_token: str, copy_texto: str, url_publica_media: str) -> dict:
    """Publica imagen o Reel en Instagram Graph API (requiere URL pública HTTPS del archivo)."""
    if not ig_user_id or not access_token:
        raise ValueError("Falta Instagram Business Account ID o Access Token.")
    if not _es_url_publica(url_publica_media):
        raise ValueError("La API oficial de Instagram requiere una URL pública HTTPS de la imagen o video.")

    es_vid = _es_video(url_publica_media)
    endpoint_media = f"https://graph.facebook.com/v21.0/{ig_user_id}/media"
    payload_create = {
        "access_token": access_token,
        "caption": copy_texto or "",
    }
    if es_vid:
        payload_create["media_type"] = "REELS"
        payload_create["video_url"] = url_publica_media.strip()
    else:
        payload_create["image_url"] = url_publica_media.strip()

    resp_c = requests.post(endpoint_media, data=payload_create, timeout=60)
    data_c = resp_c.json()
    if resp_c.status_code >= 400 or "id" not in data_c:
        err_msg = data_c.get("error", {}).get("message", str(data_c))
        raise RuntimeError(f"Error IG Contenedor: {err_msg}")

    creation_id = data_c["id"]
    endpoint_pub = f"https://graph.facebook.com/v21.0/{ig_user_id}/media_publish"
    resp_p = requests.post(
        endpoint_pub,
        data={"access_token": access_token, "creation_id": creation_id},
        timeout=60,
    )
    data_p = resp_p.json()
    if resp_p.status_code >= 400 or "error" in data_p:
        err_msg = data_p.get("error", {}).get("message", str(data_p))
        raise RuntimeError(f"Error IG Publish: {err_msg}")
    return data_p


def _ciclo_publicador_automatico():
    """Hilo en segundo plano: publica posts pendientes al llegar su fecha y hora."""
    while True:
        try:
            ahora = datetime.now()
            for uid in listar_todos_los_user_ids():
                db_disk = cargar_datos(user_id=uid)
                cal_nativo = db_disk.get("calendario_nativo", {})
                cfg_redes = db_disk.get("config_redes", {})
                hubo_cambios = False

                for marca_k, lista_posts in cal_nativo.items():
                    cred = cfg_redes.get(marca_k, {})
                    if not cred.get("auto_publicar_activo", False):
                        continue

                    page_id = cred.get("page_id_fb", "")
                    ig_id = cred.get("ig_business_id", "")
                    token_meta = cred.get("fb_access_token", "")
                    if not token_meta:
                        continue

                    for post in lista_posts:
                        estado_actual = str(post.get("ESTADO", "")).lower()
                        if estado_actual != "pendiente":
                            continue

                        redes_post = post.get("REDES", ["Facebook"])
                        dt_fb = _parsear_fecha_hora(post.get("HORARIO_FACEBOOK", ""))
                        dt_ig = _parsear_fecha_hora(post.get("HORARIO_INSTAGRAM", ""))
                        dt_ref = dt_fb or dt_ig

                        if dt_ref and ahora >= dt_ref:
                            notas = []
                            hubo_error = False

                            if "Facebook" in redes_post and page_id:
                                try:
                                    _publicar_en_facebook(
                                        page_id=page_id,
                                        access_token=token_meta,
                                        copy_texto=post.get("COPY_FACEBOOK", ""),
                                        ruta_o_url=post.get("URL_IMAGEN", ""),
                                    )
                                    notas.append("FB OK")
                                except Exception as e:
                                    hubo_error = True
                                    notas.append(f"FB Err: {e}")

                            if "Instagram" in redes_post and ig_id:
                                try:
                                    _publicar_en_instagram(
                                        ig_user_id=ig_id,
                                        access_token=token_meta,
                                        copy_texto=post.get("COPY_INSTAGRAM", "") or post.get("COPY_FACEBOOK", ""),
                                        url_publica_media=post.get("URL_IMAGEN", ""),
                                    )
                                    notas.append("IG OK")
                                except Exception as e:
                                    hubo_error = True
                                    notas.append(f"IG Err: {e}")

                            if notas:
                                post["ESTADO"] = "Error API" if hubo_error else "Publicado"
                                post["NOTA_API"] = f"{' | '.join(notas)} ({ahora.strftime('%d/%m %H:%M')})"
                                hubo_cambios = True

                if hubo_cambios:
                    guardar_datos(db_disk, user_id=uid)
        except Exception:
            pass
        time.sleep(30)


@st.cache_resource
def _arrancar_hilo_publicador():
    hilo = threading.Thread(target=_ciclo_publicador_automatico, daemon=True)
    hilo.start()
    return hilo


def _normalizar_post(item: dict, idx_fallback: int = 1) -> dict:
    archivo_orig = str(item.get("ARCHIVO_ORIGINAL", os.path.basename(str(item.get("URL_IMAGEN", ""))) or f"Post {idx_fallback}"))
    return {
        "ID": item.get("ID", uuid.uuid4().hex[:8]),
        "ORDEN_NUM": str(item.get("ORDEN_NUM", _extraer_numero_visible(archivo_orig))),
        "ARCHIVO_ORIGINAL": archivo_orig,
        "FECHA": str(item.get("FECHA", date.today().strftime("%Y-%m-%d"))),
        "TIPO": str(item.get("TIPO", "Imagen")),
        "REDES": item.get("REDES", ["Facebook", "Instagram"]),
        "COPY_FACEBOOK": str(item.get("COPY_FACEBOOK", "")),
        "HORARIO_FACEBOOK": str(item.get("HORARIO_FACEBOOK", "")),
        "COPY_INSTAGRAM": str(item.get("COPY_INSTAGRAM", "")),
        "HORARIO_INSTAGRAM": str(item.get("HORARIO_INSTAGRAM", "")),
        "URL_IMAGEN": str(item.get("URL_IMAGEN", "")),
        "ESTADO": str(item.get("ESTADO", "Pendiente")),
        "NOTA_API": str(item.get("NOTA_API", "")),
    }


def render():
    _arrancar_hilo_publicador()

    db = st.session_state.db
    marca = db["marca_activa"]
    carpeta_media = obtener_carpeta_media_usuario("media_calendario")

    st.subheader(f"📱 Parrilla de Contenidos — {marca}")

    if "calendario_nativo" not in db:
        db["calendario_nativo"] = {}
    if marca not in db["calendario_nativo"]:
        db["calendario_nativo"][marca] = []

    if "config_redes" not in db:
        db["config_redes"] = {}
    if marca not in db["config_redes"]:
        db["config_redes"][marca] = {
            "fb_activo": True,
            "page_id_fb": "",
            "ig_activo": True,
            "ig_business_id": "",
            "fb_access_token": "",
            "auto_publicar_activo": False,
        }

    posts_marca = [_normalizar_post(p, i + 1) for i, p in enumerate(db["calendario_nativo"][marca])]
    db["calendario_nativo"][marca] = posts_marca
    cred_marca = db["config_redes"][marca]

    if "m3_panel_activo" not in st.session_state:
        st.session_state.m3_panel_activo = None

    # CSS para diferenciar el 4to botón ("Importar Excel / Sheets") en tono naranja/ámbar
    st.markdown(
        """
        <style>
        div[data-testid="stHorizontalBlock"]:has(button[kind="secondary"]) > div[data-testid="column"]:nth-of-type(4) button {
            border-color: #f59e0b !important;
            color: #fbbf24 !important;
            background-color: rgba(245, 158, 11, 0.10) !important;
        }
        div[data-testid="stHorizontalBlock"]:has(button[kind="secondary"]) > div[data-testid="column"]:nth-of-type(4) button:hover {
            border-color: #fbbf24 !important;
            background-color: rgba(245, 158, 11, 0.22) !important;
            color: #ffffff !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    # =========================================================================
    # BARRA DE BOTONES PRINCIPALES (VERDE = RECOMENDADO | NARANJA = RESPALDO EXCEL)
    # =========================================================================
    p_act = st.session_state.m3_panel_activo
    b1, b2, b3, b4 = st.columns(4, gap="small")

    with b1:
        lbl_1 = "▾ 🔗 Redes Sociales" if p_act == "redes" else "🔗 Redes Sociales"
        if st.button(lbl_1, key=f"btn_m3_redes_{marca}", use_container_width=True):
            st.session_state.m3_panel_activo = None if p_act == "redes" else "redes"
            st.rerun()

    with b2:
        lbl_2 = "▾ 🔢 Carga por Numerología" if p_act == "lote" else "🔢 Carga por Numerología"
        if st.button(lbl_2, key=f"btn_m3_lote_{marca}", use_container_width=True):
            st.session_state.m3_panel_activo = None if p_act == "lote" else "lote"
            st.rerun()

    with b3:
        lbl_3 = "▾ ✍️ Post Individual" if p_act == "individual" else "✍️ Post Individual"
        if st.button(lbl_3, key=f"btn_m3_ind_{marca}", use_container_width=True):
            st.session_state.m3_panel_activo = None if p_act == "individual" else "individual"
            st.rerun()

    with b4:
        lbl_4 = "▾ 📊 Importar Excel / Sheets" if p_act == "sheets" else "📊 Importar Excel / Sheets"
        if st.button(lbl_4, key=f"btn_m3_sh_{marca}", use_container_width=True, help="Opción alternativa / respaldo externo"):
            st.session_state.m3_panel_activo = None if p_act == "sheets" else "sheets"
            st.rerun()

    st.caption("🟢 **Flujo recomendado (Sincronización directa):** Conecta tus redes y usa Carga por Numerología o Post Individual. &nbsp;|&nbsp; 🟠 **Alternativa externa:** Importar Excel / Sheets.")

    # =========================================================================
    # PANEL 1: INTEGRACIONES DE REDES SOCIALES (CON ENLACES DIRECTOS PARA OBTENER IDs/TOKENS)
    # =========================================================================
    if st.session_state.m3_panel_activo == "redes":
        with st.container(border=True):
            st.markdown("#### 🌐 Integraciones de Redes Sociales y Plataformas")
            st.caption("Conecta las cuentas oficiales de esta marca para publicación directa o programada.")

            # Tarjetas visuales de plataformas
            r_c1, r_c2, r_c3, r_c4, r_c5 = st.columns(5, gap="small")
            with r_c1:
                with st.container(border=True):
                    st.markdown("#### 📘 Facebook")
                    fb_ok = bool(cred_marca.get("page_id_fb") and cred_marca.get("fb_access_token"))
                    st.caption("🟢 Conectado" if fb_ok else "🟡 Listo para configurar")
            with r_c2:
                with st.container(border=True):
                    st.markdown("#### 📸 Instagram")
                    ig_ok = bool(cred_marca.get("ig_business_id") and cred_marca.get("fb_access_token"))
                    st.caption("🟢 Conectado" if ig_ok else "🟡 Listo para configurar")
            with r_c3:
                with st.container(border=True):
                    st.markdown("#### 🎵 TikTok")
                    st.caption("🚧 **Próximamente**")
                    st.link_button("🔑 Portal TikTok", "https://developers.tiktok.com/", use_container_width=True)
            with r_c4:
                with st.container(border=True):
                    st.markdown("#### ▶️ YouTube")
                    st.caption("🚧 **Próximamente**")
                    st.link_button("🔑 Google Cloud", "https://console.cloud.google.com/apis/library/youtube.googleapis.com", use_container_width=True)
            with r_c5:
                with st.container(border=True):
                    st.markdown("#### 🎯 Google Ads")
                    st.caption("🚧 **Próximamente**")
                    st.link_button("🔑 API Center", "https://ads.google.com/aw/apicenter", use_container_width=True)

            st.markdown("---")
            st.markdown("##### ⚙️ Configuración Meta Business Suite (Facebook & Instagram)")

            # Botones directos para sacar Page ID, Instagram ID y Access Token
            lk_c1, lk_c2, lk_c3 = st.columns(3, gap="small")
            with lk_c1:
                st.link_button(
                    "📘 Sacar Facebook Page ID ↗",
                    "https://www.facebook.com/pages/?category=your_pages",
                    use_container_width=True,
                    help="Entra a tu Página > Información > Transparencia de la página para copiar el Identificador de la página.",
                )
            with lk_c2:
                st.link_button(
                    "📸 Sacar Instagram Business ID ↗",
                    "https://business.facebook.com/settings/instagram-accounts",
                    use_container_width=True,
                    help="En Meta Business Suite > Cuentas de Instagram, copia el ID numérico que aparece debajo del nombre de tu cuenta.",
                )
            with lk_c3:
                st.link_button(
                    "🔑 Generar Meta Access Token ↗",
                    "https://developers.facebook.com/tools/explorer/",
                    use_container_width=True,
                    help="En Graph API Explorer selecciona tu App, marca permisos pages_manage_posts e instagram_content_publish y haz clic en Generate Access Token.",
                )

            with st.expander("📖 Guía rápida: ¿Cómo copiar cada dato en 30 segundos?", expanded=False):
                st.markdown(
                    """
                    1. **Facebook Page ID:** Abre tu página de Facebook → ve a **Información** → **Transparencia de la página** → copia el número de **Identificador de la página** (ej. `103719365811152`).
                    2. **Instagram Business ID:** Abre **Meta Business Suite → Configuración → Cuentas de Instagram** (o consulta `me/accounts?fields=instagram_business_account` en Graph API Explorer) y copia el ID numérico (ej. `17841457221702933`).
                    3. **Meta Graph Access Token:** Entra al enlace **Generar Meta Access Token**, elige tu aplicación de Meta, activa los permisos `pages_manage_posts`, `pages_read_engagement`, `instagram_basic` e `instagram_content_publish`, haz clic en **Generate Access Token** y pégalo abajo.
                    """
                )

            mc1, mc2, mc3 = st.columns([1.4, 1.4, 1.8])
            pid_in = mc1.text_input("📘 Facebook Page ID:", value=cred_marca.get("page_id_fb", ""), placeholder="Ej. 103719365811152", key=f"m3_fb_id_{marca}")
            igid_in = mc2.text_input("📸 Instagram Business ID:", value=cred_marca.get("ig_business_id", ""), placeholder="Ej. 17841457221702933", key=f"m3_ig_id_{marca}")
            tok_in = mc3.text_input("🔑 Meta Graph Access Token:", value=cred_marca.get("fb_access_token", ""), type="password", key=f"m3_tok_{marca}")

            auto_in = st.checkbox(
                "⚡ Activar publicador automático en segundo plano (publica al cumplirse fecha y hora)",
                value=bool(cred_marca.get("auto_publicar_activo", False)),
                key=f"m3_auto_{marca}",
            )

            if st.button("💾 Guardar Integraciones de Redes", type="primary", key=f"m3_save_redes_{marca}", use_container_width=True):
                cred_marca["page_id_fb"] = pid_in.strip()
                cred_marca["ig_business_id"] = igid_in.strip()
                cred_marca["fb_access_token"] = tok_in.strip()
                cred_marca["auto_publicar_activo"] = auto_in
                _persistir_todo(db)
                st.session_state.m3_panel_activo = None
                st.success("Integraciones guardadas correctamente.")
                st.rerun()

    # =========================================================================
    # PANEL 2: CARGA MASIVA POR NUMEROLOGÍA (1, 2, 3, 4, 5...) + CADENCIA DE DÍAS
    # =========================================================================
    if st.session_state.m3_panel_activo == "lote":
        with st.container(border=True):
            st.markdown("#### 🔢 Carga Masiva Ordenada por Numerología (`1, 2, 3, 4...`)")
            st.caption(
                "Sube tus imágenes o videos nombrados con números (`1.png`, `2.png`, `3.png`...). "
                "La app los detectará en orden numérico exacto y calculará automáticamente todas las fechas y horarios."
            )

            archivos_subidos = st.file_uploader(
                "Selecciona tus imágenes o videos numerados:",
                type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "avi", "webm"],
                accept_multiple_files=True,
                key=f"up_num_cal_{marca}",
            )

            if archivos_subidos:
                ordenados_preview = sorted(archivos_subidos, key=lambda f: _clave_orden_numerologico(f.name))
                nombres_detectados = [f"#{_extraer_numero_visible(f.name)} ({f.name})" for f in ordenados_preview]
                st.info(f"**Orden numerológico detectado ({len(ordenados_preview)} archivos):** " + " → ".join(nombres_detectados[:12]) + (" ..." if len(nombres_detectados) > 12 else ""))

            st.markdown("##### ⏱️ Reglas de Programación Automática")
            cfg1, cfg2, cfg3, cfg4 = st.columns([1.3, 1.5, 1.3, 1.3])
            fecha_inicio_lote = cfg1.date_input(
                "Fecha de la publicación #1:",
                value=date.today() + timedelta(days=1),
                key=f"m3_f_ini_{marca}",
            )

            opciones_frecuencia = {
                "Días consecutivos (cada 1 día)": 1,
                "Cada 2 días": 2,
                "Cada 3 días": 3,
                "Cada 5 días": 5,
                "Cada 7 días (Semanal)": 7,
                "Cada 10 días": 10,
                "Personalizado (elegir días)": 0,
            }
            freq_sel = cfg2.selectbox("Frecuencia de publicación:", list(opciones_frecuencia.keys()), key=f"m3_freq_{marca}")
            if opciones_frecuencia[freq_sel] == 0:
                salto_dias = cfg2.number_input("Cada cuántos días publicar:", min_value=1, max_value=60, value=4, step=1, key=f"m3_salto_custom_{marca}")
            else:
                salto_dias = opciones_frecuencia[freq_sel]

            modo_horario = cfg3.selectbox(
                "Asignación de hora:",
                ["Rotar horarios (10:00, 12:00, 15:00, 18:00)", "Hora fija para todos"],
                key=f"m3_modo_hor_{marca}",
            )
            hora_fija_val = cfg4.time_input("Hora fija:", value=datetime.strptime("12:00", "%H:%M").time(), key=f"m3_hor_fija_{marca}")

            redes_lote = st.multiselect(
                "Redes sociales donde publicar:",
                ["Facebook", "Instagram"],
                default=["Facebook", "Instagram"],
                key=f"m3_redes_lote_{marca}",
            )

            st.markdown("##### ✍️ Copys para rotar automáticamente (Opcional)")
            st.caption("Puedes escribir un solo copy o varios copys separados por una línea con `---` para que se vayan alternando entre cada publicación.")
            cp1, cp2 = st.columns(2)
            copys_rotar_txt = cp1.text_area(
                "Lista de Copys (se asignan en orden 1, 2, 3...):",
                height=115,
                placeholder="Copy para publicación 1...\n---\nCopy para publicación 2...\n---\nCopy para publicación 3...",
                key=f"m3_copys_rotar_{marca}",
            )
            copy_especial_x = cp2.text_area(
                "Copy especial si el archivo termina en 'X' (Ej. 2x.png) — Opcional:",
                height=115,
                placeholder="Si subes un archivo terminado en X (ej. 5x.png), usará este copy exclusivo...",
                key=f"m3_copy_x_{marca}",
            )

            if st.button("🚀 Generar Parrilla Numerológica", type="primary", key=f"btn_gen_num_{marca}", use_container_width=True):
                if not archivos_subidos:
                    st.warning("Sube al menos una imagen o video primero.")
                elif not redes_lote:
                    st.warning("Selecciona al menos una red social (Facebook o Instagram).")
                else:
                    archivos_ordenados = sorted(archivos_subidos, key=lambda f: _clave_orden_numerologico(f.name))
                    lista_copys_base = [c.strip() for c in copys_rotar_txt.split("---") if c.strip()] if copys_rotar_txt.strip() else [""]

                    idx_copy_normal = 0
                    for idx_f, f_up in enumerate(archivos_ordenados):
                        fecha_post = fecha_inicio_lote + timedelta(days=idx_f * int(salto_dias))
                        if modo_horario.startswith("Rotar"):
                            hora_str = HORARIOS_DEFAULT[idx_f % len(HORARIOS_DEFAULT)]
                        else:
                            hora_str = hora_fija_val.strftime("%H:%M")

                        fecha_hora_completa = f"{fecha_post.strftime('%Y-%m-%d')} {hora_str}"

                        nombre_seguro = f"{uuid.uuid4().hex[:6]}_{f_up.name}"
                        ruta_guardada = os.path.join(carpeta_media, nombre_seguro)
                        with open(ruta_guardada, "wb") as out_f:
                            out_f.write(f_up.getbuffer())

                        if _termina_en_x(f_up.name) and copy_especial_x.strip():
                            copy_asignado = copy_especial_x.strip()
                        else:
                            copy_asignado = lista_copys_base[idx_copy_normal % len(lista_copys_base)]
                            idx_copy_normal += 1

                        tipo_m = "Video / Reel" if _es_video(ruta_guardada) else "Imagen"
                        posts_marca.append(_normalizar_post({
                            "ORDEN_NUM": _extraer_numero_visible(f_up.name),
                            "ARCHIVO_ORIGINAL": f_up.name,
                            "FECHA": fecha_post.strftime("%Y-%m-%d"),
                            "TIPO": tipo_m,
                            "REDES": redes_lote,
                            "COPY_FACEBOOK": copy_asignado if "Facebook" in redes_lote else "",
                            "HORARIO_FACEBOOK": fecha_hora_completa if "Facebook" in redes_lote else "",
                            "COPY_INSTAGRAM": copy_asignado if "Instagram" in redes_lote else "",
                            "HORARIO_INSTAGRAM": fecha_hora_completa if "Instagram" in redes_lote else "",
                            "URL_IMAGEN": ruta_guardada,
                            "ESTADO": "Pendiente",
                        }))

                    db["calendario_nativo"][marca] = posts_marca
                    _persistir_todo(db)
                    st.session_state.m3_panel_activo = None
                    st.success(f"✅ ¡{len(archivos_ordenados)} publicaciones generadas en orden numerológico (cada {salto_dias} día(s))!")
                    st.rerun()

    # =========================================================================
    # PANEL 3: NUEVA PUBLICACIÓN INDIVIDUAL
    # =========================================================================
    if st.session_state.m3_panel_activo == "individual":
        with st.container(border=True):
            st.markdown("#### ✍️ Nueva Publicación Individual")
            n_c1, n_c2, n_c3 = st.columns(3)
            fecha_n = n_c1.date_input("Fecha de publicación:", value=date.today(), key=f"fec_n_{marca}")
            tipo_n = n_c2.selectbox("Formato:", ["Imagen", "Video / Reel", "Carrusel / Texto"], key=f"tipo_n_{marca}")
            redes_n = n_c3.multiselect("Redes:", ["Facebook", "Instagram"], default=["Facebook", "Instagram"], key=f"red_n_{marca}")

            h_c1, h_c2 = st.columns(2)
            hor_fb_n = h_c1.text_input("Horario Facebook (YYYY-MM-DD HH:MM):", value=f"{fecha_n.strftime('%Y-%m-%d')} 12:00", key=f"hfb_n_{marca}")
            hor_ig_n = h_c2.text_input("Horario Instagram (YYYY-MM-DD HH:MM):", value=f"{fecha_n.strftime('%Y-%m-%d')} 12:30", key=f"hig_n_{marca}")

            cp_c1, cp_c2 = st.columns(2)
            copy_fb_n = cp_c1.text_area("Copy Facebook:", height=100, key=f"cfb_n_{marca}")
            copy_ig_n = cp_c2.text_area("Copy Instagram:", height=100, key=f"cig_n_{marca}")

            m_c1, m_c2 = st.columns(2)
            url_img_n = m_c1.text_input("URL pública de imagen o video (necesaria para Instagram API):", key=f"url_n_{marca}")
            archivo_n = m_c2.file_uploader("O subir archivo local:", type=["png", "jpg", "jpeg", "webp", "mp4", "mov", "webm"], key=f"file_n_{marca}")

            if st.button("💾 Guardar Publicación", type="primary", key=f"btn_save_post_{marca}", use_container_width=True):
                media_final = url_img_n.strip()
                nombre_orig = "Post Manual"
                if archivo_n is not None:
                    nombre_orig = archivo_n.name
                    nombre_s = f"{uuid.uuid4().hex[:6]}_{archivo_n.name}"
                    ruta_s = os.path.join(carpeta_media, nombre_s)
                    with open(ruta_s, "wb") as f_out:
                        f_out.write(archivo_n.getbuffer())
                    media_final = ruta_s

                posts_marca.append(_normalizar_post({
                    "ORDEN_NUM": _extraer_numero_visible(nombre_orig),
                    "ARCHIVO_ORIGINAL": nombre_orig,
                    "FECHA": fecha_n.strftime("%Y-%m-%d"),
                    "TIPO": tipo_n,
                    "REDES": redes_n or ["Facebook"],
                    "COPY_FACEBOOK": copy_fb_n,
                    "HORARIO_FACEBOOK": hor_fb_n,
                    "COPY_INSTAGRAM": copy_ig_n,
                    "HORARIO_INSTAGRAM": hor_ig_n,
                    "URL_IMAGEN": media_final,
                    "ESTADO": "Pendiente",
                }))
                db["calendario_nativo"][marca] = posts_marca
                _persistir_todo(db)
                st.session_state.m3_panel_activo = None
                st.success("Publicación agregada a la parrilla.")
                st.rerun()

    # =========================================================================
    # PANEL 4: IMPORTAR DESDE EXCEL / GOOGLE SHEETS (ALTERNATIVA NARANJA)
    # =========================================================================
    if st.session_state.m3_panel_activo == "sheets":
        with st.container(border=True):
            st.markdown("#### 📊 Importar Parrilla desde Excel (.xlsx) o Google Sheets")
            st.warning("Opción alternativa: Úsala si un cliente o colaborador externo ya tiene su parrilla armada en hoja de cálculo. Para máxima velocidad y control, se recomienda el flujo directo en verde.")

            s_col1, s_col2 = st.columns(2)
            with s_col1:
                archivo_tabla = st.file_uploader("Subir archivo Excel (.xlsx) o CSV:", type=["xlsx", "csv"], key=f"up_tabla_cal_{marca}")
                if archivo_tabla is not None and st.button("📥 Importar Archivo", key=f"btn_imp_tabla_{marca}", use_container_width=True):
                    try:
                        df_imp = pd.read_csv(archivo_tabla) if archivo_tabla.name.lower().endswith(".csv") else pd.read_excel(archivo_tabla)
                        agregados = 0
                        for idx_r, row in df_imp.iterrows():
                            copy_fb = str(row.get("COPY_FACEBOOK", row.get("Copy", "")) or "")
                            copy_ig = str(row.get("COPY_INSTAGRAM", copy_fb) or "")
                            url_img = str(row.get("URL_IMAGEN", row.get("Imagen", "")) or "")
                            if copy_fb.strip() or copy_ig.strip() or url_img.strip():
                                posts_marca.append(_normalizar_post({
                                    "ORDEN_NUM": str(idx_r + 1),
                                    "ARCHIVO_ORIGINAL": os.path.basename(url_img) if url_img else f"Fila {idx_r + 1}",
                                    "FECHA": str(row.get("FECHA", date.today().strftime("%Y-%m-%d"))),
                                    "TIPO": str(row.get("TIPO", "Video / Reel" if _es_video(url_img) else "Imagen")),
                                    "REDES": ["Facebook", "Instagram"],
                                    "COPY_FACEBOOK": copy_fb,
                                    "HORARIO_FACEBOOK": str(row.get("HORARIO_FACEBOOK", "")),
                                    "COPY_INSTAGRAM": copy_ig,
                                    "HORARIO_INSTAGRAM": str(row.get("HORARIO_INSTAGRAM", "")),
                                    "URL_IMAGEN": url_img,
                                    "ESTADO": str(row.get("ESTADO", "Pendiente")),
                                }))
                                agregados += 1
                        db["calendario_nativo"][marca] = posts_marca
                        _persistir_todo(db)
                        st.session_state.m3_panel_activo = None
                        st.success(f"Se importaron {agregados} publicaciones.")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Error al importar archivo: {e}")

            with s_col2:
                url_gsheet = st.text_input("O pega el enlace de Google Sheets (compartido como lector):", placeholder="https://docs.google.com/spreadsheets/d/...", key=f"gsheet_url_{marca}")
                if st.button("🔄 Sincronizar Google Sheet", key=f"btn_sync_gs_{marca}", use_container_width=True):
                    if url_gsheet.strip():
                        try:
                            csv_url = _convertir_url_sheet_a_csv(url_gsheet)
                            df_gs = pd.read_csv(csv_url)
                            agregados = 0
                            for idx_r, row in df_gs.iterrows():
                                copy_fb = str(row.get("COPY_FACEBOOK", "") or "")
                                copy_ig = str(row.get("COPY_INSTAGRAM", copy_fb) or "")
                                url_img = str(row.get("URL_IMAGEN", "") or "")
                                if copy_fb.strip() or url_img.strip():
                                    posts_marca.append(_normalizar_post({
                                        "ORDEN_NUM": str(idx_r + 1),
                                        "ARCHIVO_ORIGINAL": f"Sheet #{idx_r + 1}",
                                        "FECHA": str(row.get("FECHA", date.today().strftime("%Y-%m-%d"))),
                                        "TIPO": "Video / Reel" if _es_video(url_img) else "Imagen",
                                        "REDES": ["Facebook", "Instagram"],
                                        "COPY_FACEBOOK": copy_fb,
                                        "HORARIO_FACEBOOK": str(row.get("HORARIO_FACEBOOK", "")),
                                        "COPY_INSTAGRAM": copy_ig,
                                        "HORARIO_INSTAGRAM": str(row.get("HORARIO_INSTAGRAM", "")),
                                        "URL_IMAGEN": url_img,
                                        "ESTADO": str(row.get("ESTADO", "Pendiente")),
                                    }))
                                    agregados += 1
                            db["calendario_nativo"][marca] = posts_marca
                            _persistir_todo(db)
                            st.session_state.m3_panel_activo = None
                            st.success(f"Sincronizadas {agregados} filas desde Google Sheets.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"No se pudo leer el Google Sheet: {e}")

    # =========================================================================
    # TABLERO PRINCIPAL: RESUMEN + TABLA DE PENDIENTES / PUBLICADOS
    # =========================================================================
    st.markdown("---")
    st.markdown("### 📋 Parrilla de Contenidos")

    if not posts_marca:
        st.info("Aún no hay publicaciones programadas. Usa **🔢 Carga por Numerología** para subir tus imágenes (`1, 2, 3...`) y generar tu calendario automático.")
        return

    total_posts = len(posts_marca)
    pendientes_cnt = sum(1 for p in posts_marca if str(p.get("ESTADO", "")).lower() == "pendiente")
    publicados_cnt = sum(1 for p in posts_marca if str(p.get("ESTADO", "")).lower() == "publicado")
    errores_cnt = sum(1 for p in posts_marca if "error" in str(p.get("ESTADO", "")).lower())

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total en Parrilla", total_posts)
    m2.metric("⏳ Pendientes", pendientes_cnt)
    m3.metric("✅ Publicados", publicados_cnt)
    m4.metric("⚠️ Con Error", errores_cnt)

    filtro_est = st.radio(
        "Filtrar tabla por estado:",
        ["Todos", "Pendiente", "Publicado", "Borrador", "Error API"],
        horizontal=True,
        key=f"filtro_est_m3_{marca}",
    )

    posts_filtrados = [
        p for p in posts_marca
        if filtro_est == "Todos" or str(p.get("ESTADO", "")).lower() == filtro_est.lower()
    ]

    filas_tabla = []
    for p in posts_filtrados:
        est = p.get("ESTADO", "Pendiente")
        est_badge = "✅ Publicado" if est == "Publicado" else ("⏳ Pendiente" if est == "Pendiente" else ("❌ Error API" if est == "Error API" else est))
        filas_tabla.append({
            "#": p.get("ORDEN_NUM", "-"),
            "Archivo": p.get("ARCHIVO_ORIGINAL", ""),
            "Formato": p.get("TIPO", "Imagen"),
            "Redes": ", ".join(p.get("REDES", [])),
            "Horario FB": p.get("HORARIO_FACEBOOK", ""),
            "Horario IG": p.get("HORARIO_INSTAGRAM", ""),
            "Estado": est_badge,
            "Copy": (p.get("COPY_FACEBOOK") or p.get("COPY_INSTAGRAM") or "")[:90],
        })

    st.dataframe(pd.DataFrame(filas_tabla), use_container_width=True, hide_index=True)

    ex1, ex2 = st.columns([2, 1])
    buf_xl = io.BytesIO()
    with pd.ExcelWriter(buf_xl, engine="openpyxl") as writer:
        pd.DataFrame(posts_marca).to_excel(writer, index=False, sheet_name="Parrilla")
    buf_xl.seek(0)
    ex1.download_button(
        "📥 Descargar Parrilla Completa en Excel (.xlsx)",
        data=buf_xl.getvalue(),
        file_name=f"Parrilla_Contenidos_{marca.replace(' ', '_')}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
    )
    if ex2.button("🧹 Vaciar Parrilla de esta Marca", key=f"clear_all_m3_{marca}", use_container_width=True):
        db["calendario_nativo"][marca] = []
        _persistir_todo(db)
        st.rerun()

    st.markdown("#### 🎯 Vista Detallada y Publicación Directa")
    for idx, post in enumerate(posts_filtrados):
        with st.container(border=True):
            c_prev, c_info, c_acc = st.columns([1.3, 3.2, 1.9])

            with c_prev:
                media_ref = post.get("URL_IMAGEN", "")
                if media_ref and _es_video(media_ref):
                    if _es_url_publica(media_ref) or os.path.exists(media_ref):
                        st.video(media_ref)
                elif media_ref and (_es_url_publica(media_ref) or os.path.exists(media_ref)):
                    st.image(media_ref, use_container_width=True)
                else:
                    st.caption("Sin multimedia")

            with c_info:
                num_lbl = f"#{post.get('ORDEN_NUM')} • " if post.get("ORDEN_NUM") != "-" else ""
                st.markdown(f"**{num_lbl}{post.get('ARCHIVO_ORIGINAL', '')}** &nbsp;|&nbsp; `{post['TIPO']}` &nbsp;|&nbsp; **{post['ESTADO']}**")
                st.caption(f"📅 FB: `{post['HORARIO_FACEBOOK']}`  •  IG: `{post['HORARIO_INSTAGRAM']}`")
                st.write(post.get("COPY_FACEBOOK") or post.get("COPY_INSTAGRAM") or "(Sin copy asignado)")
                if post.get("NOTA_API"):
                    st.caption(f"ℹ️ {post['NOTA_API']}")

            with c_acc:
                if st.button("📘 Publicar FB Ahora", key=f"pub_fb_{marca}_{post['ID']}", use_container_width=True):
                    try:
                        res_fb = _publicar_en_facebook(
                            page_id=cred_marca.get("page_id_fb", ""),
                            access_token=cred_marca.get("fb_access_token", ""),
                            copy_texto=post.get("COPY_FACEBOOK", "") or post.get("COPY_INSTAGRAM", ""),
                            ruta_o_url=post.get("URL_IMAGEN", ""),
                        )
                        post["ESTADO"] = "Publicado"
                        post["NOTA_API"] = f"FB ID: {res_fb.get('id', res_fb.get('post_id', 'OK'))}"
                        _persistir_todo(db)
                        st.success("Publicado en Facebook.")
                        st.rerun()
                    except Exception as e:
                        post["ESTADO"] = "Error API"
                        post["NOTA_API"] = str(e)
                        _persistir_todo(db)
                        st.error(str(e))

                if st.button("📸 Publicar IG Ahora", key=f"pub_ig_{marca}_{post['ID']}", use_container_width=True):
                    try:
                        res_ig = _publicar_en_instagram(
                            ig_user_id=cred_marca.get("ig_business_id", ""),
                            access_token=cred_marca.get("fb_access_token", ""),
                            copy_texto=post.get("COPY_INSTAGRAM", "") or post.get("COPY_FACEBOOK", ""),
                            url_publica_media=post.get("URL_IMAGEN", ""),
                        )
                        post["ESTADO"] = "Publicado"
                        post["NOTA_API"] = f"IG ID: {res_ig.get('id', 'OK')}"
                        _persistir_todo(db)
                        st.success("Publicado en Instagram.")
                        st.rerun()
                    except Exception as e:
                        post["ESTADO"] = "Error API"
                        post["NOTA_API"] = str(e)
                        _persistir_todo(db)
                        st.error(str(e))

                opciones_st = ["Pendiente", "Publicado", "Borrador", "Error API"]
                idx_st = opciones_st.index(post["ESTADO"]) if post["ESTADO"] in opciones_st else 0
                nuevo_est = st.selectbox(
                    "Estado:",
                    opciones_st,
                    index=idx_st,
                    key=f"sel_est_{marca}_{post['ID']}",
                    label_visibility="collapsed",
                )
                if nuevo_est != post["ESTADO"]:
                    post["ESTADO"] = nuevo_est
                    _persistir_todo(db)
                    st.rerun()

                if st.button("🗑️ Eliminar", key=f"del_post_{marca}_{post['ID']}", use_container_width=True):
                    db["calendario_nativo"][marca] = [x for x in db["calendario_nativo"][marca] if x["ID"] != post["ID"]]
                    _persistir_todo(db)
                    st.rerun()