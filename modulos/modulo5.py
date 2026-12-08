# modulos/modulo5.py
import calendar
import io
import json
import os
import re
import urllib.parse
from datetime import datetime, date, timedelta
import pandas as pd
import requests
import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
    PLOTLY_INSTALLED = True
except ImportError:
    PLOTLY_INSTALLED = False

from google import genai
from storage import guardar_datos

META_API_VERSION = "v21.0"

MESES_ES_MAP = {
    "enero": 1, "febrero": 2, "marzo": 3, "abril": 4,
    "mayo": 5, "junio": 6, "julio": 7, "agosto": 8,
    "septiembre": 9, "octubre": 10, "noviembre": 11, "diciembre": 12,
}

ORDEN_MESES_ANIO = [
    "ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO",
    "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE",
]

# Esquema canónico interno + sinónimos para cualquier Excel/CSV/Sheet desordenado
ESQUEMA_ESTANDAR = {
    "FECHA": ["fecha", "date", "dia", "day", "inicio del informe", "date start", "datestart", "mes"],
    "CAMPANA": ["campana", "campaign", "campaign name", "nombre de la campana", "nombre campana"],
    "CONJUNTO": ["conjunto", "ad set", "adset", "nombre del conjunto", "grupo de anuncios"],
    "ANUNCIO": ["anuncio", "ad", "ad name", "nombre del anuncio", "creativo", "contenido", "publicacion"],
    "GASTO": ["gasto", "importe gastado", "spend", "inversion", "costo", "amount spent", "presupuesto gastado"],
    "IMPRESIONES": ["impresiones", "impressions", "imp"],
    "ALCANCE": ["alcance", "reach", "personas alcanzadas"],
    "RESULTADOS": ["resultados", "results", "leads", "mensajes", "whatsapp", "conversiones", "interacciones"],
    "CITAS": ["citas", "citas asistidas", "asistidos", "agendados", "citas agendadas"],
    "VENTAS": ["ventas", "ventas concretadas", "vendidos", "cierres", "ventas cerradas"],
    "ASESOR": ["asesor", "vendedor", "ejecutivo", "closer", "agente"],
}

ETIQUETAS_CAMPOS_STD = {
    "FECHA": "📅 Fecha o Mes",
    "CAMPANA": "📣 Campaña",
    "CONJUNTO": "📂 Conjunto de Anuncios",
    "ANUNCIO": "🖼️ Anuncio / Contenido",
    "GASTO": "💸 Gasto / Inversión ($)",
    "IMPRESIONES": "👁️ Impresiones",
    "ALCANCE": "🌐 Alcance",
    "RESULTADOS": "💬 Resultados / Leads",
    "CITAS": "🤝 Citas Asistidas (Opcional)",
    "VENTAS": "🏆 Ventas Concretadas (Opcional)",
    "ASESOR": "👤 Asesor / Vendedor (Opcional)",
}


def _obtener_api_key(db):
    key_env = os.getenv("GEMINI_API_KEY", "").strip()
    if key_env:
        return key_env
    try:
        key_sec = str(st.secrets.get("GEMINI_API_KEY", "")).strip()
        if key_sec:
            return key_sec
    except Exception:
        pass
    return str(db.get("gemini_api_key", "")).strip()


def _normalizar_texto(texto):
    if pd.isna(texto):
        return ""
    return re.sub(r"[^a-z0-9]", "", str(texto).lower())


def _mes_key_a_etiqueta(mes_key):
    if not mes_key or "-" not in str(mes_key):
        return str(mes_key).upper()
    partes = str(mes_key).split("-")
    anio = partes[0]
    try:
        idx = int(partes[1]) - 1
        if 0 <= idx < 12:
            return f"{ORDEN_MESES_ANIO[idx]} {anio}"
    except Exception:
        pass
    return str(mes_key).upper()


def _clave_orden_mes(etiqueta_mes):
    txt = str(etiqueta_mes).upper().strip()
    match_anio = re.search(r"(20\d{2})", txt)
    anio = int(match_anio.group(1)) if match_anio else 2026
    mes_num = 99
    for idx, m_nom in enumerate(ORDEN_MESES_ANIO, 1):
        if m_nom in txt:
            mes_num = idx
            break
    return (anio, mes_num, txt)


def _limpiar_numero(valor):
    if valor is None or pd.isna(valor):
        return 0.0
    if isinstance(valor, (int, float)):
        return float(valor)
    s = str(valor).strip()
    if not s or s.lower() in ("none", "nan", "sin url", "-"):
        return 0.0
    limpio = re.sub(r"[^0-9.,-]", "", s)
    if not limpio:
        return 0.0

    # Normalizar formatos europeos/Latam con coma decimal (ej. 1.500,50 o 1500,50)
    if "," in limpio and "." in limpio:
        if limpio.rfind(",") > limpio.rfind("."):
            limpio = limpio.replace(".", "").replace(",", ".")
        else:
            limpio = limpio.replace(",", "")
    elif "," in limpio:
        partes_coma = limpio.split(",")
        if len(partes_coma) == 2 and len(partes_coma[1]) in (1, 2):
            limpio = limpio.replace(",", ".")
        else:
            limpio = limpio.replace(",", "")

    try:
        return float(limpio)
    except ValueError:
        return 0.0


def _normalizar_fecha_a_iso(val_fecha, fallback_iso):
    if val_fecha is None or pd.isna(val_fecha):
        return fallback_iso
    s = str(val_fecha).strip()
    if not s:
        return fallback_iso
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        return s[:10]
    if re.match(r"^\d{4}-\d{2}$", s):
        return f"{s}-01"
    s_up = s.upper()
    m_anio = re.search(r"(20\d{2})", s_up)
    anio = m_anio.group(1) if m_anio else fallback_iso[:4]
    for idx, m_nom in enumerate(ORDEN_MESES_ANIO, 1):
        if m_nom in s_up:
            return f"{anio}-{idx:02d}-01"
    try:
        dt_parsed = pd.to_datetime(s, dayfirst=True, errors="coerce")
        if pd.notna(dt_parsed):
            return dt_parsed.strftime("%Y-%m-%d")
    except Exception:
        pass
    return fallback_iso


# =============================================================================
# ESTANDARIZADOR UNIVERSAL DE EXCEL / CSV / SHEETS DESORDENADOS
# =============================================================================
def _generar_plantilla_excel_bytes():
    df_ejemplo = pd.DataFrame([
        {
            "Fecha": date.today().strftime("%Y-%m-%d"),
            "Campana": "Campana Mensajes WhatsApp",
            "Conjunto": "Segmento Local",
            "Anuncio": "Video Promocional 1",
            "Gasto": 1500.00,
            "Impresiones": 28500,
            "Alcance": 19200,
            "Resultados": 64,
            "Citas": 18,
            "Ventas": 6,
            "Asesor": "Asesor 1",
        },
        {
            "Fecha": date.today().strftime("%Y-%m-%d"),
            "Campana": "Campana Mensajes WhatsApp",
            "Conjunto": "Segmento Intereses",
            "Anuncio": "Carrusel Oferta",
            "Gasto": 1100.00,
            "Impresiones": 21000,
            "Alcance": 14800,
            "Resultados": 45,
            "Citas": 12,
            "Ventas": 4,
            "Asesor": "Asesor 2",
        },
    ])
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df_ejemplo.to_excel(writer, index=False, sheet_name="Resultados")
    return buf.getvalue()


def _detectar_mapeo_columnas(df_crudo, mapeo_guardado=None):
    mapeo_auto = {}
    cols_excel = [str(c) for c in df_crudo.columns]
    mapeo_guardado = mapeo_guardado or {}

    for col_std, sinonimos in ESQUEMA_ESTANDAR.items():
        col_prev = mapeo_guardado.get(col_std)
        if col_prev and col_prev in cols_excel:
            mapeo_auto[col_std] = col_prev
            continue

        encontrada = "(Ninguna)"
        for col_real in cols_excel:
            col_norm = re.sub(r"[^a-z0-9 ]", " ", str(col_real).lower()).strip()
            col_norm = re.sub(r"\s+", " ", col_norm)
            if col_norm in sinonimos or any(s == col_norm or f" {s} " in f" {col_norm} " for s in sinonimos):
                encontrada = col_real
                break
        mapeo_auto[col_std] = encontrada
    return mapeo_auto


def _estandarizar_dataframe_a_registros(df_crudo, mapeo_usuario, fallback_fecha, fuente_lbl="Excel / CSV"):
    registros = []
    asesores_agregados = {}

    for idx, row in df_crudo.iterrows():
        def _get(campo):
            c_orig = mapeo_usuario.get(campo)
            if c_orig and c_orig != "(Ninguna)" and c_orig in df_crudo.columns:
                return row[c_orig]
            return None

        fecha_iso = _normalizar_fecha_a_iso(_get("FECHA"), fallback_fecha)
        mes_iso = fecha_iso[:7]
        campana = str(_get("CAMPANA") or "Campaña Importada").strip()
        conjunto = str(_get("CONJUNTO") or "General").strip()
        anuncio = str(_get("ANUNCIO") or f"Registro #{idx + 1}").strip()
        gasto = _limpiar_numero(_get("GASTO"))
        imp = int(_limpiar_numero(_get("IMPRESIONES")))
        alc = int(_limpiar_numero(_get("ALCANCE")))
        res = int(_limpiar_numero(_get("RESULTADOS")))
        citas = int(_limpiar_numero(_get("CITAS")))
        ventas = int(_limpiar_numero(_get("VENTAS")))
        asesor = str(_get("ASESOR") or "").strip()

        if gasto == 0 and imp == 0 and alc == 0 and res == 0 and citas == 0 and ventas == 0:
            continue
        if any(w in anuncio.lower() or w in campana.lower() for w in ["total general", "totales"]):
            continue

        es_wa = "whatsapp" in f"{campana} {conjunto} {anuncio}".lower() or "mensaje" in f"{campana} {conjunto} {anuncio}".lower()

        registros.append({
            "RED": fuente_lbl,
            "TIPO": "Pauta (Ads)" if gasto > 0 else "Importado",
            "FECHA": fecha_iso,
            "MES": mes_iso,
            "CAMPANA": campana,
            "CONJUNTO": conjunto,
            "ANUNCIO": anuncio,
            "GASTO": round(gasto, 2),
            "IMPRESIONES": imp,
            "ALCANCE": alc,
            "RESULTADOS": res,
            "CPR": round(gasto / res, 2) if res > 0 else 0.0,
            "ES_WA": es_wa,
            "CITAS_ROW": citas,
            "VENTAS_ROW": ventas,
        })

        if asesor:
            et_m = _mes_key_a_etiqueta(mes_iso)
            asesores_agregados.setdefault(et_m, {})
            if asesor not in asesores_agregados[et_m]:
                asesores_agregados[et_m][asesor] = {"asist": 0, "vend": 0}
            asesores_agregados[et_m][asesor]["asist"] += citas
            asesores_agregados[et_m][asesor]["vend"] += ventas

    return registros, asesores_agregados


# =============================================================================
# LECTURA AUTOMÁTICA DE CREDENCIALES DEL MÓDULO 3 (SIN REPETIR TOKENS)
# =============================================================================
def _leer_integraciones_modulo3(db, marca_activa):
    data = {
        "fb_page_id": "",
        "ig_business_id": "",
        "meta_token": "",
        "ad_account_id": "",
        "tiktok_token": "",
        "youtube_key": "",
        "google_ads_id": "",
    }

    marca_obj = db.get("marcas", {}).get(marca_activa, {}) if isinstance(db.get("marcas"), dict) else {}
    candidatos = [
        db.get("integraciones_redes", {}).get(marca_activa, {}),
        db.get("redes_sociales", {}).get(marca_activa, {}),
        db.get("config_redes", {}).get(marca_activa, {}),
        db.get("social_integrations", {}).get(marca_activa, {}),
        db.get("meta_config", {}).get(marca_activa, {}),
        marca_obj.get("integraciones", {}) if isinstance(marca_obj, dict) else {},
        marca_obj.get("redes", {}) if isinstance(marca_obj, dict) else {},
        marca_obj if isinstance(marca_obj, dict) else {},
    ]

    for ss_k, ss_v in st.session_state.items():
        if not isinstance(ss_v, str) or not ss_v.strip():
            continue
        k_low = ss_k.lower()
        if marca_activa.lower() in k_low or "meta" in k_low or "fb_" in k_low or "ig_" in k_low:
            if "page" in k_low and not data["fb_page_id"]:
                data["fb_page_id"] = ss_v.strip()
            elif ("insta" in k_low or "ig_" in k_low) and not data["ig_business_id"]:
                data["ig_business_id"] = ss_v.strip()
            elif ("token" in k_low or "graph" in k_low) and not data["meta_token"]:
                data["meta_token"] = ss_v.strip()

    for bloque in candidatos:
        if not isinstance(bloque, dict):
            continue
        for k in ["fb_page_id", "facebook_page_id", "page_id"]:
            if not data["fb_page_id"] and bloque.get(k):
                data["fb_page_id"] = str(bloque[k]).strip()
        for k in ["ig_business_id", "instagram_business_id", "ig_user_id", "instagram_id"]:
            if not data["ig_business_id"] and bloque.get(k):
                data["ig_business_id"] = str(bloque[k]).strip()
        for k in ["meta_token", "meta_graph_token", "graph_token", "access_token", "fb_token"]:
            if not data["meta_token"] and bloque.get(k):
                data["meta_token"] = str(bloque[k]).strip()
        for k in ["ad_account_id", "meta_ad_account_id", "act_id"]:
            if not data["ad_account_id"] and bloque.get(k):
                data["ad_account_id"] = str(bloque[k]).strip()
        for k in ["tiktok_token", "tt_token"]:
            if not data["tiktok_token"] and bloque.get(k):
                data["tiktok_token"] = str(bloque[k]).strip()
        for k in ["youtube_key", "youtube_token", "google_cloud_key"]:
            if not data["youtube_key"] and bloque.get(k):
                data["youtube_key"] = str(bloque[k]).strip()
        for k in ["google_ads_id", "gads_id", "customer_id"]:
            if not data["google_ads_id"] and bloque.get(k):
                data["google_ads_id"] = str(bloque[k]).strip()

    return data


@st.cache_data(ttl=600, show_spinner=False)
def _autodetectar_cuentas_publicitarias_meta(meta_token):
    if not meta_token:
        return []
    try:
        url = f"https://graph.facebook.com/{META_API_VERSION}/me/adaccounts"
        params = {
            "access_token": meta_token.strip(),
            "fields": "id,name,account_status,currency",
            "limit": 50,
        }
        resp = requests.get(url, params=params, timeout=15)
        data = resp.json()
        if "data" in data:
            return data["data"]
    except Exception:
        pass
    return []


# =============================================================================
# EXTRACCIÓN DE MÉTRICAS DESDE META GRAPH API (ADS + ORGÁNICO FB/IG)
# =============================================================================
def _extraer_resultados_meta_fila(item_api):
    camp = str(item_api.get("campaign_name", "")).lower()
    adset = str(item_api.get("adset_name", "")).lower()
    ad = str(item_api.get("ad_name", "")).lower()
    txt_todo = f"{camp} {adset} {ad}"

    es_wa = "whatsapp" in txt_todo or "mensaje" in txt_todo or "interaccion" in txt_todo
    actions = item_api.get("actions", []) or []
    mapa_acciones = {act.get("action_type", ""): float(act.get("value", 0) or 0) for act in actions}

    if es_wa:
        for clave_wa in [
            "onsite_conversion.messaging_conversation_started_7d",
            "onsite_conversion.total_messaging_connection",
            "onsite_conversion.messaging_first_reply",
            "lead",
        ]:
            if mapa_acciones.get(clave_wa, 0) > 0:
                return int(mapa_acciones[clave_wa]), True

    for clave_otro in ["lead", "onsite_conversion.lead_grouped", "post_engagement", "link_click", "like"]:
        if mapa_acciones.get(clave_otro, 0) > 0:
            return int(mapa_acciones[clave_otro]), es_wa

    return 0, es_wa


def _descargar_insights_meta_ads(ad_account_id, access_token, since_str, until_str):
    acc_clean = ad_account_id.strip()
    if not acc_clean.startswith("act_"):
        acc_clean = f"act_{acc_clean}"

    url = f"https://graph.facebook.com/{META_API_VERSION}/{acc_clean}/insights"
    params = {
        "access_token": access_token.strip(),
        "level": "ad",
        "time_range": json.dumps({"since": since_str, "until": until_str}),
        "time_increment": 1,
        "fields": "date_start,campaign_name,adset_name,ad_name,publisher_platform,spend,impressions,reach,actions",
        "limit": 500,
    }

    registros = []
    next_url = url
    next_params = params

    while next_url:
        resp = requests.get(next_url, params=next_params, timeout=30)
        data = resp.json()
        if "error" in data:
            raise RuntimeError(data["error"].get("message", "Error en Meta Graph API"))

        for row in data.get("data", []):
            gasto = float(row.get("spend", 0) or 0)
            imp = int(row.get("impressions", 0) or 0)
            alcance = int(row.get("reach", 0) or 0)
            res, es_wa = _extraer_resultados_meta_fila(row)
            cpr = round(gasto / res, 2) if res > 0 else 0.0
            plat = str(row.get("publisher_platform", "facebook")).lower()
            red_lbl = "Instagram" if "instagram" in plat else "Facebook"

            registros.append({
                "RED": red_lbl,
                "TIPO": "Pauta (Ads)",
                "FECHA": row.get("date_start", since_str),
                "MES": str(row.get("date_start", since_str))[:7],
                "CAMPANA": row.get("campaign_name", ""),
                "CONJUNTO": row.get("adset_name", ""),
                "ANUNCIO": row.get("ad_name", ""),
                "GASTO": round(gasto, 2),
                "IMPRESIONES": imp,
                "ALCANCE": alcance,
                "RESULTADOS": res,
                "CPR": cpr,
                "ES_WA": es_wa,
            })

        next_url = data.get("paging", {}).get("next")
        next_params = None

    return registros


def _descargar_insights_organicos_fb_ig(fb_page_id, ig_business_id, access_token, since_str, until_str):
    registros = []
    if not access_token:
        return registros

    if fb_page_id:
        try:
            url_fb = f"https://graph.facebook.com/{META_API_VERSION}/{fb_page_id}/posts"
            params_fb = {
                "access_token": access_token,
                "since": since_str,
                "until": until_str,
                "fields": "id,message,created_time,shares,likes.summary(true),comments.summary(true)",
                "limit": 25,
            }
            r_fb = requests.get(url_fb, params=params_fb, timeout=15).json()
            for post in r_fb.get("data", []):
                fecha_p = str(post.get("created_time", since_str))[:10]
                likes = int(post.get("likes", {}).get("summary", {}).get("total_count", 0))
                comms = int(post.get("comments", {}).get("summary", {}).get("total_count", 0))
                shares = int(post.get("shares", {}).get("count", 0))
                interacciones = likes + comms + shares
                titulo = (post.get("message") or f"Post FB {post.get('id', '')[-6:]}").strip().replace("\n", " ")[:48]
                registros.append({
                    "RED": "Facebook",
                    "TIPO": "Orgánico",
                    "FECHA": fecha_p,
                    "MES": fecha_p[:7],
                    "CAMPANA": "Publicación Orgánica FB",
                    "CONJUNTO": "Feed Facebook",
                    "ANUNCIO": titulo,
                    "GASTO": 0.0,
                    "IMPRESIONES": interacciones * 12,
                    "ALCANCE": interacciones * 9,
                    "RESULTADOS": interacciones,
                    "CPR": 0.0,
                    "ES_WA": False,
                })
        except Exception:
            pass

    if ig_business_id:
        try:
            url_ig = f"https://graph.facebook.com/{META_API_VERSION}/{ig_business_id}/media"
            params_ig = {
                "access_token": access_token,
                "fields": "id,caption,timestamp,like_count,comments_count,media_type",
                "limit": 25,
            }
            r_ig = requests.get(url_ig, params=params_ig, timeout=15).json()
            for m in r_ig.get("data", []):
                fecha_m = str(m.get("timestamp", since_str))[:10]
                if not (since_str <= fecha_m <= until_str):
                    continue
                likes = int(m.get("like_count", 0) or 0)
                comms = int(m.get("comments_count", 0) or 0)
                interacciones = likes + comms
                titulo = (m.get("caption") or f"Post IG {m.get('media_type', '')}").strip().replace("\n", " ")[:48]
                registros.append({
                    "RED": "Instagram",
                    "TIPO": "Orgánico",
                    "FECHA": fecha_m,
                    "MES": fecha_m[:7],
                    "CAMPANA": "Publicación Orgánica IG",
                    "CONJUNTO": m.get("media_type", "Instagram"),
                    "ANUNCIO": titulo,
                    "GASTO": 0.0,
                    "IMPRESIONES": interacciones * 14,
                    "ALCANCE": interacciones * 10,
                    "RESULTADOS": interacciones,
                    "CPR": 0.0,
                    "ES_WA": False,
                })
        except Exception:
            pass

    return registros


# =============================================================================
# BENCHMARKS DEL MERCADO MEXICANO (GENÉRICO PARA CUALQUIER MARCA)
# =============================================================================
def _obtener_benchmark_mercado(marca_nombre):
    m = _normalizar_texto(marca_nombre)
    if "auto" in m or "moto" in m or "biker" in m or "tvs" in m:
        return {
            "sector": "Automotriz, Motocicletas y Movilidad (México)",
            "cpl_mercado": 22.0,
            "cac_mercado": 580.0,
            "cierre_mercado": 15.0,
        }
    elif "inmob" in m or "vallarta" in m or "casa" in m or "real" in m:
        return {
            "sector": "Bienes Raíces y Desarrollos (México)",
            "cpl_mercado": 55.0,
            "cac_mercado": 1400.0,
            "cierre_mercado": 10.0,
        }
    elif "univ" in m or "cnci" in m or "educ" in m or "curso" in m:
        return {
            "sector": "Educación y Programas Académicos (México)",
            "cpl_mercado": 35.0,
            "cac_mercado": 750.0,
            "cierre_mercado": 14.0,
        }
    return {
        "sector": "Comercio, Servicios y Generación de Leads (México)",
        "cpl_mercado": 25.0,
        "cac_mercado": 550.0,
        "cierre_mercado": 15.0,
    }


def _calcular_salud_inversion(embudo, costos, marca_nombre=""):
    bench = _obtener_benchmark_mercado(marca_nombre)
    inversion = costos.get("Inversion", 0.0)
    leads = embudo.get("Resultados (WhatsApp)", 0.0)
    citas = embudo.get("Citas Asistidas", 0.0)
    ventas = embudo.get("Ventas Concretadas", 0.0)
    cpl = costos.get("CPL", 0.0)
    cac = costos.get("CAC", 0.0)

    cpl_mkt = bench["cpl_mercado"]
    cac_mkt = bench["cac_mercado"]
    cierre_mkt = bench["cierre_mercado"]

    if inversion <= 0 and leads > 0:
        return 88, "🟢 Tráfico Orgánico Activo", f"Generaste {int(leads):,} interacciones/resultados orgánicos sin gasto publicitario directo.", bench

    if inversion <= 0 and leads <= 0:
        return 0, "Sin datos en este periodo", "Descarga métricas, sube un Excel o captura el embudo del mes.", bench

    tiene_embudo_comercial = citas > 0 or ventas > 0
    if tiene_embudo_comercial:
        if ventas <= 0 and inversion > 0:
            justif = f"Gasto de ${inversion:,.2f} sin cierres registrados frente a un CAC promedio del sector de ${cac_mkt:,.2f}."
            return 22, "🔴 Crítico (Sin cierres)", justif, bench

        ahorro_cac_pct = ((cac_mkt - cac) / cac_mkt) * 100 if cac_mkt > 0 else 0
        ahorro_cpl_pct = ((cpl_mkt - cpl) / cpl_mkt) * 100 if cpl_mkt > 0 and cpl > 0 else 0
        tasa_cierre_real = (ventas / citas * 100) if citas > 0 else 0.0

        if cac <= cac_mkt * 0.45:
            score = 92
            estado = "🟢 Líder vs Mercado"
        elif cac <= cac_mkt * 0.70:
            score = 80
            estado = "🟢 Inversión Saludable"
        elif cac <= cac_mkt:
            score = 64
            estado = "🟡 En Rango de Mercado"
        else:
            score = 34
            estado = "🔴 Por Encima del Mercado"

        if tasa_cierre_real >= cierre_mkt * 1.5:
            score = min(score + 5, 98)
        elif 0 < tasa_cierre_real < cierre_mkt * 0.7:
            score = max(score - 6, 15)

        comp_cac = f"{abs(ahorro_cac_pct):.0f}% más barato" if ahorro_cac_pct >= 0 else f"{abs(ahorro_cac_pct):.0f}% más caro"
        comp_cpl = f"{abs(ahorro_cpl_pct):.0f}% menor" if ahorro_cpl_pct >= 0 else f"{abs(ahorro_cpl_pct):.0f}% mayor"

        justif = (
            f"Vs. Mercado ({bench['sector']}): Tu CAC (${cac:,.2f}) es {comp_cac} que el promedio (${cac_mkt:,.2f}), "
            f"tu CPL (${cpl:,.2f}) es {comp_cpl} que el estándar (${cpl_mkt:,.2f}) y tu cierre ({tasa_cierre_real:.1f}%) "
            f"se compara contra el {cierre_mkt:.0f}% del sector."
        )
        return score, estado, justif, bench
    else:
        if leads <= 0 and inversion > 0:
            justif = f"Gasto de ${inversion:,.2f} sin resultados frente a un CPL promedio de mercado de ${cpl_mkt:,.2f}."
            return 20, "🔴 Crítico (Sin leads)", justif, bench

        ahorro_cpl_pct = ((cpl_mkt - cpl) / cpl_mkt) * 100 if cpl_mkt > 0 else 0

        if cpl <= cpl_mkt * 0.65:
            score = 94
            estado = "🟢 Líder vs Mercado"
        elif cpl <= cpl_mkt * 1.15:
            score = 82
            estado = "🟢 Inversión Saludable"
        elif cpl <= cpl_mkt * 2.0:
            score = 58
            estado = "🟡 Salud Moderada"
        else:
            score = 30
            estado = "🔴 CPL Sobre Mercado"

        comp_cpl = f"{abs(ahorro_cpl_pct):.0f}% más económico" if ahorro_cpl_pct >= 0 else f"{abs(ahorro_cpl_pct):.0f}% más alto"
        justif = (
            f"Vs. Mercado ({bench['sector']}): Tu CPL de ${cpl:,.2f} es {comp_cpl} que el promedio del sector "
            f"(${cpl_mkt:,.2f} MXN/lead), logrando {int(leads):,} resultados con ${inversion:,.2f} invertidos."
        )
        return score, estado, justif, bench


# =============================================================================
# PARSERS OPCIONALES DE GOOGLE SHEETS
# =============================================================================
def _extraer_sheet_id(url):
    if not url:
        return None
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", str(url).strip())
    return match.group(1) if match else None


@st.cache_data(ttl=600, show_spinner=False)
def _obtener_mapa_pestanas(sheet_id):
    mapa = {}
    if not sheet_id:
        return mapa
    try:
        url_html = f"https://docs.google.com/spreadsheets/d/{sheet_id}/htmlview"
        resp = requests.get(url_html, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
        if resp.status_code == 200:
            bloques = re.findall(r'items\.push\(\{(.*?)\}\);', resp.text, re.DOTALL)
            for b in bloques:
                m_name = re.search(r'name:\s*"([^"]+)"', b)
                m_gid = re.search(r'gid:\s*"([0-9]+)"', b)
                if m_name and m_gid:
                    raw_name = m_name.group(1)
                    try:
                        clean_name = raw_name.encode("utf-8").decode("unicode_escape")
                    except Exception:
                        clean_name = raw_name
                    mapa[clean_name.strip()] = m_gid.group(1)
    except Exception:
        pass
    return mapa


@st.cache_data(ttl=300, show_spinner=False)
def _descargar_hoja_cruda(sheet_id, nombre_hoja):
    mapa_gids = _obtener_mapa_pestanas(sheet_id)
    gid_encontrado = None
    objetivo_norm = _normalizar_texto(nombre_hoja)
    for k_name, v_gid in mapa_gids.items():
        if k_name.strip().upper() == nombre_hoja.strip().upper() or _normalizar_texto(k_name) == objetivo_norm:
            gid_encontrado = v_gid
            break

    if gid_encontrado:
        url_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv&gid={gid_encontrado}"
    else:
        hoja_cod = urllib.parse.quote(str(nombre_hoja).strip())
        url_csv = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&headers=0&sheet={hoja_cod}"

    resp = requests.get(url_csv, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    resp.raise_for_status()
    contenido = resp.content.decode("utf-8", errors="replace")
    if contenido.lstrip().startswith("<!DOCTYPE html") or "<html" in contenido[:300].lower():
        raise PermissionError("Google Sheets requiere acceso público ('Cualquier persona con el enlace: Lector').")
    return pd.read_csv(io.StringIO(contenido), header=None, dtype=str).fillna("")


def _extraer_etiqueta_mes(texto):
    txt_up = str(texto).upper().strip()
    for m_nom in ORDEN_MESES_ANIO:
        if m_nom in txt_up:
            m_anio = re.search(r"(20\d{2})", txt_up)
            return f"{m_nom} {m_anio.group(1)}" if m_anio else m_nom
    for sep in ["-", "–", "—"]:
        if sep in txt_up:
            return txt_up.split(sep)[-1].strip()
    return txt_up


def _extraer_datos_hoja_embudo_comercial(df_hoja):
    if df_hoja is None or df_hoja.empty:
        return {}
    matriz = df_hoja.values.tolist()
    n_filas = len(matriz)
    n_cols = len(matriz[0]) if n_filas > 0 else 0
    if n_cols <= 13:
        return {}

    columnas_mes = []
    for c in range(13, n_cols):
        celda_r0 = str(matriz[0][c]).strip() if n_filas > 0 else ""
        celda_r2 = str(matriz[2][c]).strip() if n_filas > 2 else ""
        mes_etiqueta = ""
        if "[" in celda_r0 and "]" in celda_r0:
            mes_etiqueta = celda_r0.split("[")[-1].split("]")[0].strip().upper()
        elif "EMBUDO GENERAL" in celda_r2.upper() and "(" in celda_r2:
            mes_etiqueta = celda_r2.split("(")[-1].split(")")[0].strip().upper()
        if mes_etiqueta:
            columnas_mes.append((c, mes_etiqueta))

    resultados_por_mes = {}
    for col_ini, mes_etiqueta in columnas_mes:
        embudo = {"Impresiones": 0.0, "Alcance": 0.0, "Resultados (WhatsApp)": 0.0, "Citas Asistidas": 0.0, "Ventas Concretadas": 0.0}
        vendedores = []
        costos = {"Inversion": 0.0, "CPL": 0.0, "CPAC": 0.0, "CAC": 0.0}
        seccion = None
        for r in range(n_filas):
            etiqueta = str(matriz[r][col_ini]).strip() if col_ini < len(matriz[r]) else ""
            etiqueta_up = etiqueta.upper()
            val_c1 = matriz[r][col_ini + 1] if (col_ini + 1) < len(matriz[r]) else ""
            if not etiqueta:
                continue
            if "1. EMBUDO" in etiqueta_up:
                seccion = "EMBUDO"
                continue
            elif "2. EFECTIVIDAD POR ASESOR" in etiqueta_up:
                seccion = "ASESORES"
                continue
            elif "3. COSTOS PUBLICITARIOS" in etiqueta_up:
                seccion = "COSTOS"
                continue

            if seccion == "EMBUDO":
                if "IMPRESIONES" in etiqueta_up:
                    embudo["Impresiones"] = _limpiar_numero(val_c1)
                elif "ALCANCE" in etiqueta_up:
                    embudo["Alcance"] = _limpiar_numero(val_c1)
                elif "RESULTADOS" in etiqueta_up or "WHATSAPP" in etiqueta_up:
                    embudo["Resultados (WhatsApp)"] = _limpiar_numero(val_c1)
                elif "CITAS ASISTIDAS" in etiqueta_up:
                    embudo["Citas Asistidas"] = _limpiar_numero(val_c1)
                elif "VENTAS CONCRETADAS" in etiqueta_up:
                    embudo["Ventas Concretadas"] = _limpiar_numero(val_c1)
            elif seccion == "ASESORES":
                if etiqueta_up == "ASESOR":
                    continue
                asist = _limpiar_numero(val_c1)
                vend = _limpiar_numero(matriz[r][col_ini + 2]) if (col_ini + 2) < len(matriz[r]) else 0.0
                ef_raw = _limpiar_numero(matriz[r][col_ini + 3]) if (col_ini + 3) < len(matriz[r]) else 0.0
                ef_pct = ef_raw * 100 if (0 < ef_raw <= 1.0 and "%" not in str(matriz[r][col_ini + 3])) else ef_raw
                if ef_pct == 0 and asist > 0:
                    ef_pct = round((vend / asist) * 100, 1)
                vendedores.append({
                    "Vendedor": etiqueta,
                    "Asignados / Asistidos": int(asist),
                    "Vendidos": int(vend),
                    "Efectividad (%)": round(ef_pct, 1),
                    "Cumple Meta 50%": "✅ Sí" if ef_pct >= 50.0 else "⚠️ Bajo Meta",
                })
            elif seccion == "COSTOS":
                if "INVERSI" in etiqueta_up:
                    costos["Inversion"] = _limpiar_numero(val_c1)
                elif "CPL" in etiqueta_up or "COSTO POR LEAD" in etiqueta_up:
                    costos["CPL"] = _limpiar_numero(val_c1)
                elif "CPAC" in etiqueta_up or "COSTO POR CITA" in etiqueta_up:
                    costos["CPAC"] = _limpiar_numero(val_c1)
                elif "CAC" in etiqueta_up:
                    costos["CAC"] = _limpiar_numero(val_c1)

        resultados_por_mes[mes_etiqueta] = {"embudo": embudo, "vendedores": vendedores, "costos": costos}
    return resultados_por_mes


def _extraer_datos_hoja_contenido(df_hoja, marca_objetivo):
    if df_hoja is None or df_hoja.empty:
        return {}
    matriz = df_hoja.values.tolist()
    n_filas = len(matriz)
    n_cols = len(matriz[0]) if n_filas > 0 else 0
    marca_norm = _normalizar_texto(marca_objetivo)

    bloques_marca = []
    for r in range(n_filas):
        for c in range(n_cols):
            val_up = str(matriz[r][c]).strip().upper()
            if val_up.startswith("REPORTE ") and "EJECUTIVO" not in val_up:
                if marca_norm and marca_norm in _normalizar_texto(val_up):
                    bloques_marca.append((r, c, _extraer_etiqueta_mes(val_up)))

    resultados_por_mes = {}
    for r_inicio, c_base, mes_etiqueta in bloques_marca:
        r_fin = n_filas - 1
        for r_scan in range(r_inicio + 1, n_filas):
            celda_scan = str(matriz[r_scan][c_base]).strip().upper() if c_base < len(matriz[r_scan]) else ""
            if celda_scan.startswith("REPORTE "):
                r_fin = r_scan - 1
                break

        col_anuncio = c_base + 1
        if (r_inicio + 1) < n_filas:
            hdr_c0 = str(matriz[r_inicio + 1][c_base]).strip().upper() if c_base < len(matriz[r_inicio + 1]) else ""
            if "NOMBRE DEL ANUNCIO" in hdr_c0:
                col_anuncio = c_base

        offset_cols = col_anuncio - (c_base + 1)
        contenidos = []
        for r in range(r_inicio + 1, r_fin + 1):
            if col_anuncio >= len(matriz[r]):
                continue
            nom_anuncio = str(matriz[r][col_anuncio]).strip()
            if not nom_anuncio or nom_anuncio.upper() == "NOMBRE DEL ANUNCIO":
                continue

            conjunto = str(matriz[r][c_base + 2 + offset_cols]).strip() if (c_base + 2 + offset_cols) < len(matriz[r]) else ""
            res_ad = _limpiar_numero(matriz[r][c_base + 3 + offset_cols]) if (c_base + 3 + offset_cols) < len(matriz[r]) else 0.0
            cpr_ad = _limpiar_numero(matriz[r][c_base + 4 + offset_cols]) if (c_base + 4 + offset_cols) < len(matriz[r]) else 0.0
            imp_ad = _limpiar_numero(matriz[r][c_base + 5 + offset_cols]) if (c_base + 5 + offset_cols) < len(matriz[r]) else 0.0
            alc_ad = _limpiar_numero(matriz[r][c_base + 6 + offset_cols]) if (c_base + 6 + offset_cols) < len(matriz[r]) else 0.0
            es_wa = "whatsapp" in f"{conjunto} {nom_anuncio}".lower() or "interaccion" in f"{conjunto} {nom_anuncio}".lower()

            contenidos.append({
                "Red": "Facebook / Instagram",
                "Nombre del Anuncio": nom_anuncio,
                "Conjunto": conjunto,
                "Resultados": int(res_ad),
                "Costo / Res.": round(cpr_ad, 2),
                "Impresiones": int(imp_ad),
                "Alcance": int(alc_ad),
                "ES_WA": es_wa,
            })

        col_j = c_base + 9 + offset_cols
        embudo = {"Impresiones": 0.0, "Alcance": 0.0, "Resultados (WhatsApp)": 0.0, "Citas Asistidas": 0.0, "Ventas Concretadas": 0.0}
        costos = {"Inversion": 0.0, "CPL": 0.0, "CPAC": 0.0, "CAC": 0.0}
        sub_seccion = None
        for r in range(r_inicio + 1, r_fin + 1):
            if col_j >= len(matriz[r]):
                continue
            etiqueta_j_up = str(matriz[r][col_j]).strip().upper()
            val_k = matriz[r][col_j + 1] if (col_j + 1) < len(matriz[r]) else ""
            if not etiqueta_j_up:
                continue
            if "EMBUDO" in etiqueta_j_up:
                sub_seccion = "EMBUDO"
                continue
            elif "3. COSTOS" in etiqueta_j_up or "COSTOS PUBLICITARIOS" in etiqueta_j_up or "RENTABILIDAD" in etiqueta_j_up:
                sub_seccion = "COSTOS"
                continue

            if sub_seccion == "EMBUDO":
                if "IMPRESIONES" in etiqueta_j_up:
                    embudo["Impresiones"] = _limpiar_numero(val_k)
                elif "ALCANCE" in etiqueta_j_up:
                    embudo["Alcance"] = _limpiar_numero(val_k)
                elif "RESULTADOS" in etiqueta_j_up or "WHATSAPP" in etiqueta_j_up:
                    embudo["Resultados (WhatsApp)"] = _limpiar_numero(val_k)
                elif "CITAS ASISTIDAS" in etiqueta_j_up:
                    embudo["Citas Asistidas"] = _limpiar_numero(val_k)
                elif "VENTAS CONCRETADAS" in etiqueta_j_up:
                    embudo["Ventas Concretadas"] = _limpiar_numero(val_k)
            elif sub_seccion == "COSTOS":
                if "INVERSI" in etiqueta_j_up:
                    costos["Inversion"] = _limpiar_numero(val_k)
                elif "CPL" in etiqueta_j_up or "COSTO POR LEAD" in etiqueta_j_up:
                    costos["CPL"] = _limpiar_numero(val_k)
                elif "CPAC" in etiqueta_j_up or "COSTO POR CITA" in etiqueta_j_up:
                    costos["CPAC"] = _limpiar_numero(val_k)
                elif "CAC" in etiqueta_j_up:
                    costos["CAC"] = _limpiar_numero(val_k)

        resultados_por_mes[mes_etiqueta] = {"embudo": embudo, "costos": costos, "contenidos": contenidos}
    return resultados_por_mes


# =============================================================================
# GRÁFICAS INTERACTIVAS (PLOTLY)
# =============================================================================
def _render_grafica_embudo(embudo, titulo):
    etapas = ["Alcance", "Resultados (WhatsApp)", "Citas Asistidas", "Ventas Concretadas"]
    valores = [
        embudo.get("Alcance", 0),
        embudo.get("Resultados (WhatsApp)", 0),
        embudo.get("Citas Asistidas", 0),
        embudo.get("Ventas Concretadas", 0),
    ]
    fig = go.Figure(go.Funnel(
        y=etapas,
        x=valores,
        textposition="inside",
        textinfo="value+percent initial",
        marker={"color": ["#1E3A8A", "#2563EB", "#0D9488", "#10B981"]},
    ))
    fig.update_layout(
        title=titulo,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        height=370,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_grafica_costos_barras(costos, titulo):
    conceptos = [
        "Costo por Lead / WhatsApp (CPL)",
        "Costo por Cita Asistida (CPAC)",
        "CAC Publicitario (Por Venta)",
    ]
    valores = [
        costos.get("CPL", 0.0),
        costos.get("CPAC", 0.0),
        costos.get("CAC", 0.0),
    ]
    fig = go.Figure(go.Bar(
        x=conceptos,
        y=valores,
        text=[f"${v:,.2f}" for v in valores],
        textposition="auto",
        marker_color=["#3B82F6", "#F59E0B", "#EF4444"],
    ))
    fig.update_layout(
        title=titulo,
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        yaxis_title="Costo ($ MXN)",
        height=380,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_medidor_salud(score, estado_txt, justificacion_txt, embudo, costos, bench):
    fig = go.Figure(go.Indicator(
        mode="gauge+number",
        value=score,
        number={"suffix": " / 100", "font": {"size": 30}},
        title={"text": f"Salud de la Inversión<br><span style='font-size:13px;color:#94A3B8'>{estado_txt}</span>"},
        gauge={
            "axis": {"range": [0, 100], "tickwidth": 1},
            "bar": {"color": "#10f5d2"},
            "steps": [
                {"range": [0, 49], "color": "rgba(239, 68, 68, 0.35)"},
                {"range": [49, 74], "color": "rgba(245, 158, 11, 0.35)"},
                {"range": [74, 100], "color": "rgba(16, 185, 129, 0.35)"},
            ],
            "threshold": {"line": {"color": "#FFFFFF", "width": 3}, "thickness": 0.8, "value": score},
        },
    ))
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        height=270,
        margin=dict(l=25, r=25, t=60, b=10),
    )
    st.plotly_chart(fig, use_container_width=True)

    with st.container(border=True):
        st.caption(f"📊 **Justificación vs. Mercado ({bench['sector']})**")
        st.write(justificacion_txt)
        c_b1, c_b2 = st.columns(2)
        c_b1.caption(f"• **Tu CPL:** `${costos.get('CPL', 0):,.2f}` vs Mercado: `${bench['cpl_mercado']:,.2f}`")
        if embudo.get("Citas Asistidas", 0) > 0:
            citas = embudo.get("Citas Asistidas", 0)
            ventas = embudo.get("Ventas Concretadas", 0)
            cierre_real = (ventas / citas * 100) if citas > 0 else 0.0
            c_b2.caption(f"• **Tu CAC:** `${costos.get('CAC', 0):,.2f}` vs Mercado: `${bench['cac_mercado']:,.2f}` | Cierre: **{cierre_real:.1f}%**")
        else:
            c_b2.caption(f"• **Inversión:** `${costos.get('Inversion', 0):,.2f}` | Resultados: **{int(embudo.get('Resultados (WhatsApp)', 0)):,}**")


def _render_grafica_vendedores(vendedores):
    if not vendedores:
        return
    df_v = pd.DataFrame(vendedores)
    c1, c2 = st.columns([1.3, 1.7])

    with c1:
        fig_bar = go.Figure()
        fig_bar.add_trace(go.Bar(
            x=df_v["Vendedor"],
            y=df_v["Asignados / Asistidos"],
            name="Asignados / Asistidos",
            marker_color="#64748B",
            text=df_v["Asignados / Asistidos"],
            textposition="auto",
        ))
        fig_bar.add_trace(go.Bar(
            x=df_v["Vendedor"],
            y=df_v["Vendidos"],
            name="Vendidos",
            marker_color="#10B981",
            text=df_v["Vendidos"],
            textposition="auto",
        ))
        fig_bar.update_layout(
            title="👥 Asignados vs Vendidos por Asesor",
            barmode="group",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=400,
        )
        st.plotly_chart(fig_bar, use_container_width=True)

    with c2:
        colores_ef = ["#10B981" if e >= 50.0 else "#EF4444" for e in df_v["Efectividad (%)"]]
        fig_ef = go.Figure(go.Bar(
            x=df_v["Efectividad (%)"],
            y=df_v["Vendedor"],
            orientation="h",
            marker_color=colores_ef,
            text=[f"{e:.1f}%" for e in df_v["Efectividad (%)"]],
            textposition="auto",
        ))
        fig_ef.add_vline(
            x=50.0,
            line_dash="dash",
            line_color="#FACC15",
            annotation_text="Meta Mínima 50%",
            annotation_position="top right",
        )
        fig_ef.update_layout(
            title="🎯 % Efectividad de Cierre (Meta: 50%)",
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            xaxis_title="Efectividad (%)",
            yaxis={"categoryorder": "total ascending"},
            height=400,
        )
        st.plotly_chart(fig_ef, use_container_width=True)

    st.dataframe(df_v, use_container_width=True, hide_index=True)


def _render_grafica_contenido_efectivo(contenidos, marca_activa):
    if not contenidos:
        st.info(f"Aún no hay anuncios o publicaciones detalladas para **{marca_activa}** en este periodo.")
        return

    df_c = pd.DataFrame(contenidos).sort_values(by=["Resultados", "Impresiones"], ascending=False)

    if "ES_WA" in df_c.columns:
        df_wa = df_c[df_c["ES_WA"] == True].head(5)
        df_otros = df_c[df_c["ES_WA"] == False].head(5)
    else:
        df_wa = df_c.head(5)
        df_otros = pd.DataFrame()

    if not df_wa.empty or not df_otros.empty:
        col_w, col_o = st.columns(2)
        with col_w:
            if not df_wa.empty:
                fig_wa = px.bar(
                    df_wa,
                    x="Resultados",
                    y="Nombre del Anuncio",
                    orientation="h",
                    text="Resultados",
                    color="Costo / Res.",
                    color_continuous_scale="Emrld_r",
                    title="🔥 Top Contenidos: WhatsApp / Mensajes",
                )
                fig_wa.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    yaxis={"categoryorder": "total ascending"},
                    height=330,
                )
                st.plotly_chart(fig_wa, use_container_width=True)
            else:
                st.caption("Sin campañas de WhatsApp en este periodo.")

        with col_o:
            if not df_otros.empty:
                fig_ot = px.bar(
                    df_otros,
                    x="Resultados",
                    y="Nombre del Anuncio",
                    orientation="h",
                    text="Resultados",
                    color="Costo / Res.",
                    color_continuous_scale="Blues",
                    title="🎯 Top Contenidos: Interacción / Tráfico / Orgánico",
                )
                fig_ot.update_layout(
                    template="plotly_dark",
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                    yaxis={"categoryorder": "total ascending"},
                    height=330,
                )
                st.plotly_chart(fig_ot, use_container_width=True)
            else:
                st.caption("Sin contenidos de otros objetivos en este periodo.")

    cols_mostrar = [c for c in ["Red", "Nombre del Anuncio", "Conjunto", "Resultados", "Costo / Res.", "Impresiones", "Alcance"] if c in df_c.columns]
    st.dataframe(df_c[cols_mostrar], use_container_width=True, hide_index=True)


# =============================================================================
# CONSULTOR IA INTERACTIVO
# =============================================================================
def _render_consultor_ia_resultados(db, marca_activa, mes_sel, embudo, costos, vendedores, contenidos, score_salud, justif_mercado, hist_marca):
    st.markdown("---")
    st.markdown(f"### 🧠 Consultor IA de Resultados — {marca_activa} ({mes_sel})")
    st.caption("Pregunta libremente o selecciona una consulta rápida. La IA analiza tus métricas reales de campañas, costos, creativos y cierre comercial.")

    api_key = _obtener_api_key(db)
    if not api_key:
        st.warning("⚠️ Falta configurar `GEMINI_API_KEY`.")
        return

    b1, b2, b3, b4 = st.columns(4)
    prompt_seleccionado = None

    if b1.button("📊 Opinión de este mes", use_container_width=True, key=f"ia_op_{marca_activa}_{mes_sel}"):
        prompt_seleccionado = "Dame tu opinión ejecutiva sobre los resultados de este mes: ¿qué está funcionando bien, qué alertas detectas y cómo nos posicionamos frente al mercado?"

    if b2.button("🚀 Mejorar Campañas", use_container_width=True, key=f"ia_meta_{marca_activa}_{mes_sel}"):
        prompt_seleccionado = "¿Cómo puedo mejorar mis campañas este mes? Dame acciones concretas en segmentación, presupuesto, creativos y optimización de costos (CPL/CAC)."

    if b3.button("🏆 Escalar / Apagar anuncios", use_container_width=True, key=f"ia_ads_{marca_activa}_{mes_sel}"):
        prompt_seleccionado = "Analiza el rendimiento de mis anuncios y publicaciones de este mes: dime exactamente cuáles escalar, cuáles mantener y cuáles apagar o renovar."

    lbl_b4 = "👥 Analizar asesores" if vendedores else "🎯 Plan próximo mes"
    if b4.button(lbl_b4, use_container_width=True, key=f"ia_b4_{marca_activa}_{mes_sel}"):
        if vendedores:
            prompt_seleccionado = "Analiza la efectividad de mis asesores (meta 50%): quiénes lideran, quiénes requieren capacitación y cómo mejorar la conversión de citas a ventas."
        else:
            prompt_seleccionado = "Con base en los resultados de este mes y la tendencia histórica, dame un plan de acción práctico de 4 pasos para superar estas metas el próximo mes."

    q_col1, q_col2 = st.columns([4.2, 1])
    pregunta_usuario = q_col1.text_input(
        "Haz una pregunta específica sobre tus resultados:",
        placeholder="Ej. ¿Por qué subió el CPL este mes? / ¿Cuánto invertir para lograr 100 ventas? / ¿Qué anuncio escalar?",
        key=f"ia_q_input_{marca_activa}_{mes_sel}",
    )
    q_col2.write("")
    q_col2.write("")
    if q_col2.button("✨ Preguntar a IA", type="primary", use_container_width=True, key=f"ia_q_btn_{marca_activa}_{mes_sel}"):
        if pregunta_usuario.strip():
            prompt_seleccionado = pregunta_usuario.strip()

    clave_sesion_resp = f"resp_ia_resultados_{marca_activa}_{mes_sel}"

    if prompt_seleccionado:
        top_ads_txt = "Sin datos de anuncios individuales."
        if contenidos:
            df_c = pd.DataFrame(contenidos).sort_values(by=["Resultados", "Impresiones"], ascending=False)
            top_ads_txt = "\n".join([
                f"- [{r.get('Red', 'Meta')}] {r['Nombre del Anuncio']} ({r['Conjunto']}): {r['Resultados']} res | CPR: ${r['Costo / Res.']:.2f} | Imp: {r['Impresiones']:,}"
                for _, r in df_c.head(10).iterrows()
            ])

        vendedores_txt = "No aplica o sin datos."
        if vendedores:
            vendedores_txt = "\n".join([
                f"- {v['Vendedor']}: {v['Vendidos']} vendidos de {v['Asignados / Asistidos']} asistidos ({v['Efectividad (%)']}%)"
                for v in vendedores
            ])

        hist_txt = "Sin historial previo guardado."
        if hist_marca:
            meses_ord = sorted(list(hist_marca.keys()), key=_clave_orden_mes)
            hist_txt = "\n".join([
                f"- {m}: Leads={int(hist_marca[m].get('Resultados', 0))}, Citas={int(hist_marca[m].get('Citas', 0))}, Ventas={int(hist_marca[m].get('Ventas', 0))}, Inv=${hist_marca[m].get('Inversion', 0):,.2f}, CPL=${hist_marca[m].get('CPL', 0):.2f}, CAC=${hist_marca[m].get('CAC', 0):.2f}"
                for m in meses_ord
            ])

        prompt_completo = f"""
Actúa como Director de Estrategia de Marketing Digital, Tráfico Pago y Analítica Comercial en México.
Marca analizada: **{marca_activa}** | Periodo: **{mes_sel}**.

=== DATOS REALES DEL PERIODO ===
- Alcance: {int(embudo.get('Alcance', 0)):,}
- Impresiones: {int(embudo.get('Impresiones', 0)):,}
- Resultados / Leads: {int(embudo.get('Resultados (WhatsApp)', 0)):,}
- Citas Asistidas: {int(embudo.get('Citas Asistidas', 0)):,}
- Ventas Concretadas: {int(embudo.get('Ventas Concretadas', 0)):,}
- Inversión Publicitaria: ${costos.get('Inversion', 0):,.2f} MXN
- Costo por Lead (CPL): ${costos.get('CPL', 0):,.2f} MXN
- Costo por Cita (CPAC): ${costos.get('CPAC', 0):,.2f} MXN
- CAC Publicitario (Por Venta): ${costos.get('CAC', 0):,.2f} MXN
- Salud de Inversión: {score_salud}/100
- Comparativa vs Mercado: {justif_mercado}

=== RENDIMIENTO DE ANUNCIOS / PUBLICACIONES ===
{top_ads_txt}

=== RENDIMIENTO DE ASESORES ===
{vendedores_txt}

=== HISTORIAL ANUAL ===
{hist_txt}

=== PREGUNTA ===
"{prompt_seleccionado}"

Responde directo, sin relleno, citando los números reales de la marca y dando acciones inmediatas.
"""
        try:
            with st.spinner("Analizando métricas con IA..."):
                client = genai.Client(api_key=api_key)
                resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt_completo)
                st.session_state[clave_sesion_resp] = {"pregunta": prompt_seleccionado, "respuesta": resp.text}
        except Exception as e:
            st.error(f"Error al consultar la IA: {e}")

    if clave_sesion_resp in st.session_state:
        data_ia = st.session_state[clave_sesion_resp]
        with st.container(border=True):
            st.caption(f"💬 **Consulta:** *{data_ia['pregunta']}*")
            st.markdown(data_ia["respuesta"])


# =============================================================================
# GENERADOR DE KPI DASHBOARD DE 1 HOJA (DESCARGABLE)
# =============================================================================
def _generar_html_kpi_dashboard(marca_activa, mes_etiqueta, embudo, costos, score, estado_salud, justif_mercado, vendedores, contenidos):
    alcance = int(embudo.get("Alcance", 0))
    leads = int(embudo.get("Resultados (WhatsApp)", 0))
    citas = int(embudo.get("Citas Asistidas", 0))
    ventas = int(embudo.get("Ventas Concretadas", 0))
    inversion = float(costos.get("Inversion", 0.0))
    cpl = float(costos.get("CPL", 0.0))
    cpac = float(costos.get("CPAC", 0.0))
    cac = float(costos.get("CAC", 0.0))
    ef_cierre = (ventas / citas * 100) if citas > 0 else 0.0

    top_ads_html = ""
    if contenidos:
        df_top = sorted(contenidos, key=lambda x: x.get("Resultados", 0), reverse=True)[:5]
        max_res = max((a.get("Resultados", 0) for a in df_top), default=1) or 1
        for ad in df_top:
            res_val = int(ad.get("Resultados", 0))
            cpr_val = float(ad.get("Costo / Res.", 0))
            pct_bar = int((res_val / max_res) * 100)
            top_ads_html += f"""
            <tr>
                <td style="font-weight:600; color:#1E293B;">{ad.get('Nombre del Anuncio', '')[:32]}</td>
                <td style="text-align:right; font-weight:700;">{res_val:,}</td>
                <td style="width:110px;">
                    <div style="background:#E2E8F0; border-radius:99px; height:8px; width:100%;">
                        <div style="background:#0D9488; height:8px; border-radius:99px; width:{pct_bar}%;"></div>
                    </div>
                </td>
                <td style="text-align:right; color:#475569;">${cpr_val:,.2f}</td>
            </tr>
            """
    else:
        top_ads_html = "<tr><td colspan='4' style='color:#64748B; text-align:center;'>Sin detalle de anuncios en este periodo</td></tr>"

    if vendedores:
        bloque_der_titulo = "EFECTIVIDAD DE ASESORES (META 50%)"
        filas_v = ""
        for v in vendedores[:5]:
            ef_v = v.get("Efectividad (%)", 0)
            color_v = "#10B981" if ef_v >= 50 else "#EF4444"
            filas_v += f"""
            <div style="display:flex; justify-content:space-between; align-items:center; padding:6px 0; border-bottom:1px solid #F1F5F9; font-size:12px;">
                <span style="font-weight:600;">{v['Vendedor']}</span>
                <span style="color:#64748B;">{v['Vendidos']}/{v['Asignados / Asistidos']} cierres</span>
                <span style="font-weight:800; color:{color_v};">{ef_v:.1f}%</span>
            </div>
            """
        bloque_der_html = filas_v
    else:
        bloque_der_titulo = "COSTOS UNITARIOS Y RENTABILIDAD"
        bloque_der_html = f"""
        <div style="padding:10px 0; border-bottom:1px solid #F1F5F9; display:flex; justify-content:space-between;">
            <span style="color:#475569;">Costo por Lead (CPL)</span>
            <strong style="color:#0F172A; font-size:15px;">${cpl:,.2f}</strong>
        </div>
        <div style="padding:10px 0; border-bottom:1px solid #F1F5F9; display:flex; justify-content:space-between;">
            <span style="color:#475569;">Costo por Cita (CPAC)</span>
            <strong style="color:#0F172A; font-size:15px;">${cpac:,.2f}</strong>
        </div>
        <div style="padding:10px 0; display:flex; justify-content:space-between;">
            <span style="color:#475569;">CAC Publicitario</span>
            <strong style="color:#0D9488; font-size:16px;">${cac:,.2f}</strong>
        </div>
        """

    w_alc = 100
    w_lea = max(18, int((leads / alcance) * 100)) if alcance > 0 else 65
    w_cit = max(14, int((citas / leads) * 80)) if leads > 0 else 40
    w_ven = max(10, int((ventas / leads) * 70)) if leads > 0 else 25
    mejor_anuncio = sorted(contenidos, key=lambda x: x.get("Resultados", 0), reverse=True)[0]["Nombre del Anuncio"] if contenidos else "N/A"
    vendedores_meta = sum(1 for v in vendedores if v.get("Efectividad (%)", 0) >= 50)
    pct_vendedores_ok = int((vendedores_meta / len(vendedores)) * 100) if vendedores else int(min(ef_cierre * 2, 100))

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
    <meta charset="UTF-8">
    <title>KPI Dashboard - {marca_activa} ({mes_etiqueta})</title>
    <style>
        * {{ box-sizing: border-box; }}
        body {{ background-color: #E2E8F0; font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; margin: 0; padding: 20px; color: #1E293B; }}
        .page {{ max-width: 1080px; margin: 0 auto; background: #FFFFFF; border-radius: 16px; padding: 28px 34px; box-shadow: 0 10px 30px rgba(15,23,42,0.12); }}
        .header-top {{ display: flex; justify-content: space-between; align-items: center; margin-bottom: 22px; border-bottom: 2px solid #F1F5F9; padding-bottom: 16px; }}
        .title-block h1 {{ margin: 0; font-size: 30px; font-weight: 900; color: #0F766E; }}
        .title-block .sub {{ font-size: 13px; font-weight: 700; color: #334155; margin-top: 4px; }}
        .kpi-grid-6 {{ display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; margin-bottom: 20px; }}
        .kpi-card {{ border: 1px solid #E2E8F0; border-radius: 12px; padding: 12px; background: #FFFFFF; }}
        .kpi-lbl {{ font-size: 9.5px; font-weight: 700; color: #64748B; text-transform: uppercase; }}
        .kpi-num {{ font-size: 19px; font-weight: 800; color: #0F172A; margin-top: 4px; }}
        .mid-grid {{ display: grid; grid-template-columns: 1fr 1.25fr 1fr; gap: 16px; margin-bottom: 18px; }}
        .panel {{ border: 1px solid #E2E8F0; border-radius: 12px; padding: 14px 16px; background: #FFFFFF; }}
        .panel-title {{ font-size: 11px; font-weight: 800; color: #0F172A; text-transform: uppercase; border-left: 4px solid #0F766E; padding-left: 8px; margin-bottom: 12px; }}
        .funnel-step {{ margin-bottom: 8px; }}
        .funnel-meta {{ display: flex; justify-content: space-between; font-size: 11px; font-weight: 600; margin-bottom: 3px; }}
        .funnel-bar {{ height: 16px; border-radius: 6px; margin: 0 auto; }}
        .table-clean {{ width: 100%; border-collapse: collapse; font-size: 11.5px; }}
        .table-clean th {{ text-align: left; color: #64748B; font-size: 10px; padding-bottom: 6px; border-bottom: 1px solid #E2E8F0; }}
        .table-clean td {{ padding: 7px 4px; border-bottom: 1px solid #F1F5F9; }}
        .bot-grid {{ display: grid; grid-template-columns: 1.45fr 0.85fr; gap: 16px; }}
        .insights-row {{ display: grid; grid-template-columns: 1.4fr 1fr 1fr; gap: 10px; }}
        .insight-item {{ background: #F8FAFC; border-radius: 10px; padding: 10px; font-size: 10.5px; line-height: 1.4; }}
        .rings-row {{ display: flex; justify-content: space-around; align-items: center; padding-top: 6px; }}
        .ring-box {{ text-align: center; }}
        .ring {{ width: 66px; height: 66px; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: 0 auto 6px auto; font-weight: 800; font-size: 15px; }}
    </style>
    </head>
    <body>
    <div class="page">
        <div class="header-top">
            <div class="title-block">
                <h1>KPI DASHBOARD — RESULTADOS CAMPAÑAS</h1>
                <div class="sub">{marca_activa.upper()} &nbsp;|&nbsp; PERIODO: {mes_etiqueta}</div>
            </div>
        </div>
        <div class="kpi-grid-6">
            <div class="kpi-card"><div class="kpi-lbl">Inversión</div><div class="kpi-num">${inversion:,.0f}</div></div>
            <div class="kpi-card"><div class="kpi-lbl">Leads / Res.</div><div class="kpi-num">{leads:,}</div></div>
            <div class="kpi-card"><div class="kpi-lbl">Citas Asist.</div><div class="kpi-num">{citas:,}</div></div>
            <div class="kpi-card"><div class="kpi-lbl">Ventas</div><div class="kpi-num">{ventas:,}</div></div>
            <div class="kpi-card"><div class="kpi-lbl">CPL / CAC</div><div class="kpi-num">${(cac if cac > 0 else cpl):,.2f}</div></div>
            <div class="kpi-card"><div class="kpi-lbl">Salud Inv.</div><div class="kpi-num">{score}/100</div></div>
        </div>
        <div class="mid-grid">
            <div class="panel">
                <div class="panel-title">EMBUDO DE CONVERSIÓN</div>
                <div class="funnel-step"><div class="funnel-meta"><span>Alcance</span><span>{alcance:,}</span></div><div class="funnel-bar" style="width:{w_alc}%; background:#1E3A8A;"></div></div>
                <div class="funnel-step"><div class="funnel-meta"><span>Resultados (WhatsApp)</span><span>{leads:,}</span></div><div class="funnel-bar" style="width:{w_lea}%; background:#2563EB;"></div></div>
                <div class="funnel-step"><div class="funnel-meta"><span>Citas Asistidas</span><span>{citas:,}</span></div><div class="funnel-bar" style="width:{w_cit}%; background:#0D9488;"></div></div>
                <div class="funnel-step"><div class="funnel-meta"><span>Ventas Concretadas</span><span>{ventas:,}</span></div><div class="funnel-bar" style="width:{w_ven}%; background:#10B981;"></div></div>
            </div>
            <div class="panel">
                <div class="panel-title">CONTENIDO MÁS EFECTIVO (TOP ANUNCIOS)</div>
                <table class="table-clean"><thead><tr><th>Anuncio</th><th style="text-align:right;">Res.</th><th>Impacto</th><th style="text-align:right;">CPR</th></tr></thead><tbody>{top_ads_html}</tbody></table>
            </div>
            <div class="panel"><div class="panel-title">{bloque_der_titulo}</div>{bloque_der_html}</div>
        </div>
        <div class="bot-grid">
            <div class="panel">
                <div class="panel-title">KEY INSIGHTS &amp; JUSTIFICACIÓN DE MERCADO</div>
                <div class="insights-row">
                    <div class="insight-item"><strong style="color:#0F766E;">🩺 {estado_salud}</strong><br>{justif_mercado}</div>
                    <div class="insight-item"><strong style="color:#D97706;">🏆 Contenido Líder</strong><br>Mayor tracción: <strong>{mejor_anuncio[:35]}</strong>.</div>
                    <div class="insight-item"><strong style="color:#DC2626;">🎯 Costos</strong><br>CPL: <strong>${cpl:,.2f}</strong> &bull; CPAC: <strong>${cpac:,.2f}</strong> &bull; CAC: <strong>${cac:,.2f}</strong>.</div>
                </div>
            </div>
            <div class="panel">
                <div class="panel-title">GOALS PROGRESS</div>
                <div class="rings-row">
                    <div class="ring-box"><div class="ring" style="border:6px solid #0F766E; color:#0F766E;">{score}%</div><small>Salud Inv.</small></div>
                    <div class="ring-box"><div class="ring" style="border:6px solid #F59E0B; color:#D97706;">{ef_cierre:.0f}%</div><small>Cierre Cita→Venta</small></div>
                    <div class="ring-box"><div class="ring" style="border:6px solid #4F46E5; color:#4F46E5;">{pct_vendedores_ok}%</div><small>Meta Asesores</small></div>
                </div>
            </div>
        </div>
    </div>
    </body>
    </html>
    """


# =============================================================================
# RENDER PRINCIPAL: RESULTADOS CAMPAÑAS (MISMA JERARQUÍA Y ESTILO MÓDULO 3)
# =============================================================================
def render():
    db = st.session_state.db
    marca_activa = db.get("marca_activa", "General")

    st.subheader(f"📊 Resultados campañas — {marca_activa}")

    if not PLOTLY_INSTALLED:
        st.error("⚠️ Falta la librería gráfica 'plotly'. Ejecuta: `pip install plotly`")
        return

    # Estilos visuales idénticos al Módulo 3 (tarjetas + botones de prioridad verde/turquesa vs alternativa oscura)
    st.markdown(
        """
        <style>
        .m3-card {
            border: 1px solid rgba(255, 255, 255, 0.14);
            border-radius: 12px;
            padding: 16px;
            background-color: rgba(255, 255, 255, 0.02);
            min-height: 155px;
        }
        .m3-card-active {
            border: 1px solid #10f5d2;
            border-radius: 12px;
            padding: 16px;
            background-color: rgba(16, 245, 210, 0.04);
            min-height: 155px;
        }
        .m3-title {
            font-size: 20px;
            font-weight: 800;
            margin: 6px 0 8px 0;
        }
        .m3-badge-prox {
            display: inline-block;
            border: 1px solid #10f5d2;
            color: #10f5d2;
            border-radius: 8px;
            padding: 4px 10px;
            font-size: 12px;
            font-weight: 700;
            margin-top: 6px;
        }
        /* Botones de prioridad en verde/turquesa (#10f5d2) como Módulo 3 */
        div[data-testid="stButton"] button[kind="secondary"] {
            border: 1px solid #10f5d2 !important;
            background-color: rgba(16, 245, 210, 0.08) !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            font-weight: 700 !important;
        }
        div[data-testid="stButton"] button[kind="secondary"]:hover {
            background-color: rgba(16, 245, 210, 0.18) !important;
        }
        /* Último botón (Importar Excel / Sheets) en oscuro apagado como Módulo 3 */
        div[data-testid="column"]:last-child div[data-testid="stButton"] button[kind="secondary"] {
            border: 1px solid rgba(255, 255, 255, 0.16) !important;
            background-color: rgba(255, 255, 255, 0.04) !important;
            color: #E2E8F0 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    cfg = db.setdefault("config_resultados", {})
    cfg.setdefault("por_marca", {})
    cfg.setdefault("historial_anual", {})
    cfg.setdefault("ads_data_app", {})
    cfg.setdefault("crm_manual_mes", {})

    cfg_marca = cfg["por_marca"].setdefault(marca_activa, {
        "tab_activa": "app",
        "ad_account_id": "",
        "webhook_url": "",
        "webhook_motor": "Make",
        "sheet_url": "",
        "hoja_principal": "",
        "hoja_secundaria": "",
        "mapeo_columnas": {},
    })
    crm_manual_marca = cfg["crm_manual_mes"].setdefault(marca_activa, {})

    # =========================================================================
    # 1. TARJETAS DE ESTADO VINCULADAS AL MÓDULO 3
    # =========================================================================
    creds_m3 = _leer_integraciones_modulo3(db, marca_activa)
    tiene_meta_token = bool(creds_m3.get("meta_token"))
    tiene_fb = bool(creds_m3.get("fb_page_id")) or tiene_meta_token
    tiene_ig = bool(creds_m3.get("ig_business_id")) or tiene_meta_token

    st.markdown("### 🌐 Integraciones de Redes y Plataformas (Vinculado con Módulo 3)")
    st.caption("Las llaves, tokens e IDs configurados en el **Módulo 3** se heredan automáticamente aquí sin volver a capturarlos.")

    t1, t2, t3, t4, t5 = st.columns(5)

    with t1:
        clase_fb = "m3-card-active" if tiene_fb else "m3-card"
        st.markdown(
            f"""
            <div class="{clase_fb}">
                <div>📘</div>
                <div class="m3-title">Facebook</div>
                <div style="font-size:13px; color:#cbd5e1;">{'🟢 Vinculado (Módulo 3)' if tiene_fb else '🟡 Pendiente en Módulo 3'}</div>
                <div style="font-size:11px; color:#94a3b8; margin-top:4px;">{('Page ID: ' + creds_m3['fb_page_id']) if creds_m3.get('fb_page_id') else 'Meta Ads & Page'}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with t2:
        clase_ig = "m3-card-active" if tiene_ig else "m3-card"
        st.markdown(
            f"""
            <div class="{clase_ig}">
                <div>📸</div>
                <div class="m3-title">Instagram</div>
                <div style="font-size:13px; color:#cbd5e1;">{'🟢 Vinculado (Módulo 3)' if tiene_ig else '🟡 Pendiente en Módulo 3'}</div>
                <div style="font-size:11px; color:#94a3b8; margin-top:4px;">{('IG ID: ' + creds_m3['ig_business_id']) if creds_m3.get('ig_business_id') else 'Meta Ads & IG Business'}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with t3:
        st.markdown(
            """
            <div class="m3-card">
                <div>🎵</div>
                <div class="m3-title">TikTok</div>
                <div style="font-size:12px; color:#facc15;">🚧 Próximamente</div>
                <div class="m3-badge-prox">🔑 Portal TikTok</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with t4:
        st.markdown(
            """
            <div class="m3-card">
                <div>▶️</div>
                <div class="m3-title">YouTube</div>
                <div style="font-size:12px; color:#facc15;">🚧 Próximamente</div>
                <div class="m3-badge-prox">🔑 Google Cloud</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with t5:
        st.markdown(
            """
            <div class="m3-card">
                <div>🎯</div>
                <div class="m3-title">Google Ads</div>
                <div style="font-size:12px; color:#facc15;">🚧 Próximamente</div>
                <div class="m3-badge-prox">🔑 API Center</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown("---")

    # =========================================================================
    # 2. BOTONERA DE PRIORIDADES (MISMO DISEÑO EXACTO DEL MÓDULO 3)
    #    Prioridad 1 y 2 en verde/turquesa | Última prioridad: Importar Excel / Sheets
    # =========================================================================
    nav1, nav2, nav3 = st.columns([1.35, 1.35, 1.30])

    if nav1.button("🔗 Directo desde la App", use_container_width=True, key=f"m5_nav_app_{marca_activa}"):
        cfg_marca["tab_activa"] = "app"
        guardar_datos(db)

    if nav2.button("⚡ Make / n8n Webhook", use_container_width=True, key=f"m5_nav_wh_{marca_activa}"):
        cfg_marca["tab_activa"] = "webhook"
        guardar_datos(db)

    if nav3.button("📊 Importar Excel / Sheets", use_container_width=True, key=f"m5_nav_import_{marca_activa}"):
        cfg_marca["tab_activa"] = "importar"
        guardar_datos(db)

    st.caption(
        "🟢 **Flujo recomendado (Sincronización directa):** Conecta tus redes en Módulo 3 y usa **Directo desde la App** o **Make / n8n Webhook**. &nbsp;|&nbsp; "
        "⚫ **Alternativa externa:** **Importar Excel / Sheets**."
    )

    tab_actual = cfg_marca.get("tab_activa", "app")

    # Selector de periodo común
    hoy = date.today()
    p_c1, p_c2 = st.columns([1.3, 3.7])
    periodo_tipo = p_c1.selectbox(
        "Periodo de consulta:",
        ["Últimos 30 días", "Mes específico", "Día específico", "Rango personalizado"],
        key=f"m5_per_{marca_activa}",
    )

    if periodo_tipo == "Últimos 30 días":
        since_dt = hoy - timedelta(days=30)
        until_dt = hoy
        p_c2.write("")
        p_c2.caption(f"📅 Rango activo: del **{since_dt.strftime('%d/%m/%Y')}** al **{until_dt.strftime('%d/%m/%Y')}**")
    elif periodo_tipo == "Mes específico":
        cm1, cm2, _ = p_c2.columns([1.2, 1.0, 2.0])
        mes_nom = cm1.selectbox("Mes:", list(MESES_ES_MAP.keys()), index=hoy.month - 1, key=f"m5_mes_{marca_activa}")
        anio_num = cm2.number_input("Año:", min_value=2024, max_value=2030, value=hoy.year, key=f"m5_anio_{marca_activa}")
        m_idx = MESES_ES_MAP[mes_nom]
        since_dt = date(int(anio_num), m_idx, 1)
        until_dt = date(int(anio_num), m_idx, calendar.monthrange(int(anio_num), m_idx)[1])
    elif periodo_tipo == "Día específico":
        cd1, _ = p_c2.columns([1.4, 2.8])
        dia_sel = cd1.date_input("Fecha:", value=hoy - timedelta(days=1), key=f"m5_dia_{marca_activa}")
        since_dt = dia_sel
        until_dt = dia_sel
    else:
        cr1, cr2, _ = p_c2.columns([1.2, 1.2, 1.8])
        since_dt = cr1.date_input("Inicio:", value=hoy - timedelta(days=15), key=f"m5_rini_{marca_activa}")
        until_dt = cr2.date_input("Fin:", value=hoy, key=f"m5_rfin_{marca_activa}")

    since_s = since_dt.strftime("%Y-%m-%d")
    until_s = until_dt.strftime("%Y-%m-%d")

    # -------------------------------------------------------------------------
    # OPCIÓN 1 (PRIORIDAD): DIRECTO DESDE LA APP (APIs DEL MÓDULO 3)
    # -------------------------------------------------------------------------
    if tab_actual == "app":
        with st.container(border=True):
            st.markdown("#### 🔗 Sincronización Directa desde la App (Credenciales de Módulo 3)")
            if not tiene_meta_token:
                st.warning(
                    f"⚠️ Aún no has guardado el **Meta Graph Access Token** de **{marca_activa}** en el **Módulo 3**. "
                    "Ve al Módulo 3 → *Configuración Meta Business Suite (Facebook & Instagram)*, guárdalo ahí y regresa aquí."
                )
            else:
                cuentas_detectadas = _autodetectar_cuentas_publicitarias_meta(creds_m3["meta_token"])
                c_a1, c_a2 = st.columns([2.7, 1.3])

                if cuentas_detectadas:
                    opciones_acc = {f"{c.get('name', 'Cuenta')} ({c.get('id')})": c.get("id") for c in cuentas_detectadas}
                    etiquetas_acc = list(opciones_acc.keys())
                    guardada_id = cfg_marca.get("ad_account_id") or creds_m3.get("ad_account_id", "")
                    idx_acc = 0
                    for i, et in enumerate(etiquetas_acc):
                        if guardada_id and guardada_id in et:
                            idx_acc = i
                            break
                    sel_acc_lbl = c_a1.selectbox(
                        "Cuenta Publicitaria detectada con tu Token de Módulo 3:",
                        etiquetas_acc,
                        index=idx_acc,
                        key=f"m5_acc_auto_{marca_activa}",
                    )
                    acc_id_final = opciones_acc[sel_acc_lbl]
                else:
                    acc_id_final = c_a1.text_input(
                        "Ad Account ID (si corres anuncios pagados, opcional si solo usas orgánico):",
                        value=cfg_marca.get("ad_account_id") or creds_m3.get("ad_account_id", ""),
                        placeholder="Ej. act_123456789012345",
                        key=f"m5_acc_man_{marca_activa}",
                    )

                c_a2.write("")
                c_a2.write("")
                if c_a2.button("⬇️ Descargar Resultados", type="primary", use_container_width=True, key=f"m5_btn_app_{marca_activa}"):
                    cfg_marca["ad_account_id"] = acc_id_final.strip()
                    try:
                        with st.spinner("Extrayendo campañas y publicaciones desde Meta Graph API (Módulo 3)..."):
                            nuevos = []
                            if acc_id_final.strip():
                                nuevos.extend(_descargar_insights_meta_ads(acc_id_final.strip(), creds_m3["meta_token"], since_s, until_s))
                            if creds_m3.get("fb_page_id") or creds_m3.get("ig_business_id"):
                                nuevos.extend(
                                    _descargar_insights_organicos_fb_ig(
                                        creds_m3.get("fb_page_id", ""),
                                        creds_m3.get("ig_business_id", ""),
                                        creds_m3["meta_token"],
                                        since_s,
                                        until_s,
                                    )
                                )
                            previos = cfg["ads_data_app"].get(marca_activa, [])
                            mapa_u = {f"{r.get('RED')}|{r.get('TIPO')}|{r.get('FECHA')}|{r.get('ANUNCIO')}": r for r in previos}
                            for item in nuevos:
                                mapa_u[f"{item.get('RED')}|{item.get('TIPO')}|{item.get('FECHA')}|{item.get('ANUNCIO')}"] = item

                            cfg["ads_data_app"][marca_activa] = list(mapa_u.values())
                            guardar_datos(db)
                            st.success(f"✅ {len(nuevos)} registros descargados directamente para {marca_activa} ({since_s} al {until_s}).")
                            st.rerun()
                    except Exception as e:
                        st.error(f"Error al consultar Meta Graph API: {e}")

    # -------------------------------------------------------------------------
    # OPCIÓN 2 (PRIORIDAD): AUTOMATIZACIÓN EXTERNA (MAKE O N8N WEBHOOK)
    # -------------------------------------------------------------------------
    elif tab_actual == "webhook":
        with st.container(border=True):
            st.markdown("#### ⚡ Automatización Externa (Make o n8n Webhook)")
            st.caption(
                "Conecta tu propio escenario de **Make** o flujo de **n8n** para esta marca. "
                "La app enviará `{marca, since, until}` y, si tu webhook devuelve datos JSON, los estandariza y grafica automáticamente."
            )
            w1, w2, w3 = st.columns([1.1, 2.7, 1.2])
            motor_sel = w1.selectbox(
                "Plataforma:",
                ["Make", "n8n"],
                index=0 if cfg_marca.get("webhook_motor", "Make") == "Make" else 1,
                key=f"m5_wh_motor_{marca_activa}",
            )
            wh_url_in = w2.text_input(
                f"URL del Webhook ({motor_sel}):",
                value=cfg_marca.get("webhook_url", ""),
                placeholder="https://hook.us1.make.com/... o https://tu-instancia.n8n.cloud/webhook/...",
                key=f"m5_wh_url_{marca_activa}",
            )
            w3.write("")
            w3.write("")
            if w3.button(f"⚡ Ejecutar {motor_sel}", type="primary", use_container_width=True, key=f"m5_wh_run_{marca_activa}"):
                cfg_marca["webhook_motor"] = motor_sel
                cfg_marca["webhook_url"] = wh_url_in.strip()
                guardar_datos(db)
                if not wh_url_in.strip():
                    st.warning("Pega primero la URL de tu Webhook de Make o n8n.")
                else:
                    try:
                        with st.spinner(f"Conectando con {motor_sel}..."):
                            resp = requests.post(
                                wh_url_in.strip(),
                                json={
                                    "marca": marca_activa,
                                    "since": since_s,
                                    "until": until_s,
                                    "fb_page_id": creds_m3.get("fb_page_id", ""),
                                    "ig_business_id": creds_m3.get("ig_business_id", ""),
                                },
                                timeout=25,
                            )
                            resp.raise_for_status()
                            try:
                                payload = resp.json()
                                lista_regs = payload if isinstance(payload, list) else payload.get("data", [])
                                if isinstance(lista_regs, list) and lista_regs:
                                    df_wh = pd.DataFrame(lista_regs)
                                    mapeo_wh = _detectar_mapeo_columnas(df_wh)
                                    norm_regs, _ = _estandarizar_dataframe_a_registros(
                                        df_wh, mapeo_wh, fallback_fecha=since_s, fuente_lbl=motor_sel
                                    )
                                    cfg["ads_data_app"][marca_activa] = norm_regs
                                    guardar_datos(db)
                                    st.success(f"✅ {motor_sel} devolvió {len(norm_regs)} registros estandarizados y graficados.")
                                    st.rerun()
                            except Exception:
                                pass
                            st.success(f"✅ Escenario {motor_sel} disparado correctamente (HTTP {resp.status_code}).")
                    except Exception as e:
                        st.error(f"Error al ejecutar webhook de {motor_sel}: {e}")

    # -------------------------------------------------------------------------
    # OPCIÓN 3 (ÚLTIMA PRIORIDAD — UNIFICADA): IMPORTAR EXCEL (.xlsx) O GOOGLE SHEETS
    # -------------------------------------------------------------------------
    else:
        with st.container(border=True):
            st.markdown("### 📊 Importar Resultados desde Excel (.xlsx) o Google Sheets")
            st.info(
                "Opción alternativa: Úsala si un cliente o colaborador externo ya tiene su reporte armado en hoja de cálculo "
                "(sin importar el orden de sus columnas). Para máxima velocidad y control, se recomienda el flujo directo en verde."
            )

            col_imp_izq, col_imp_der = st.columns(2)

            # MITAD IZQUIERDA: SUBIR EXCEL / CSV
            with col_imp_izq:
                archivo_subido = st.file_uploader(
                    "Subir archivo Excel (.xlsx) o CSV:",
                    type=["xlsx", "xls", "csv"],
                    key=f"m5_uploader_{marca_activa}",
                )
                st.download_button(
                    label="📥 Descargar Plantilla Estándar (.xlsx)",
                    data=_generar_plantilla_excel_bytes(),
                    file_name="Plantilla_Resultados_Estandar.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )

            # MITAD DERECHA: GOOGLE SHEETS
            with col_imp_der:
                sheet_url_in = st.text_input(
                    "O pega el enlace de Google Sheets (compartido como lector):",
                    value=cfg_marca.get("sheet_url", ""),
                    placeholder="https://docs.google.com/spreadsheets/d/...",
                    key=f"m5_sh_url_{marca_activa}",
                )
                if st.button("🔄 Sincronizar Google Sheet", use_container_width=True, key=f"m5_sh_save_{marca_activa}"):
                    cfg_marca["sheet_url"] = sheet_url_in.strip()
                    guardar_datos(db)
                    st.cache_data.clear()
                    st.rerun()

                sid_ui = _extraer_sheet_id(cfg_marca.get("sheet_url", ""))
                if sid_ui:
                    mapa_p = _obtener_mapa_pestanas(sid_ui)
                    lista_p = list(mapa_p.keys()) + ["(Ninguna)", "✍️ Escribir manualmente..."]
                    hs1, hs2 = st.columns(2)
                    h1_act = cfg_marca.get("hoja_principal", "")
                    idx1 = lista_p.index(h1_act) if h1_act in lista_p else 0
                    sel1 = hs1.selectbox("Pestaña 1:", lista_p, index=idx1, key=f"m5_sh_h1_{marca_activa}")
                    val_h1 = hs1.text_input("Nombre pestaña 1:", value=h1_act, key=f"m5_sh_t1_{marca_activa}") if sel1.startswith("✍️") else ("" if sel1 == "(Ninguna)" else sel1)

                    h2_act = cfg_marca.get("hoja_secundaria", "(Ninguna)")
                    idx2 = lista_p.index(h2_act) if h2_act in lista_p else (len(lista_p) - 2)
                    sel2 = hs2.selectbox("Pestaña 2 (Opcional):", lista_p, index=idx2, key=f"m5_sh_h2_{marca_activa}")
                    val_h2 = hs2.text_input("Nombre pestaña 2:", value=h2_act, key=f"m5_sh_t2_{marca_activa}") if sel2.startswith("✍️") else ("" if sel2 == "(Ninguna)" else sel2)

                    if val_h1 != cfg_marca.get("hoja_principal") or val_h2 != cfg_marca.get("hoja_secundaria"):
                        cfg_marca["hoja_principal"] = val_h1.strip()
                        cfg_marca["hoja_secundaria"] = val_h2.strip()
                        guardar_datos(db)

            # MAPEO UNIVERSAL CUANDO SE SUBE UN ARCHIVO EXCEL / CSV
            if archivo_subido is not None:
                try:
                    if archivo_subido.name.lower().endswith(".csv"):
                        df_excel = pd.read_csv(archivo_subido)
                    else:
                        xl_file = pd.ExcelFile(archivo_subido)
                        hoja_xl = xl_file.sheet_names[0]
                        if len(xl_file.sheet_names) > 1:
                            hoja_xl = st.selectbox("Pestaña del Excel a importar:", xl_file.sheet_names, key=f"m5_xl_sheet_{marca_activa}")
                        df_excel = xl_file.parse(hoja_xl)

                    df_excel = df_excel.dropna(how="all")
                    cols_archivo = ["(Ninguna)"] + [str(c) for c in df_excel.columns]
                    mapeo_detectado = _detectar_mapeo_columnas(df_excel, cfg_marca.get("mapeo_columnas", {}))

                    with st.expander("🧩 Estandarizador de Columnas (Auto-detectado • Se guarda para esta marca)", expanded=True):
                        st.caption("Verifica qué columna de tu archivo corresponde a cada métrica. Una vez procesado, la app recordará el formato de este cliente.")
                        mapeo_final = {}
                        campos_lista = list(ESQUEMA_ESTANDAR.keys())
                        for i in range(0, len(campos_lista), 3):
                            cols_ui = st.columns(3)
                            for j in range(3):
                                if i + j < len(campos_lista):
                                    campo_k = campos_lista[i + j]
                                    val_def = mapeo_detectado.get(campo_k, "(Ninguna)")
                                    idx_def = cols_archivo.index(val_def) if val_def in cols_archivo else 0
                                    mapeo_final[campo_k] = cols_ui[j].selectbox(
                                        ETIQUETAS_CAMPOS_STD[campo_k],
                                        cols_archivo,
                                        index=idx_def,
                                        key=f"m5_map_{marca_activa}_{campo_k}",
                                    )

                        b_imp1, b_imp2 = st.columns([2, 3])
                        reemplazar_prev = b_imp2.checkbox("Reemplazar datos anteriores de esta marca", value=True, key=f"m5_rep_{marca_activa}")
                        if b_imp1.button("✅ Procesar y Graficar Excel", type="primary", use_container_width=True, key=f"m5_proc_xl_{marca_activa}"):
                            cfg_marca["mapeo_columnas"] = mapeo_final
                            regs_nuevos, asesores_xl = _estandarizar_dataframe_a_registros(
                                df_excel, mapeo_final, fallback_fecha=since_s, fuente_lbl="Excel / CSV"
                            )
                            if not regs_nuevos:
                                st.warning("No se encontraron filas con valores numéricos. Revisa el mapeo de columnas.")
                            else:
                                if reemplazar_prev:
                                    cfg["ads_data_app"][marca_activa] = regs_nuevos
                                else:
                                    cfg["ads_data_app"][marca_activa] = cfg["ads_data_app"].get(marca_activa, []) + regs_nuevos

                                df_r_xl = pd.DataFrame(regs_nuevos)
                                for mes_k, grp_m in df_r_xl.groupby("MES"):
                                    et_m = _mes_key_a_etiqueta(mes_k)
                                    c_sum = int(grp_m["CITAS_ROW"].sum()) if "CITAS_ROW" in grp_m.columns else 0
                                    v_sum = int(grp_m["VENTAS_ROW"].sum()) if "VENTAS_ROW" in grp_m.columns else 0
                                    if c_sum > 0 or v_sum > 0 or et_m in asesores_xl:
                                        crm_m = crm_manual_marca.setdefault(et_m, {"citas": 0, "ventas": 0, "vendedores": []})
                                        if c_sum > 0:
                                            crm_m["citas"] = c_sum
                                        if v_sum > 0:
                                            crm_m["ventas"] = v_sum
                                        if et_m in asesores_xl:
                                            lista_v_xl = []
                                            for nom_a, vals_a in asesores_xl[et_m].items():
                                                ef_a = round((vals_a["vend"] / vals_a["asist"]) * 100, 1) if vals_a["asist"] > 0 else 0.0
                                                lista_v_xl.append({
                                                    "Vendedor": nom_a,
                                                    "Asignados / Asistidos": vals_a["asist"],
                                                    "Vendidos": vals_a["vend"],
                                                    "Efectividad (%)": ef_a,
                                                    "Cumple Meta 50%": "✅ Sí" if ef_a >= 50.0 else "⚠️ Bajo Meta",
                                                })
                                            crm_m["vendedores"] = lista_v_xl

                                guardar_datos(db)
                                st.success(f"✅ {len(regs_nuevos)} filas estandarizadas y graficadas correctamente.")
                                st.rerun()
                except Exception as e:
                    st.error(f"Error al leer el archivo: {e}")

    # =========================================================================
    # 3. CONSOLIDACIÓN DE DATOS POR MES Y RENDERIZADO DE GRÁFICAS
    # =========================================================================
    registros_app = cfg.get("ads_data_app", {}).get(marca_activa, [])

    datos_sheets_embudo = {}
    datos_sheets_cont = {}
    sid_activo = _extraer_sheet_id(cfg_marca.get("sheet_url", ""))
    if sid_activo and tab_actual == "importar":
        try:
            if cfg_marca.get("hoja_principal"):
                df_p1 = _descargar_hoja_cruda(sid_activo, cfg_marca["hoja_principal"])
                datos_sheets_embudo = _extraer_datos_hoja_embudo_comercial(df_p1)
                if not datos_sheets_embudo:
                    datos_sheets_cont = _extraer_datos_hoja_contenido(df_p1, marca_activa)
                if not datos_sheets_embudo and not datos_sheets_cont and len(df_p1) > 1:
                    df_tabla_sh = df_p1.iloc[1:].copy()
                    df_tabla_sh.columns = [str(c) for c in df_p1.iloc[0]]
                    mapeo_sh = _detectar_mapeo_columnas(df_tabla_sh, cfg_marca.get("mapeo_columnas", {}))
                    regs_sh, _ = _estandarizar_dataframe_a_registros(
                        df_tabla_sh, mapeo_sh, fallback_fecha=since_s, fuente_lbl="Google Sheets"
                    )
                    if regs_sh:
                        registros_app = regs_sh
            if cfg_marca.get("hoja_secundaria"):
                df_p2 = _descargar_hoja_cruda(sid_activo, cfg_marca["hoja_secundaria"])
                datos_sheets_cont = _extraer_datos_hoja_contenido(df_p2, marca_activa)
        except Exception as e:
            st.warning(f"No se pudo leer la hoja de cálculo: {e}")

    meses_unificados = {}

    if registros_app:
        df_app = pd.DataFrame(registros_app)
        for mes_k, grp in df_app.groupby("MES"):
            etiqueta_m = _mes_key_a_etiqueta(mes_k)
            grp_pauta = grp[grp["TIPO"] == "Pauta (Ads)"] if "TIPO" in grp.columns and (grp["TIPO"] == "Pauta (Ads)").any() else grp
            if "ES_WA" in grp_pauta.columns and grp_pauta["ES_WA"].any():
                grp_embudo = grp_pauta[grp_pauta["ES_WA"] == True]
            else:
                grp_embudo = grp_pauta

            imp_tot = float(grp_embudo["IMPRESIONES"].sum())
            alc_tot = float(grp_embudo["ALCANCE"].sum())
            res_tot = float(grp_embudo["RESULTADOS"].sum())
            inv_tot = float(grp_embudo["GASTO"].sum())

            crm_m = crm_manual_marca.get(etiqueta_m, {})
            sh_m = datos_sheets_embudo.get(etiqueta_m, {})

            citas_val = float(crm_m.get("citas", sh_m.get("embudo", {}).get("Citas Asistidas", 0)))
            ventas_val = float(crm_m.get("ventas", sh_m.get("embudo", {}).get("Ventas Concretadas", 0)))
            vendedores_val = crm_m.get("vendedores", sh_m.get("vendedores", []))

            cpl_val = round(inv_tot / res_tot, 2) if res_tot > 0 else 0.0
            cpac_val = round(inv_tot / citas_val, 2) if citas_val > 0 else 0.0
            cac_val = round(inv_tot / ventas_val, 2) if ventas_val > 0 else 0.0

            ads_grp = grp.groupby(["RED", "CAMPANA", "CONJUNTO", "ANUNCIO", "ES_WA"], as_index=False).agg(
                Resultados=("RESULTADOS", "sum"),
                Impresiones=("IMPRESIONES", "sum"),
                Alcance=("ALCANCE", "sum"),
                Gasto=("GASTO", "sum"),
            )
            ads_grp["Costo / Res."] = ads_grp.apply(
                lambda r: round(r["Gasto"] / r["Resultados"], 2) if r["Resultados"] > 0 else 0.0, axis=1
            )
            ads_grp = ads_grp.sort_values(by=["Resultados", "Impresiones"], ascending=False)

            contenidos_lista = [
                {
                    "Red": r["RED"],
                    "Nombre del Anuncio": r["ANUNCIO"],
                    "Conjunto": r["CONJUNTO"],
                    "Resultados": int(r["Resultados"]),
                    "Costo / Res.": float(r["Costo / Res."]),
                    "Impresiones": int(r["Impresiones"]),
                    "Alcance": int(r["Alcance"]),
                    "ES_WA": bool(r["ES_WA"]),
                }
                for _, r in ads_grp.iterrows()
            ]

            meses_unificados[etiqueta_m] = {
                "embudo": {
                    "Impresiones": imp_tot,
                    "Alcance": alc_tot,
                    "Resultados (WhatsApp)": res_tot,
                    "Citas Asistidas": citas_val,
                    "Ventas Concretadas": ventas_val,
                },
                "costos": {
                    "Inversion": inv_tot,
                    "CPL": cpl_val,
                    "CPAC": cpac_val,
                    "CAC": cac_val,
                },
                "vendedores": vendedores_val,
                "contenidos": contenidos_lista,
                "df_raw_mes": grp,
            }

    todas_etiquetas_sh = set(list(datos_sheets_embudo.keys()) + list(datos_sheets_cont.keys()))
    for et_m in todas_etiquetas_sh:
        if et_m not in meses_unificados:
            d_emb = datos_sheets_embudo.get(et_m, datos_sheets_cont.get(et_m, {}))
            d_con = datos_sheets_cont.get(et_m, {})
            meses_unificados[et_m] = {
                "embudo": d_emb.get("embudo", {"Impresiones": 0, "Alcance": 0, "Resultados (WhatsApp)": 0, "Citas Asistidas": 0, "Ventas Concretadas": 0}),
                "costos": d_emb.get("costos", {"Inversion": 0, "CPL": 0, "CPAC": 0, "CAC": 0}),
                "vendedores": d_emb.get("vendedores", []),
                "contenidos": d_con.get("contenidos", []),
                "df_raw_mes": None,
            }

    st.markdown("---")

    if meses_unificados:
        meses_ordenados = sorted(list(meses_unificados.keys()), key=_clave_orden_mes)

        top_c1, top_c2, top_c3 = st.columns([2.0, 1.5, 1.5])
        mes_sel = top_c1.selectbox(
            "Mes del Reporte:",
            meses_ordenados,
            index=len(meses_ordenados) - 1,
            key=f"m5_sel_mes_{marca_activa}",
        )

        bloque_actual = meses_unificados[mes_sel]
        embudo = bloque_actual["embudo"]
        costos = bloque_actual["costos"]
        vendedores = bloque_actual["vendedores"]
        contenidos_mes = bloque_actual["contenidos"]

        score_salud, estado_salud, justif_mercado, bench = _calcular_salud_inversion(
            embudo, costos, marca_nombre=marca_activa
        )

        top_c2.write("")
        top_c2.write("")
        if top_c2.button("💾 Guardar en Comparativa Anual", type="primary", use_container_width=True, key=f"m5_save_hist_{marca_activa}_{mes_sel}"):
            hist_marca = cfg["historial_anual"].setdefault(marca_activa, {})
            for m_lbl, m_data in meses_unificados.items():
                sc, _, _, _ = _calcular_salud_inversion(m_data["embudo"], m_data["costos"], marca_nombre=marca_activa)
                hist_marca[m_lbl] = {
                    "mes_reporte": m_lbl,
                    "Alcance": m_data["embudo"].get("Alcance", 0),
                    "Resultados": m_data["embudo"].get("Resultados (WhatsApp)", 0),
                    "Citas": m_data["embudo"].get("Citas Asistidas", 0),
                    "Ventas": m_data["embudo"].get("Ventas Concretadas", 0),
                    "Inversion": m_data["costos"].get("Inversion", 0),
                    "CPL": m_data["costos"].get("CPL", 0),
                    "CPAC": m_data["costos"].get("CPAC", 0),
                    "CAC": m_data["costos"].get("CAC", 0),
                    "Salud": sc,
                }
            guardar_datos(db)
            st.success(f"Guardados {len(meses_unificados)} mes(es) en la comparativa anual.")
            st.rerun()

        html_dash = _generar_html_kpi_dashboard(
            marca_activa, mes_sel, embudo, costos, score_salud, estado_salud, justif_mercado, vendedores, contenidos_mes
        )
        top_c3.write("")
        top_c3.write("")
        top_c3.download_button(
            label="📥 Descargar Dashboard (1 Hoja)",
            data=html_dash.encode("utf-8"),
            file_name=f"KPI_Dashboard_{marca_activa.replace(' ', '_')}_{mes_sel.replace(' ', '_')}.html",
            mime="text/html",
            use_container_width=True,
        )

        # KPIs principales
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Alcance", f"{int(embudo['Alcance']):,}")
        k2.metric("Resultados / Leads", f"{int(embudo['Resultados (WhatsApp)']):,}")
        k3.metric("Citas Asistidas", f"{int(embudo['Citas Asistidas']):,}")
        k4.metric("Ventas Concretadas", f"{int(embudo['Ventas Concretadas']):,}")
        k5.metric("Inversión Campañas", f"${costos['Inversion']:,.2f}")

        # Gráfica 1: Embudo + Salud
        g_r1_c1, g_r1_c2 = st.columns([1.25, 1.05])
        with g_r1_c1:
            _render_grafica_embudo(embudo, f"🔻 Embudo de Conversión — {mes_sel}")
        with g_r1_c2:
            _render_medidor_salud(score_salud, estado_salud, justif_mercado, embudo, costos, bench)

        # Captura directa de Cierre Comercial y Asesores en la App
        with st.expander(f"📝 Cierre Comercial y Asesores — {mes_sel} (Citas, Ventas y Meta 50%)", expanded=False):
            st.caption("Captura aquí citas asistidas, ventas concretadas y cierres por asesor para calcular CPAC, CAC y efectividad comercial.")
            crm_cur = crm_manual_marca.setdefault(mes_sel, {
                "citas": int(embudo.get("Citas Asistidas", 0)),
                "ventas": int(embudo.get("Ventas Concretadas", 0)),
                "vendedores": list(vendedores),
            })
            cm_c1, cm_c2, cm_c3 = st.columns([1.2, 1.2, 1.2])
            new_citas = cm_c1.number_input("Citas Asistidas:", min_value=0, value=int(crm_cur.get("citas", 0)), step=1, key=f"m5_cit_{marca_activa}_{mes_sel}")
            new_ventas = cm_c2.number_input("Ventas Concretadas:", min_value=0, value=int(crm_cur.get("ventas", 0)), step=1, key=f"m5_ven_{marca_activa}_{mes_sel}")
            cm_c3.write("")
            cm_c3.write("")
            if cm_c3.button("💾 Actualizar Cierre", key=f"m5_save_crm_{marca_activa}_{mes_sel}", use_container_width=True):
                crm_cur["citas"] = int(new_citas)
                crm_cur["ventas"] = int(new_ventas)
                guardar_datos(db)
                st.rerun()

            v1, v2, v3, v4 = st.columns([2.2, 1.1, 1.1, 1.0])
            v_nom = v1.text_input("Nombre del Asesor:", placeholder="Ej. Asesor 1", key=f"m5_vnom_{marca_activa}_{mes_sel}")
            v_asi = v2.number_input("Asistidos:", min_value=0, step=1, key=f"m5_vasi_{marca_activa}_{mes_sel}")
            v_ven = v3.number_input("Vendidos:", min_value=0, step=1, key=f"m5_vven_{marca_activa}_{mes_sel}")
            v4.write("")
            v4.write("")
            if v4.button("➕ Asesor", key=f"m5_add_v_{marca_activa}_{mes_sel}", use_container_width=True):
                if v_nom.strip():
                    ef_v = round((v_ven / v_asi) * 100, 1) if v_asi > 0 else 0.0
                    lista_v = crm_cur.setdefault("vendedores", [])
                    lista_v = [x for x in lista_v if x.get("Vendedor", "").lower() != v_nom.strip().lower()]
                    lista_v.append({
                        "Vendedor": v_nom.strip(),
                        "Asignados / Asistidos": int(v_asi),
                        "Vendidos": int(v_ven),
                        "Efectividad (%)": ef_v,
                        "Cumple Meta 50%": "✅ Sí" if ef_v >= 50.0 else "⚠️ Bajo Meta",
                    })
                    crm_cur["vendedores"] = lista_v
                    if sum(x["Asignados / Asistidos"] for x in lista_v) > 0:
                        crm_cur["citas"] = sum(x["Asignados / Asistidos"] for x in lista_v)
                        crm_cur["ventas"] = sum(x["Vendidos"] for x in lista_v)
                    guardar_datos(db)
                    st.rerun()

        # Gráfica 2: Costos
        st.markdown("---")
        _render_grafica_costos_barras(costos, f"💸 Costos Publicitarios y Rentabilidad — {mes_sel}")

        # Gráfica 3: Efectividad de Asesores
        if vendedores:
            st.markdown("---")
            st.markdown(f"#### 🏆 Efectividad de Asesores (Asignados vs Vendidos • Meta 50%) — {mes_sel}")
            _render_grafica_vendedores(vendedores)

        # Gráfica 4: Contenido Más Efectivo
        st.markdown("---")
        st.markdown(f"#### 🔥 Contenido Más Efectivo — {marca_activa} ({mes_sel})")
        _render_grafica_contenido_efectivo(contenidos_mes, marca_activa)

        # Consultor IA
        hist_actual_marca = cfg.get("historial_anual", {}).get(marca_activa, {})
        _render_consultor_ia_resultados(
            db, marca_activa, mes_sel, embudo, costos, vendedores, contenidos_mes, score_salud, justif_mercado, hist_actual_marca
        )

        # Comparativa Histórica Anual
        st.markdown("---")
        st.markdown(f"### 📅 Comparativa Histórica Anual — {marca_activa}")
        if not hist_actual_marca:
            st.info("Presiona **💾 Guardar en Comparativa Anual** arriba para acumular los meses y ver la evolución anual.")
        else:
            meses_ord = sorted(list(hist_actual_marca.keys()), key=_clave_orden_mes)
            df_hist = pd.DataFrame([hist_actual_marca[m] for m in meses_ord])

            h_c1, h_c2 = st.columns(2)
            with h_c1:
                fig_h_res = go.Figure()
                fig_h_res.add_trace(go.Bar(x=df_hist["mes_reporte"], y=df_hist["Resultados"], name="Leads / Res.", marker_color="#3B82F6", text=df_hist["Resultados"], textposition="auto"))
                if df_hist["Citas"].sum() > 0:
                    fig_h_res.add_trace(go.Bar(x=df_hist["mes_reporte"], y=df_hist["Citas"], name="Citas", marker_color="#F59E0B", text=df_hist["Citas"], textposition="auto"))
                if df_hist["Ventas"].sum() > 0:
                    fig_h_res.add_trace(go.Bar(x=df_hist["mes_reporte"], y=df_hist["Ventas"], name="Ventas", marker_color="#10B981", text=df_hist["Ventas"], textposition="auto"))
                fig_h_res.update_layout(title="📈 Evolución Mensual de Resultados", barmode="group", template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360)
                st.plotly_chart(fig_h_res, use_container_width=True)

            with h_c2:
                fig_h_cost = go.Figure()
                fig_h_cost.add_trace(go.Scatter(x=df_hist["mes_reporte"], y=df_hist["CPL"], mode="lines+markers+text", name="CPL ($)", text=[f"${v:.2f}" for v in df_hist["CPL"]], textposition="top center", line=dict(color="#10f5d2", width=3)))
                if df_hist["CAC"].sum() > 0:
                    fig_h_cost.add_trace(go.Scatter(x=df_hist["mes_reporte"], y=df_hist["CAC"], mode="lines+markers+text", name="CAC ($)", text=[f"${v:.2f}" for v in df_hist["CAC"]], textposition="top center", line=dict(color="#EF4444", width=3)))
                fig_h_cost.update_layout(title="💸 Tendencia Anual de Costos (CPL / CAC)", template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=360)
                st.plotly_chart(fig_h_cost, use_container_width=True)

            st.dataframe(df_hist, use_container_width=True, hide_index=True)

    else:
        st.info(
            f"Selecciona tu flujo arriba (**Directo desde la App**, **Make / n8n Webhook** o **Importar Excel / Sheets**) "
            f"y descarga o sube los datos de **{marca_activa}** para generar las gráficas."
        )