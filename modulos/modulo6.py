# modulos/modulo6.py
import io
import os
import re
import json
import uuid
from datetime import datetime
from PIL import Image, ImageDraw, ImageFont, ImageOps
import pandas as pd
import requests
import streamlit as st

try:
    import plotly.express as px
    PLOTLY_INSTALLED = True
except ImportError:
    PLOTLY_INSTALLED = False

from google import genai
from storage import guardar_datos
from modulos.modulo5 import (
    _extraer_sheet_id,
    _descargar_hoja_cruda,
    _extraer_datos_hoja_embudo_comercial,
    _extraer_datos_hoja_contenido,
    _calcular_salud_inversion,
    _clave_orden_mes,
    _normalizar_texto,
)

CARPETA_ALMACEN = "almacen_creativo_files"
os.makedirs(CARPETA_ALMACEN, exist_ok=True)

EXTENSIONES_BOVEDA = [
    "mp4", "mov", "avi", "webm",
    "pdf",
    "png", "jpg", "jpeg", "webp",
    "xlsx", "xls", "csv",
    "docx", "doc", "pptx", "txt",
]

PALETA_CARPETAS = [
    ("#0F766E", "#10f5d2"),  # Teal + Turquesa Point Grid
    ("#D97706", "#FEF3C7"),  # Ámbar
    ("#4F46E5", "#E0E7FF"),  # Índigo
    ("#E11D48", "#FFE4E6"),  # Carmesí
    ("#059669", "#D1FAE5"),  # Esmeralda
    ("#7C3AED", "#EDE9FE"),  # Violeta
    ("#0284C7", "#E0F2FE"),  # Azul Cielo
]

MESES_NUM_A_ES = {
    1: "ENERO", 2: "FEBRERO", 3: "MARZO", 4: "ABRIL",
    5: "MAYO", 6: "JUNIO", 7: "JULIO", 8: "AGOSTO",
    9: "SEPTIEMBRE", 10: "OCTUBRE", 11: "NOVIEMBRE", 12: "DICIEMBRE",
}


# =============================================================================
# HELPERS AUTOCONTENIDOS
# =============================================================================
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


def _es_video(ruta_o_url):
    if not ruta_o_url:
        return False
    clean = str(ruta_o_url).split("?")[0].lower().strip()
    return clean.endswith((".mp4", ".mov", ".avi", ".webm", ".mkv"))


def _obtener_bytes_imagen(ruta_o_url):
    if not ruta_o_url:
        return None
    s = str(ruta_o_url).strip()
    if os.path.exists(s):
        try:
            with open(s, "rb") as f:
                return f.read()
        except Exception:
            return None
    if s.startswith("http://") or s.startswith("https://"):
        url_fetch = s
        m_drive = re.search(r"/file/d/([a-zA-Z0-9_-]+)", s) or re.search(r"[?&]id=([a-zA-Z0-9_-]+)", s)
        if "drive.google.com" in s and m_drive:
            url_fetch = f"https://drive.google.com/uc?export=download&id={m_drive.group(1)}"
        try:
            resp = requests.get(url_fetch, headers={"User-Agent": "Mozilla/5.0"}, timeout=12)
            if resp.status_code == 200 and resp.content:
                ctype = resp.headers.get("Content-Type", "").lower()
                if "text/html" not in ctype:
                    return resp.content
        except Exception:
            return None
    return None


def _convertir_url_sheet_a_csv(url):
    sid = _extraer_sheet_id(url)
    if not sid:
        return None
    m_gid = re.search(r"[#&?]gid=([0-9]+)", str(url))
    if m_gid:
        return f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv&gid={m_gid.group(1)}"
    return f"https://docs.google.com/spreadsheets/d/{sid}/export?format=csv"


def _obtener_icono_archivo(nombre_archivo):
    ext = os.path.splitext(str(nombre_archivo).lower())[1]
    if ext in (".xlsx", ".xls", ".csv"):
        return "📊"
    if ext in (".docx", ".doc", ".txt"):
        return "📝"
    if ext == ".pdf":
        return "📕"
    if ext in (".pptx", ".ppt"):
        return "📽️"
    if ext in (".mp4", ".mov", ".avi", ".webm"):
        return "🎬"
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "🖼️"
    return "📎"


def _etiqueta_enlace_externo(url):
    u = str(url).lower().strip()
    if "docs.google.com/spreadsheets" in u:
        return "📊 Abrir Google Sheets"
    if "docs.google.com/document" in u:
        return "📝 Abrir Google Docs"
    if "docs.google.com/presentation" in u:
        return "📽️ Abrir Google Slides"
    if "drive.google.com" in u:
        return "📁 Abrir Google Drive"
    if "canva.com" in u:
        return "🎨 Abrir en Canva"
    if "youtube.com" in u or "youtu.be" in u:
        return "▶️ Ver en YouTube"
    return "🔗 Abrir Enlace Externo"


def _cargar_fuente_pdf(size, bold=False, italic=False):
    if italic:
        rutas = [
            "C:/Windows/Fonts/georgiai.ttf",
            "C:/Windows/Fonts/timesi.ttf",
            "C:/Windows/Fonts/segoeuii.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Italic.ttf",
        ]
    elif bold:
        rutas = [
            "C:/Windows/Fonts/arialbd.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    else:
        rutas = [
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    for ruta in rutas:
        if os.path.exists(ruta):
            try:
                return ImageFont.truetype(ruta, size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _envolver_texto_pil(draw, texto, font, max_width):
    palabras = str(texto).split()
    if not palabras:
        return []
    lineas = []
    linea_actual = palabras[0]
    for palabra in palabras[1:]:
        prueba = f"{linea_actual} {palabra}"
        bbox = draw.textbbox((0, 0), prueba, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            linea_actual = prueba
        else:
            lineas.append(linea_actual)
            linea_actual = palabra
    lineas.append(linea_actual)
    return lineas


# =============================================================================
# GENERADOR DE ONE-SHEET EDITORIAL PARA CADA PROPUESTA / PORTAFOLIO
# =============================================================================
def _dibujar_estrella_4puntas(draw, cx, cy, radio, color):
    r_in = max(3, int(radio * 0.26))
    puntos = [
        (cx, cy - radio),
        (cx + r_in, cy - r_in),
        (cx + radio, cy),
        (cx + r_in, cy + r_in),
        (cx, cy + radio),
        (cx - r_in, cy + r_in),
        (cx - radio, cy),
        (cx - r_in, cy - r_in),
    ]
    draw.polygon(puntos, fill=color)


def _generar_one_sheet_propuesta_pil(item, marca_activa):
    """
    Crea una lámina ejecutiva de 1 sola hoja (1600 x 900 px) estilo editorial oscuro:
    - Encabezado con Marca / Año y 3 pilares lógicos (PROPUESTA • ALCANCE • ENTREGABLES)
    - Collage de 3 paneles visuales (fotos subidas o tarjetas de conceptos si no hay fotos)
    - Título principal de alto impacto + subtítulo editorial + resumen ejecutivo y entregables
    """
    W, H = 1600, 900
    img = Image.new("RGB", (W, H), "#090A0C")
    draw = ImageDraw.Draw(img)

    # Halos ambientales sutiles (turquesa y dorado apagado)
    overlay_glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d_glow = ImageDraw.Draw(overlay_glow)
    d_glow.ellipse([-120, 620, 420, 1060], fill=(16, 245, 210, 28))
    d_glow.ellipse([1220, 180, 1740, 720], fill=(195, 215, 95, 26))
    img = Image.alpha_composite(img.convert("RGBA"), overlay_glow).convert("RGB")
    draw = ImageDraw.Draw(img)

    f_top = _cargar_fuente_pdf(17, bold=True)
    f_top_reg = _cargar_fuente_pdf(16, bold=False)
    f_hero = _cargar_fuente_pdf(104, bold=True)
    f_hero_med = _cargar_fuente_pdf(76, bold=True)
    f_script = _cargar_fuente_pdf(58, italic=True)
    f_pill = _cargar_fuente_pdf(15, bold=True)
    f_sec = _cargar_fuente_pdf(15, bold=True)
    f_body = _cargar_fuente_pdf(16, bold=False)
    f_small = _cargar_fuente_pdf(14, bold=False)

    titulo_raw = str(item.get("titulo", "PROPUESTA COMERCIAL")).strip()
    categoria_raw = re.sub(r"^[^\w\s]+\s*", "", str(item.get("categoria", "Propuesta"))).strip()
    mes_raw = str(item.get("mes", "2026")).strip()
    notas_raw = str(item.get("notas", "")).strip() or "Estrategia integral, producción creativa y ejecución comercial diseñada a la medida."

    archivos_item = list(item.get("archivos", []))
    enlaces_item = list(item.get("enlaces", []))

    # Cargar hasta 3 imágenes reales del proyecto
    imgs_cargadas = []
    for a_inf in archivos_item:
        ruta_f = a_inf.get("ruta", "")
        if ruta_f and os.path.exists(ruta_f) and ruta_f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
            try:
                im_o = Image.open(ruta_f).convert("RGB")
                imgs_cargadas.append(im_o)
            except Exception:
                pass
        if len(imgs_cargadas) >= 3:
            break

    # 1. PANELES VISUALES (3 COLUMNAS EDITORIALES)
    # Panel izquierdo (vertical alto)
    p_izq = (42, 132, 395, 745)
    # Panel central (vertical protagonista)
    p_cen = (430, 86, 1170, 825)
    # Panel derecho (vertical lateral)
    p_der = (1205, 132, 1558, 745)

    paneles = [
        (p_izq, imgs_cargadas[1] if len(imgs_cargadas) > 1 else None, "01 • CONCEPTO & ESTRATEGIA", "#12161B"),
        (p_cen, imgs_cargadas[0] if len(imgs_cargadas) > 0 else None, "02 • PROPUESTA CENTRAL", "#161B22"),
        (p_der, imgs_cargadas[2] if len(imgs_cargadas) > 2 else None, "03 • EJECUCIÓN & ENTREGABLES", "#12161B"),
    ]

    for (x0, y0, x1, y1), im_panel, lbl_fallback, bg_col in paneles:
        pw, ph = x1 - x0, y1 - y0
        if im_panel is not None:
            im_fit = ImageOps.fit(im_panel, (pw, ph), method=Image.Resampling.LANCZOS)
            # Oscurecer ligeramente para que resalte la tipografía blanca encima
            dark_layer = Image.new("RGBA", (pw, ph), (9, 10, 12, 105))
            im_comp = Image.alpha_composite(im_fit.convert("RGBA"), dark_layer).convert("RGB")
            img.paste(im_comp, (x0, y0))
            draw.rectangle([x0, y0, x1, y1], outline="#2A313C", width=2)
        else:
            draw.rectangle([x0, y0, x1, y1], fill=bg_col, outline="#262D38", width=2)
            # Retícula geométrica minimalista cuando no hay foto
            for gx in range(x0 + 36, x1 - 20, 48):
                draw.line([(gx, y0 + 24), (gx, y1 - 24)], fill="#1A2029", width=1)
            draw.text((x0 + 24, y0 + 26), lbl_fallback, fill="#10f5d2", font=f_sec)

    # Si no hubo fotos, renderizar los conceptos clave dentro de los paneles laterales
    if not imgs_cargadas:
        # Panel Izquierdo: Objetivo / Concepto
        lineas_izq = _envolver_texto_pil(draw, notas_raw, f_body, (p_izq[2] - p_izq[0]) - 48)
        for idx_l, ln in enumerate(lineas_izq[:14]):
            draw.text((p_izq[0] + 24, p_izq[1] + 74 + idx_l * 28), ln, fill="#CBD5E1", font=f_body)

        # Panel Derecho: Entregables / Archivos / Enlaces
        y_ent = p_der[1] + 74
        if archivos_item:
            for a_i in archivos_item[:6]:
                nom_a = str(a_i.get("nombre_original", ""))[:26]
                draw.text((p_der[0] + 24, y_ent), f"• {nom_a}", fill="#E2E8F0", font=f_small)
                y_ent += 30
        if enlaces_item:
            for u_i in enlaces_item[:4]:
                lbl_u = re.sub(r"^[^\w\s]+\s*", "", _etiqueta_enlace_externo(u_i))
                draw.text((p_der[0] + 24, y_ent), f"• {lbl_u}", fill="#10f5d2", font=f_small)
                y_ent += 30
        if not archivos_item and not enlaces_item:
            draw.text((p_der[0] + 24, y_ent), "• Presentación Ejecutiva\n• Plan de Acción\n• Métricas y Alcance", fill="#94A3B8", font=f_body)

    # 2. BARRA SUPERIOR EDITORIAL (SIN "HOME" NI MENÚS GENÉRICOS)
    draw.rectangle([42, 32, W - 42, 86], fill="#090A0C", outline="#3A424E", width=1)
    header_izq = f"{marca_activa.upper()}  /  {mes_raw}"
    draw.text((68, 49), header_izq, fill="#F8FAFC", font=f_top)

    # Conceptos lógicos a la derecha
    conceptos_nav = [
        ("PROPUESTA", True),
        ("ESTRATEGIA", False),
        ("ENTREGABLES", False),
    ]
    nx = 960
    for c_txt, es_dest in conceptos_nav:
        draw.text((nx, 49), c_txt, fill="#10f5d2" if es_dest else "#CBD5E1", font=f_top if es_dest else f_top_reg)
        bb_c = draw.textbbox((0, 0), c_txt, font=f_top)
        nx += (bb_c[2] - bb_c[0]) + 85

    # 3. TITULAR CENTRAL DE ALTO IMPACTO + SUBTÍTULO CALIGRÁFICO
    tit_up = titulo_raw.upper()
    font_tit_usar = f_hero if len(tit_up) <= 16 else f_hero_med
    bb_t = draw.textbbox((0, 0), tit_up, font=font_tit_usar)
    tw = bb_t[2] - bb_t[0]
    # Si aún es muy ancho, recortar limpiamente
    if tw > W - 120:
        tit_up = tit_up[:24] + "..."
        bb_t = draw.textbbox((0, 0), tit_up, font=font_tit_usar)
        tw = bb_t[2] - bb_t[0]

    tx = (W - tw) // 2
    ty = 355
    # Sombra sutil detrás del título
    draw.text((tx + 4, ty + 4), tit_up, fill="#050608", font=font_tit_usar)
    draw.text((tx, ty), tit_up, fill="#FFFFFF", font=font_tit_usar)

    # Subtítulo editorial caligráfico debajo del título principal
    sub_italic = categoria_raw
    bb_s = draw.textbbox((0, 0), sub_italic, font=f_script)
    sw = bb_s[2] - bb_s[0]
    draw.text(((W - sw) // 2, ty + 108), sub_italic, fill="#E2E8F0", font=f_script)

    # 4. DESTELLOS DE 4 PUNTAS (#10f5d2 y dorado suave)
    _dibujar_estrella_4puntas(draw, W // 2, 235, 22, "#10f5d2")
    _dibujar_estrella_4puntas(draw, 355, 535, 20, "#D9E86D")
    _dibujar_estrella_4puntas(draw, 1245, 535, 20, "#D9E86D")

    # 5. CÁPSULA INFERIOR + FLECHA DIRECCIONAL + SÍNTESIS EJECUTIVA
    pill_txt = f"BRIEF  •  {len(archivos_item)} ARCHIVOS  •  {len(enlaces_item)} ENLACES"
    bb_p = draw.textbbox((0, 0), pill_txt, font=f_pill)
    pw_pill = (bb_p[2] - bb_p[0]) + 48
    px0 = (W - pw_pill) // 2
    draw.rounded_rectangle([px0, 748, px0 + pw_pill, 790], radius=21, outline="#10f5d2", width=2)
    draw.text((px0 + 24, 760), pill_txt, fill="#10f5d2", font=f_pill)

    # Pie con resumen de la propuesta (cuando sí hubo imágenes en los paneles)
    if imgs_cargadas:
        resumen_pie = (notas_raw[:135] + "...") if len(notas_raw) > 135 else notas_raw
        bb_r = draw.textbbox((0, 0), resumen_pie, font=f_small)
        draw.text(((W - (bb_r[2] - bb_r[0])) // 2, 845), resumen_pie, fill="#94A3B8", font=f_small)

    # Flecha blanca inferior derecha
    ax, ay = W - 115, 770
    draw.line([(ax - 24, ay), (ax + 24, ay)], fill="#FFFFFF", width=6)
    draw.line([(ax + 6, ay - 16), (ax + 24, ay)], fill="#FFFFFF", width=6)
    draw.line([(ax + 6, ay + 16), (ax + 24, ay)], fill="#FFFFFF", width=6)

    return img


def _one_sheet_a_bytes(img_pil, formato="PNG"):
    buf = io.BytesIO()
    if formato.upper() == "PDF":
        img_pil.convert("RGB").save(buf, format="PDF", resolution=150.0)
    else:
        img_pil.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# =============================================================================
# RENDERIZADOR DE PDF DE RESULTADOS GENERALES (KPI DASHBOARD)
# =============================================================================
def _dibujar_pagina_kpi_marca_pil(marca_nombre, mes_etiqueta, info_marca):
    W, H = 1600, 1160
    img = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(img)

    f_title = _cargar_fuente_pdf(44, bold=True)
    f_sub = _cargar_fuente_pdf(17, bold=True)
    f_pill = _cargar_fuente_pdf(11, bold=True)
    f_kpi_lbl = _cargar_fuente_pdf(13, bold=True)
    f_kpi_val = _cargar_fuente_pdf(28, bold=True)
    f_sec_title = _cargar_fuente_pdf(15, bold=True)
    f_body = _cargar_fuente_pdf(14, bold=False)
    f_body_b = _cargar_fuente_pdf(14, bold=True)
    f_small = _cargar_fuente_pdf(12, bold=False)
    f_small_b = _cargar_fuente_pdf(12, bold=True)
    f_ring = _cargar_fuente_pdf(22, bold=True)

    embudo = info_marca.get("embudo", {})
    costos = info_marca.get("costos", {})
    score = int(info_marca.get("score", 0))
    estado_salud = info_marca.get("estado_salud", "")
    justif = info_marca.get("justif_mercado", "")
    vendedores = info_marca.get("vendedores", [])
    contenidos = info_marca.get("contenidos", [])

    alcance = int(embudo.get("Alcance", 0))
    leads = int(embudo.get("Resultados (WhatsApp)", 0))
    citas = int(embudo.get("Citas Asistidas", 0))
    ventas = int(embudo.get("Ventas Concretadas", 0))
    inversion = float(costos.get("Inversion", 0.0))
    cpl = float(costos.get("CPL", 0.0))
    cpac = float(costos.get("CPAC", 0.0))
    cac = float(costos.get("CAC", 0.0))
    ef_cierre = (ventas / citas * 100) if citas > 0 else 0.0

    draw.text((48, 34), "RESULTADOS GENERALES", fill="#0F766E", font=f_title)
    draw.text((50, 88), f"{marca_nombre.upper()}  |  PERIODO: {mes_etiqueta}", fill="#334155", font=f_sub)
    draw.line([(48, 122), (W - 48, 122)], fill="#E2E8F0", width=2)

    pasos = [
        ("ALC", "#F59E0B", "#64748B", "ALCANCE"),
        ("RES", "#0D9488", "#0D9488", "LEADS"),
        ("CIT", "#EF4444", "#EF4444", "CITAS"),
        ("VTA", "#F59E0B", "#F59E0B", "VENTAS"),
        ("$$$", "#3B82F6", "#3B82F6", "COSTOS"),
        ("OK", "#10B981", "#10B981", "SALUD"),
    ]
    start_x_steps = 920
    for idx_s, (sigla, c_circ, c_pill, lbl_p) in enumerate(pasos):
        cx = start_x_steps + idx_s * 108
        cy = 58
        draw.ellipse([cx - 28, cy - 28, cx + 28, cy + 28], fill=c_circ, outline="#F1F5F9", width=3)
        bb = draw.textbbox((0, 0), sigla, font=f_small_b)
        draw.text((cx - (bb[2] - bb[0]) // 2, cy - 8), sigla, fill="#FFFFFF", font=f_small_b)
        draw.rounded_rectangle([cx - 42, cy + 34, cx + 42, cy + 54], radius=5, fill=c_pill)
        bb2 = draw.textbbox((0, 0), lbl_p, font=f_pill)
        draw.text((cx - (bb2[2] - bb2[0]) // 2, cy + 37), lbl_p, fill="#FFFFFF", font=f_pill)

    kpis_6 = [
        ("INVERSIÓN", f"${inversion:,.0f}", "#0F766E", "$", [45, 60, 75, 65, 90, 100]),
        ("LEADS / RES.", f"{leads:,}", "#F59E0B", "W", [50, 70, 60, 85, 95, 100]),
        ("CITAS ASIST.", f"{citas:,}", "#4F46E5", "C", [40, 65, 80, 70, 85, 95]),
        ("VENTAS", f"{ventas:,}", "#0D9488", "V", [35, 55, 70, 80, 90, 100]),
        ("CPL / CAC", f"${(cac if cac > 0 else cpl):,.2f}", "#EF4444", "!", [90, 75, 65, 60, 50, 45]),
        ("SALUD INV.", f"{score}/100", "#6366F1", "+", [50, 60, 75, 80, 90, max(score, 15)]),
    ]
    card_w = 236
    gap_k = 17
    for idx_k, (lbl_k, val_k, col_k, ico_txt, bars_h) in enumerate(kpis_6):
        x0 = 48 + idx_k * (card_w + gap_k)
        y0 = 144
        x1 = x0 + card_w
        y1 = y0 + 162
        draw.rounded_rectangle([x0, y0, x1, y1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
        draw.ellipse([x0 + 16, y0 + 14, x0 + 50, y0 + 48], fill=col_k)
        draw.text((x0 + 28, y0 + 23), ico_txt, fill="#FFFFFF", font=f_small_b)
        draw.text((x0 + 60, y0 + 23), lbl_k, fill="#64748B", font=f_kpi_lbl)
        draw.text((x0 + 18, y0 + 62), val_k, fill="#0F172A", font=f_kpi_val)

        bx_start = x0 + 18
        bw = 26
        for b_i, bh in enumerate(bars_h):
            bx0 = bx_start + b_i * (bw + 8)
            by1 = y1 - 14
            by0 = by1 - int((bh / 100) * 34)
            draw.rounded_rectangle([bx0, by0, bx0 + bw, by1], radius=3, fill=col_k)

    y_mid0 = 330
    y_mid1 = 740

    p1_x0, p1_x1 = 48, 515
    draw.rounded_rectangle([p1_x0, y_mid0, p1_x1, y_mid1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
    draw.rectangle([p1_x0 + 18, y_mid0 + 18, p1_x0 + 24, y_mid0 + 38], fill="#0F766E")
    draw.text((p1_x0 + 34, y_mid0 + 19), "EMBUDO DE CONVERSIÓN", fill="#0F172A", font=f_sec_title)

    w_alc = 100
    w_lea = max(18, int((leads / alcance) * 100)) if alcance > 0 else 65
    w_cit = max(14, int((citas / leads) * 80)) if leads > 0 else 40
    w_ven = max(10, int((ventas / leads) * 70)) if leads > 0 else 25

    emb_items = [
        ("Alcance", f"{alcance:,}", w_alc, "#1E3A8A"),
        ("Resultados (WhatsApp)", f"{leads:,}", w_lea, "#2563EB"),
        ("Citas Asistidas", f"{citas:,}", w_cit, "#0D9488"),
        ("Ventas Concretadas", f"{ventas:,}", w_ven, "#10B981"),
    ]
    max_bar_w = (p1_x1 - p1_x0) - 44
    for idx_e, (e_nom, e_val, e_pct, e_col) in enumerate(emb_items):
        ey = y_mid0 + 66 + idx_e * 82
        draw.text((p1_x0 + 22, ey), e_nom, fill="#1E293B", font=f_body_b)
        bb_v = draw.textbbox((0, 0), e_val, font=f_body_b)
        draw.text((p1_x1 - 22 - (bb_v[2] - bb_v[0]), ey), e_val, fill="#0F172A", font=f_body_b)
        bar_w = max(24, int((e_pct / 100) * max_bar_w))
        cx_panel = (p1_x0 + p1_x1) // 2
        draw.rounded_rectangle(
            [cx_panel - bar_w // 2, ey + 26, cx_panel + bar_w // 2, ey + 52],
            radius=8,
            fill=e_col,
        )

    p2_x0, p2_x1 = 535, 1085
    draw.rounded_rectangle([p2_x0, y_mid0, p2_x1, y_mid1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
    draw.rectangle([p2_x0 + 18, y_mid0 + 18, p2_x0 + 24, y_mid0 + 38], fill="#0F766E")
    draw.text((p2_x0 + 34, y_mid0 + 19), "CONTENIDO MÁS EFECTIVO (TOP ANUNCIOS)", fill="#0F172A", font=f_sec_title)

    draw.text((p2_x0 + 22, y_mid0 + 56), "Anuncio", fill="#64748B", font=f_small_b)
    draw.text((p2_x0 + 275, y_mid0 + 56), "Res.", fill="#64748B", font=f_small_b)
    draw.text((p2_x0 + 335, y_mid0 + 56), "Impacto", fill="#64748B", font=f_small_b)
    draw.text((p2_x1 - 75, y_mid0 + 56), "CPR", fill="#64748B", font=f_small_b)
    draw.line([(p2_x0 + 20, y_mid0 + 78), (p2_x1 - 20, y_mid0 + 78)], fill="#E2E8F0", width=1)

    if contenidos:
        top_ads = sorted(contenidos, key=lambda x: x.get("Resultados", 0), reverse=True)[:5]
        max_r = max((a.get("Resultados", 0) for a in top_ads), default=1) or 1
        for idx_a, ad in enumerate(top_ads):
            ay = y_mid0 + 92 + idx_a * 60
            nom_ad = str(ad.get("Nombre del Anuncio", ""))[:26]
            res_ad = int(ad.get("Resultados", 0))
            cpr_ad = float(ad.get("Costo / Res.", 0))
            draw.text((p2_x0 + 22, ay), nom_ad, fill="#1E293B", font=f_body_b)
            draw.text((p2_x0 + 275, ay), f"{res_ad:,}", fill="#0F172A", font=f_body_b)

            draw.rounded_rectangle([p2_x0 + 335, ay + 4, p2_x0 + 445, ay + 16], radius=5, fill="#E2E8F0")
            imp_w = max(8, int((res_ad / max_r) * 110))
            draw.rounded_rectangle([p2_x0 + 335, ay + 4, p2_x0 + 335 + imp_w, ay + 16], radius=5, fill="#0D9488")

            cpr_str = f"${cpr_ad:,.2f}"
            bb_c = draw.textbbox((0, 0), cpr_str, font=f_body)
            draw.text((p2_x1 - 22 - (bb_c[2] - bb_c[0]), ay), cpr_str, fill="#475569", font=f_body)
            draw.line([(p2_x0 + 20, ay + 42), (p2_x1 - 20, ay + 42)], fill="#F1F5F9", width=1)
    else:
        draw.text((p2_x0 + 130, y_mid0 + 190), "Sin detalle de anuncios en este periodo", fill="#64748B", font=f_body)

    p3_x0, p3_x1 = 1105, W - 48
    draw.rounded_rectangle([p3_x0, y_mid0, p3_x1, y_mid1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
    draw.rectangle([p3_x0 + 18, y_mid0 + 18, p3_x0 + 24, y_mid0 + 38], fill="#0F766E")

    if vendedores:
        draw.text((p3_x0 + 34, y_mid0 + 19), "EFECTIVIDAD ASESORES (META 50%)", fill="#0F172A", font=f_sec_title)
        for idx_v, v in enumerate(vendedores[:5]):
            vy = y_mid0 + 72 + idx_v * 62
            ef_v = float(v.get("Efectividad (%)", 0))
            col_ef = "#10B981" if ef_v >= 50.0 else "#EF4444"
            draw.text((p3_x0 + 22, vy), str(v.get("Vendedor", ""))[:16], fill="#1E293B", font=f_body_b)
            cierres_txt = f"{v.get('Vendidos', 0)}/{v.get('Asignados / Asistidos', 0)} cierres"
            draw.text((p3_x0 + 195, vy), cierres_txt, fill="#64748B", font=f_body)
            ef_txt = f"{ef_v:.1f}%"
            bb_ef = draw.textbbox((0, 0), ef_txt, font=f_body_b)
            draw.text((p3_x1 - 22 - (bb_ef[2] - bb_ef[0]), vy), ef_txt, fill=col_ef, font=f_body_b)
            draw.line([(p3_x0 + 20, vy + 40), (p3_x1 - 20, vy + 40)], fill="#F1F5F9", width=1)
    else:
        draw.text((p3_x0 + 34, y_mid0 + 19), "COSTOS UNITARIOS Y RENTABILIDAD", fill="#0F172A", font=f_sec_title)
        filas_c = [
            ("Costo por Lead (CPL)", f"${cpl:,.2f}", "#0F172A"),
            ("Costo por Cita (CPAC)", f"${cpac:,.2f}", "#0F172A"),
            ("CAC Publicitario", f"${cac:,.2f}", "#0D9488"),
        ]
        for idx_c, (c_lbl, c_val, c_col) in enumerate(filas_c):
            cy_row = y_mid0 + 85 + idx_c * 95
            draw.text((p3_x0 + 24, cy_row), c_lbl, fill="#475569", font=f_body_b)
            bb_cv = draw.textbbox((0, 0), c_val, font=f_kpi_val)
            draw.text((p3_x1 - 24 - (bb_cv[2] - bb_cv[0]), cy_row - 6), c_val, fill=c_col, font=f_kpi_val)
            if idx_c < 2:
                draw.line([(p3_x0 + 22, cy_row + 54), (p3_x1 - 22, cy_row + 54)], fill="#E2E8F0", width=1)

    y_bot0 = 762
    y_bot1 = H - 36

    b1_x0, b1_x1 = 48, 1020
    draw.rounded_rectangle([b1_x0, y_bot0, b1_x1, y_bot1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
    draw.rectangle([b1_x0 + 18, y_bot0 + 18, b1_x0 + 24, y_bot0 + 38], fill="#0F766E")
    draw.text((b1_x0 + 34, y_bot0 + 19), "KEY INSIGHTS & JUSTIFICACIÓN DE MERCADO", fill="#0F172A", font=f_sec_title)

    draw.rounded_rectangle([b1_x0 + 18, y_bot0 + 54, b1_x0 + 455, y_bot1 - 18], radius=10, fill="#F8FAFC")
    draw.text((b1_x0 + 30, y_bot0 + 64), estado_salud, fill="#0F766E", font=f_body_b)
    lineas_j = _envolver_texto_pil(draw, justif, f_small, 410)
    for l_i, linea in enumerate(lineas_j[:11]):
        draw.text((b1_x0 + 30, y_bot0 + 88 + l_i * 19), linea, fill="#334155", font=f_small)

    mejor_ad = sorted(contenidos, key=lambda x: x.get("Resultados", 0), reverse=True)[0]["Nombre del Anuncio"] if contenidos else "N/A"
    draw.rounded_rectangle([b1_x0 + 470, y_bot0 + 54, b1_x0 + 710, y_bot1 - 18], radius=10, fill="#F8FAFC")
    draw.text((b1_x0 + 482, y_bot0 + 64), "Anuncio Líder", fill="#D97706", font=f_body_b)
    lineas_ad = _envolver_texto_pil(draw, f"El creativo con mayor tracción en el periodo fue {mejor_ad}.", f_small, 215)
    for l_i, linea in enumerate(lineas_ad[:9]):
        draw.text((b1_x0 + 482, y_bot0 + 90 + l_i * 20), linea, fill="#334155", font=f_small)

    draw.rounded_rectangle([b1_x0 + 725, y_bot0 + 54, b1_x1 - 18, y_bot1 - 18], radius=10, fill="#F8FAFC")
    draw.text((b1_x0 + 737, y_bot0 + 64), "Enfoque Comercial", fill="#DC2626", font=f_body_b)
    txt_enf = f"CPL: ${cpl:,.2f}\nCPAC: ${cpac:,.2f}\nCAC: ${cac:,.2f}"
    for l_i, linea in enumerate(txt_enf.split("\n")):
        draw.text((b1_x0 + 737, y_bot0 + 96 + l_i * 26), linea, fill="#1E293B", font=f_body_b)

    b2_x0, b2_x1 = 1040, W - 48
    draw.rounded_rectangle([b2_x0, y_bot0, b2_x1, y_bot1], radius=14, fill="#FFFFFF", outline="#CBD5E1", width=2)
    draw.rectangle([b2_x0 + 18, y_bot0 + 18, b2_x0 + 24, y_bot0 + 38], fill="#0F766E")
    draw.text((b2_x0 + 34, y_bot0 + 19), "GOALS PROGRESS", fill="#0F172A", font=f_sec_title)

    vendedores_meta = sum(1 for v in vendedores if v.get("Efectividad (%)", 0) >= 50)
    pct_vend_ok = int((vendedores_meta / len(vendedores)) * 100) if vendedores else int(min(ef_cierre * 2, 100))

    anillos = [
        (f"{score}%", "#0F766E", "Salud Inversión"),
        (f"{ef_cierre:.0f}%", "#F59E0B", "Cierre Cita→Venta"),
        (f"{pct_vend_ok}%", "#4F46E5", "Meta Asesores"),
    ]
    for idx_r, (r_val, r_col, r_lbl) in enumerate(anillos):
        rcx = b2_x0 + 95 + idx_r * 162
        rcy = y_bot0 + 150
        draw.ellipse([rcx - 52, rcy - 52, rcx + 52, rcy + 52], outline=r_col, width=10)
        bb_r = draw.textbbox((0, 0), r_val, font=f_ring)
        draw.text((rcx - (bb_r[2] - bb_r[0]) // 2, rcy - 13), r_val, fill=r_col, font=f_ring)
        bb_rl = draw.textbbox((0, 0), r_lbl, font=f_small_b)
        draw.text((rcx - (bb_rl[2] - bb_rl[0]) // 2, rcy + 66), r_lbl, fill="#475569", font=f_small_b)

    return img


def _generar_pdf_consolidado_mes(mes_etiqueta, datos_marcas_mes):
    paginas_img = []
    for marca_nom, info_m in datos_marcas_mes.items():
        pagina = _dibujar_pagina_kpi_marca_pil(marca_nom, mes_etiqueta, info_m)
        paginas_img.append(pagina.convert("RGB"))

    if not paginas_img:
        return None

    buffer_pdf = io.BytesIO()
    paginas_img[0].save(
        buffer_pdf,
        format="PDF",
        resolution=150.0,
        save_all=True,
        append_images=paginas_img[1:],
    )
    buffer_pdf.seek(0)
    return buffer_pdf.getvalue()


def _recopilar_datos_consolidados_por_mes(db):
    todas_las_marcas = list(db.get("marcas", {}).keys())
    cfg_res = db.get("config_resultados", {})
    historial_anual = cfg_res.get("historial_anual", {})
    por_marca_cfg = cfg_res.get("por_marca", {})

    consolidado = {}

    for marca in todas_las_marcas:
        m_cfg = por_marca_cfg.get(marca, {})
        sheet_id = _extraer_sheet_id(m_cfg.get("sheet_url", ""))
        datos_embudo_sh = {}
        datos_cont_sh = {}

        if sheet_id:
            if m_cfg.get("hoja_principal"):
                try:
                    df_p1 = _descargar_hoja_cruda(sheet_id, m_cfg["hoja_principal"])
                    datos_embudo_sh = _extraer_datos_hoja_embudo_comercial(df_p1)
                    if not datos_embudo_sh:
                        datos_cont_sh = _extraer_datos_hoja_contenido(df_p1, marca)
                except Exception:
                    pass
            if m_cfg.get("hoja_secundaria"):
                try:
                    df_p2 = _descargar_hoja_cruda(sheet_id, m_cfg["hoja_secundaria"])
                    datos_cont_sh = _extraer_datos_hoja_contenido(df_p2, marca)
                except Exception:
                    pass

        hist_m = historial_anual.get(marca, {})
        meses_marca = set(hist_m.keys()) | set(datos_embudo_sh.keys()) | set(datos_cont_sh.keys())

        for mes_lbl in meses_marca:
            if mes_lbl in datos_embudo_sh:
                embudo = datos_embudo_sh[mes_lbl]["embudo"]
                costos = datos_embudo_sh[mes_lbl]["costos"]
                vendedores = datos_embudo_sh[mes_lbl]["vendedores"]
            elif mes_lbl in datos_cont_sh:
                embudo = datos_cont_sh[mes_lbl]["embudo"]
                costos = datos_cont_sh[mes_lbl]["costos"]
                vendedores = []
            elif mes_lbl in hist_m:
                h_row = hist_m[mes_lbl]
                embudo = {
                    "Alcance": h_row.get("Alcance", 0),
                    "Resultados (WhatsApp)": h_row.get("Resultados", 0),
                    "Citas Asistidas": h_row.get("Citas", 0),
                    "Ventas Concretadas": h_row.get("Ventas", 0),
                }
                costos = {
                    "Inversion": h_row.get("Inversion", 0),
                    "CPL": h_row.get("CPL", 0),
                    "CPAC": h_row.get("CPAC", 0),
                    "CAC": h_row.get("CAC", 0),
                }
                vendedores = []
            else:
                continue

            contenidos = datos_cont_sh.get(mes_lbl, {}).get("contenidos", [])
            score, estado_s, justif_s, _ = _calcular_salud_inversion(embudo, costos, marca_nombre=marca)

            consolidado.setdefault(mes_lbl, {})[marca] = {
                "embudo": embudo,
                "costos": costos,
                "vendedores": vendedores,
                "contenidos": contenidos,
                "score": score,
                "estado_salud": estado_s,
                "justif_mercado": justif_s,
            }

    return consolidado


def _fecha_a_mes_etiqueta(fecha_str):
    s = str(fecha_str).strip()
    m_iso = re.search(r"(20\d{2})-(\d{2})", s)
    if m_iso:
        anio = m_iso.group(1)
        mes_n = int(m_iso.group(2))
        return f"{MESES_NUM_A_ES.get(mes_n, 'GENERAL')} {anio}"
    m_lat = re.search(r"\d{2}/(\d{2})/(20\d{2})", s)
    if m_lat:
        mes_n = int(m_lat.group(1))
        anio = m_lat.group(2)
        return f"{MESES_NUM_A_ES.get(mes_n, 'GENERAL')} {anio}"
    return "GENERAL 2026"


def _obtener_publicaciones_candidatas(db, marca_activa):
    candidatas = []
    marca_norm = _normalizar_texto(marca_activa)

    for item in db.get("calendario_nativo", {}).get(marca_activa, []):
        candidatas.append({
            "id": item.get("ID", uuid.uuid4().hex[:6]),
            "marca": marca_activa,
            "copy": item.get("COPY_FACEBOOK") or item.get("COPY_INSTAGRAM") or "",
            "horario": item.get("HORARIO_FACEBOOK", ""),
            "mes": _fecha_a_mes_etiqueta(item.get("HORARIO_FACEBOOK", "")),
            "media": item.get("URL_IMAGEN", ""),
            "estado": item.get("ESTADO", "Pendiente"),
        })

    if len(candidatas) < 5:
        url_cal = db.get("config_calendario", {}).get("google_sheet_url", "")
        if url_cal:
            csv_u = _convertir_url_sheet_a_csv(url_cal)
            if csv_u:
                try:
                    df_c = pd.read_csv(csv_u)
                    df_c.columns = [str(c).strip().upper() for c in df_c.columns]
                    if "MARCA" in df_c.columns:
                        df_m = df_c[df_c["MARCA"].astype(str).apply(_normalizar_texto) == marca_norm]
                        for idx, r in df_m.head(25).iterrows():
                            copy_txt = str(r.get("COPY_FACEBOOK", "") or r.get("COPY_INSTAGRAM", "")).strip()
                            if not copy_txt or copy_txt.lower() == "nan":
                                continue
                            horario_txt = str(r.get("HORARIO_FACEBOOK", "")).strip()
                            candidatas.append({
                                "id": f"sh_{idx}",
                                "marca": marca_activa,
                                "copy": copy_txt,
                                "horario": horario_txt,
                                "mes": _fecha_a_mes_etiqueta(horario_txt),
                                "media": str(r.get("URL_IMAGEN", "")).strip() if pd.notna(r.get("URL_IMAGEN")) else "",
                                "estado": str(r.get("ESTADO", "Pendiente")).strip(),
                            })
                except Exception:
                    pass

    return candidatas


# =============================================================================
# RENDER PRINCIPAL: MÓDULO 6 — ALMACÉN CREATIVO
# =============================================================================
def render():
    db = st.session_state.db
    marca_activa = db.get("marca_activa", "General")
    api_key = _obtener_api_key(db)

    # Estética consistente con los demás módulos (dark + bordes turquesa #10f5d2) + estilo carpeta/folder
    st.markdown(
        """
        <style>
            .cabinet-banner {
                background: linear-gradient(135deg, #090D12 0%, #111827 65%, rgba(16, 245, 210, 0.14) 100%);
                border-radius: 14px;
                padding: 18px 24px;
                margin-bottom: 18px;
                border: 1px solid rgba(16, 245, 210, 0.35);
            }
            .cabinet-banner h2 {
                margin: 0;
                color: #FFFFFF;
                font-size: 24px;
                font-weight: 800;
            }
            .cabinet-banner p {
                margin: 4px 0 0 0;
                color: #CBD5E1;
                font-size: 13.5px;
            }
            .folder-tab {
                display: inline-block;
                padding: 8px 20px;
                border-radius: 12px 12px 0 0;
                font-weight: 800;
                font-size: 13px;
                letter-spacing: 0.6px;
                border: 1px solid rgba(16, 245, 210, 0.45);
                border-bottom: none;
                margin-bottom: -4px;
            }
        </style>
        <div class="cabinet-banner">
            <h2>🗂️ Almacén Creativo &amp; Archivo Histórico</h2>
            <p>Archivero mensual: resultados generales en PDF, selección de mejores artes, eventos e inspiración y propuestas / portafolio con lámina ejecutiva.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    almacen_db = db.setdefault("almacen_creativo", {
        "top5_curado": {},
        "prospeccion_eventos_ia": {},
        "boveda_items": [],
    })

    consolidado_meses = _recopilar_datos_consolidados_por_mes(db)
    meses_eventos = {_fecha_a_mes_etiqueta(e.get("fecha_inicio", "")) for e in db.get("eventos", [])}
    meses_boveda = {b.get("mes", "") for b in almacen_db.get("boveda_items", []) if b.get("mes")}

    todos_meses_set = set(consolidado_meses.keys()) | meses_eventos | meses_boveda
    if not todos_meses_set:
        todos_meses_set = {f"{MESES_NUM_A_ES[datetime.now().month]} {datetime.now().year}"}

    meses_ordenados = sorted(list(todos_meses_set), key=_clave_orden_mes)

    # Cajón mensual tipo Folder / Carpeta
    c_mes1, c_mes2 = st.columns([2.5, 1.5])
    mes_activo = c_mes1.selectbox(
        "📂 Selecciona el Cajón Mensual del Archivero:",
        meses_ordenados,
        index=len(meses_ordenados) - 1,
        key="almacen_mes_selector",
    )

    idx_color = meses_ordenados.index(mes_activo) % len(PALETA_CARPETAS)
    bg_tab, fg_tab = PALETA_CARPETAS[idx_color]

    c_mes1.markdown(
        f"<div class='folder-tab' style='background:{bg_tab}; color:{fg_tab};'>📁 EXPEDIENTE MENSUAL: {mes_activo}</div>",
        unsafe_allow_html=True,
    )

    c_mes2.write("")
    if c_mes2.button("🔄 Sincronizar todo el ecosistema", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.markdown(f"<div style='height:4px; background:{bg_tab}; border-radius:4px; margin-bottom:16px;'></div>", unsafe_allow_html=True)

    sub1, sub2, sub3, sub4 = st.tabs([
        "📊 1. Resultados Generales",
        "✨ 2. Elige tus Mejores Artes",
        "🎪 3. Eventos e Inspiración",
        "📂 4. Propuestas / Portafolio",
    ])

    # =========================================================================
    # PESTAÑA 1: RESULTADOS GENERALES + DESCARGA PDF
    # =========================================================================
    with sub1:
        datos_mes = consolidado_meses.get(mes_activo, {})

        if not datos_mes:
            st.info(f"Aún no hay métricas guardadas para **{mes_activo}**. Ve al Módulo 5 (Dashboards) y guarda o sincroniza los reportes de este mes.")
        else:
            tot_inv_global = sum(m["costos"].get("Inversion", 0) for m in datos_mes.values())
            tot_leads_global = sum(int(m["embudo"].get("Resultados (WhatsApp)", 0)) for m in datos_mes.values())
            tot_citas_global = sum(int(m["embudo"].get("Citas Asistidas", 0)) for m in datos_mes.values())
            tot_ventas_global = sum(int(m["embudo"].get("Ventas Concretadas", 0)) for m in datos_mes.values())
            salud_prom_global = int(sum(m["score"] for m in datos_mes.values()) / len(datos_mes))

            h_p1, h_p2 = st.columns([2.5, 1.3])
            h_p1.markdown(f"### 🌐 Resultados Generales — {mes_activo}")

            pdf_bytes = _generar_pdf_consolidado_mes(mes_activo, datos_mes)
            if pdf_bytes:
                h_p2.download_button(
                    label=f"📥 Descargar PDF ({mes_activo})",
                    data=pdf_bytes,
                    file_name=f"{mes_activo.replace(' ', '_')}_RESULTADOS_GENERALES.pdf",
                    mime="application/pdf",
                    type="primary",
                    use_container_width=True,
                )

            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric("Inversión Global", f"${tot_inv_global:,.2f}")
            k2.metric("Leads Totales", f"{tot_leads_global:,}")
            k3.metric("Citas Asistidas", f"{tot_citas_global:,}")
            k4.metric("Ventas Concretadas", f"{tot_ventas_global:,}")
            k5.metric("Salud Promedio", f"{salud_prom_global} / 100")

            filas_comp = []
            for m_nom, m_inf in datos_mes.items():
                filas_comp.append({
                    "Marca": m_nom,
                    "Alcance": int(m_inf["embudo"].get("Alcance", 0)),
                    "Leads / Res.": int(m_inf["embudo"].get("Resultados (WhatsApp)", 0)),
                    "Citas": int(m_inf["embudo"].get("Citas Asistidas", 0)),
                    "Ventas": int(m_inf["embudo"].get("Ventas Concretadas", 0)),
                    "Inversión ($)": round(float(m_inf["costos"].get("Inversion", 0)), 2),
                    "CPL ($)": round(float(m_inf["costos"].get("CPL", 0)), 2),
                    "CAC ($)": round(float(m_inf["costos"].get("CAC", 0)), 2),
                    "Salud": f"{m_inf['score']}/100 ({m_inf['estado_salud']})",
                })
            df_comp = pd.DataFrame(filas_comp)
            st.dataframe(df_comp, use_container_width=True, hide_index=True)

            if PLOTLY_INSTALLED and len(df_comp) > 0:
                g1, g2 = st.columns(2)
                with g1:
                    fig_g1 = px.bar(
                        df_comp,
                        x="Marca",
                        y="Leads / Res.",
                        color="Marca",
                        text="Leads / Res.",
                        title=f"💬 Leads Generados por Marca — {mes_activo}",
                        color_discrete_sequence=["#10f5d2", "#0F766E", "#4F46E5", "#E11D48"],
                    )
                    fig_g1.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False, height=340)
                    st.plotly_chart(fig_g1, use_container_width=True)

                with g2:
                    fig_g2 = px.bar(
                        df_comp,
                        x="Marca",
                        y="Inversión ($)",
                        color="Marca",
                        text_auto=".2s",
                        title=f"💰 Distribución de Inversión — {mes_activo}",
                        color_discrete_sequence=["#10f5d2", "#0F766E", "#4F46E5", "#E11D48"],
                    )
                    fig_g2.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=False, height=340)
                    st.plotly_chart(fig_g2, use_container_width=True)

    # =========================================================================
    # PESTAÑA 2: ELIGE TUS MEJORES ARTES
    # =========================================================================
    with sub2:
        st.markdown(f"### ✨ Elige tus Mejores Artes — {marca_activa}")
        st.caption("Selecciona manualmente o deja que la IA elija las piezas más vistosas y creativas de tu calendario para tu portafolio.")

        candidatas = _obtener_publicaciones_candidatas(db, marca_activa)

        col_cur1, col_cur2 = st.columns([2.2, 1.2])
        col_cur1.info(f"Piezas disponibles detectadas para **{marca_activa}**: **{len(candidatas)}**")

        if col_cur2.button("✨ Seleccionar Mejores Artes con IA", type="primary", use_container_width=True, key=f"btn_curar_{marca_activa}"):
            if not candidatas:
                st.warning("No se encontraron publicaciones para esta marca en el Módulo 3.")
            elif not api_key:
                con_media = [c for c in candidatas if c.get("media")]
                seleccion = (con_media + candidatas)[:5]
                for s in seleccion:
                    s["razon_ia"] = "Seleccionada por contar con recurso visual listo para portafolio."
                almacen_db["top5_curado"][marca_activa] = seleccion
                guardar_datos(db)
                st.rerun()
            else:
                try:
                    with st.spinner("Evaluando estética, gancho visual y copy de tus artes..."):
                        resumen_posts = "\n".join([
                            f"ID: {c['id']} | TieneImagen: {bool(c['media'])} | Copy: {c['copy'][:220]}"
                            for c in candidatas[:25]
                        ])
                        prompt_cur = f"""
                        Eres Director Creativo de una agencia de marketing y publicidad en México.
                        Analiza estas piezas de la marca '{marca_activa}' y selecciona las 5 más vistosas, creativas y llamativas para mostrar en un portafolio.

                        Publicaciones:
                        {resumen_posts}

                        Responde ÚNICAMENTE con un JSON válido con esta estructura exacta (sin markdown extra):
                        [
                          {{"id": "ID_DEL_POST", "razon": "Explicación breve en 1 frase de por qué destaca este arte"}}
                        ]
                        """
                        client = genai.Client(api_key=api_key)
                        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt_cur)
                        txt_json = resp.text.strip().replace("```json", "").replace("```", "").strip()
                        elegidos_ia = json.loads(txt_json)

                        mapa_cand = {c["id"]: c for c in candidatas}
                        top5_final = []
                        for item_ia in elegidos_ia[:5]:
                            pid = str(item_ia.get("id", ""))
                            if pid in mapa_cand:
                                copia = dict(mapa_cand[pid])
                                copia["razon_ia"] = item_ia.get("razon", "Arte destacado por diseño y gancho.")
                                top5_final.append(copia)

                        if not top5_final:
                            top5_final = candidatas[:5]

                        almacen_db["top5_curado"][marca_activa] = top5_final
                        guardar_datos(db)
                        st.success("¡Mejores artes guardados en tu portafolio!")
                        st.rerun()
                except Exception as e:
                    st.error(f"No se pudo completar la selección IA: {e}")

        # Selector manual rápido para elegir artes específicos
        if candidatas:
            with st.expander("🎨 Elegir artes manualmente de la lista", expanded=False):
                opciones_manual = {f"{c['id']} — {c['copy'][:65]}...": c for c in candidatas}
                elegidos_manual = st.multiselect(
                    "Marca las piezas que quieres destacar en tu portafolio:",
                    list(opciones_manual.keys()),
                    key=f"ms_artes_{marca_activa}",
                )
                if st.button("💾 Guardar Selección Manual", key=f"btn_save_ms_{marca_activa}"):
                    lista_m = []
                    for k_sel in elegidos_manual:
                        item_m = dict(opciones_manual[k_sel])
                        item_m["razon_ia"] = "Arte seleccionado manualmente para portafolio."
                        lista_m.append(item_m)
                    almacen_db["top5_curado"][marca_activa] = lista_m
                    guardar_datos(db)
                    st.rerun()

        top5_guardado = almacen_db.get("top5_curado", {}).get(marca_activa, [])
        if not top5_guardado:
            st.caption("Presiona **✨ Seleccionar Mejores Artes con IA** o ábrelos manualmente arriba para armar tu galería.")
        else:
            for idx_p, post in enumerate(top5_guardado, 1):
                with st.container(border=True):
                    pc1, pc2 = st.columns([1.2, 2.8], gap="medium")
                    with pc1:
                        media_url = post.get("media", "")
                        if media_url:
                            if _es_video(media_url):
                                st.video(media_url)
                            else:
                                img_b = _obtener_bytes_imagen(media_url)
                                if img_b:
                                    st.image(img_b, use_container_width=True)
                                else:
                                    st.info("🖼️ Pieza gráfica vinculada")
                        else:
                            st.info("📝 Copy destacado")
                    with pc2:
                        st.markdown(f"**🏆 Arte #{idx_p} — {marca_activa}** (`{post.get('mes', '')}`)")
                        if post.get("razon_ia"):
                            st.success(f"💡 **Por qué destaca:** {post['razon_ia']}")
                        st.write(post.get("copy", ""))

    # =========================================================================
    # PESTAÑA 3: EVENTOS E INSPIRACIÓN
    # =========================================================================
    with sub3:
        st.markdown(f"### 🎪 Eventos e Inspiración — {marca_activa}")

        eventos_marca = [e for e in db.get("eventos", []) if marca_activa in e.get("marcas", [])]
        if eventos_marca:
            st.markdown("**📌 Eventos Registrados en la Plataforma**")
            for ev in eventos_marca:
                with st.container(border=True):
                    st.markdown(f"**{ev['nombre']}** — `{ev.get('etapa', '')}`")
                    st.caption(f"📅 {ev.get('fecha_inicio')} al {ev.get('fecha_fin')} • 🎯 Meta: **{ev.get('ventas_proyectadas', 0)} unidades** • Objetivo: {ev.get('objetivo', '')}")
        else:
            st.caption(f"No hay eventos previos registrados para {marca_activa} en el Módulo 4.")

        st.markdown("---")
        st.markdown("#### 💡 Generador IA: Ideas de Eventos, Activaciones e Inspiración BTL")
        st.caption("Obtén conceptos frescos de activaciones, experiencias de marca, dinámicas de atracción y sedes estratégicas.")

        zona_prosp = st.text_input(
            "Zona o enfoque de inspiración:",
            value="CDMX y Estado de México (Plazas comerciales, corredores corporativos y activaciones BTL)",
            key=f"zona_prosp_{marca_activa}",
        )

        if st.button(f"✨ Generar Ideas de Eventos e Inspiración para {marca_activa}", type="primary", key=f"btn_prosp_{marca_activa}"):
            if not api_key:
                st.warning("Configura tu token `GEMINI_API_KEY` en la barra lateral.")
            else:
                try:
                    with st.spinner("Creando conceptos de eventos, activaciones e inspiración..."):
                        prompt_insp = f"""
                        Actúa como Director Creativo y de Experiencias BTL en México para la marca: **{marca_activa}**.
                        Zona / contexto: {zona_prosp}.

                        Genera dos secciones estructuradas:
                        ### 1. 🎪 4 Conceptos de Eventos y Activaciones de Alto Impacto
                        Para cada concepto incluye: Nombre creativo, Concepto visual / ambientación, Dinámica de experiencia con el público y Objetivo comercial.

                        ### 2. 💡 Tablero de Inspiración y Alianzas Estratégicas
                        Presenta una tabla Markdown con:
                        | Formato / Experiencia | Concepto Creativo | Sede o Aliado Ideal | Gancho Visual / Diferenciador |
                        """
                        client = genai.Client(api_key=api_key)
                        resp = client.models.generate_content(model="gemini-2.5-flash", contents=prompt_insp)
                        almacen_db["prospeccion_eventos_ia"][marca_activa] = resp.text
                        guardar_datos(db)
                        st.rerun()
                except Exception as e:
                    st.error(f"Error al generar inspiración: {e}")

        resultado_prosp = almacen_db.get("prospeccion_eventos_ia", {}).get(marca_activa, "")
        if resultado_prosp:
            with st.container(border=True):
                st.markdown(resultado_prosp)

    # =========================================================================
    # PESTAÑA 4: PROPUESTAS / PORTAFOLIO (CON ONE-SHEET EDITORIAL DE 1 HOJA)
    # =========================================================================
    with sub4:
        st.markdown(f"### 📂 Propuestas / Portafolio — `{marca_activa}`")
        st.caption("Cada idea o propuesta que archives genera automáticamente su **Lámina Ejecutiva de 1 Hoja (One-Sheet)** resumiendo visualmente tus textos, imágenes y documentos.")

        with st.expander("➕ Archivar Nueva Propuesta o Proyecto de Portafolio", expanded=True):
            v1, v2, v3 = st.columns(3)
            tit_item = v1.text_input("Título de la propuesta / proyecto:", placeholder="Ej. Campaña Lanzamiento / Activación BTL")
            cat_item = v2.selectbox(
                "Categoría:",
                [
                    "📄 Propuesta Comercial",
                    "🏆 Caso de Éxito",
                    "🎨 Identidad / Campaña",
                    "🎬 Producción Audiovisual",
                    "📊 Cotización / Estrategia",
                    "📁 Proyecto Especial",
                ],
            )
            mes_item = v3.selectbox("Cajón Mensual:", meses_ordenados, index=meses_ordenados.index(mes_activo))

            v4, v5 = st.columns(2)
            archivos_bov = v4.file_uploader(
                "Sube imágenes, videos o documentos (PNG, JPG, PDF, Excel, Word):",
                type=EXTENSIONES_BOVEDA,
                accept_multiple_files=True,
                key="up_boveda_multi_m6",
            )
            if archivos_bov:
                v4.caption(f"✅ **{len(archivos_bov)} archivo(s) seleccionados:** {', '.join([f.name for f in archivos_bov])}")

            enlaces_bov_txt = v5.text_area(
                "Enlaces vinculados (Google Sheets, Docs, Drive, Canva — uno por línea):",
                height=105,
                placeholder="https://docs.google.com/spreadsheets/d/...\nhttps://docs.google.com/document/d/...",
            )

            notas_bov = st.text_area(
                "Concepto / Resumen de la propuesta (aparecerá en la presentación de 1 hoja):",
                height=80,
                placeholder="Ej. Desarrollo de identidad visual, campaña en Meta Ads y activación en punto de venta para incrementar posicionamiento y cierre comercial.",
            )

            if st.button("💾 Guardar en Propuestas / Portafolio", type="primary"):
                if not tit_item.strip():
                    st.warning("Escribe un título para guardar la propuesta.")
                else:
                    lista_archivos_guardados = []
                    if archivos_bov:
                        for f_up in archivos_bov:
                            nom_u = f"{uuid.uuid4().hex[:8]}_{f_up.name}"
                            ruta_f = os.path.join(CARPETA_ALMACEN, nom_u)
                            with open(ruta_f, "wb") as f_out:
                                f_out.write(f_up.getbuffer())
                            lista_archivos_guardados.append({
                                "nombre_original": f_up.name,
                                "ruta": ruta_f,
                            })

                    lista_enlaces_guardados = [
                        ln.strip() for ln in enlaces_bov_txt.splitlines() if ln.strip()
                    ]

                    almacen_db["boveda_items"].append({
                        "id": uuid.uuid4().hex[:8],
                        "marca": marca_activa,
                        "mes": mes_item,
                        "titulo": tit_item.strip(),
                        "categoria": cat_item,
                        "archivos": lista_archivos_guardados,
                        "enlaces": lista_enlaces_guardados,
                        "notas": notas_bov.strip(),
                        "fecha_registro": datetime.now().strftime("%d/%m/%Y"),
                    })
                    guardar_datos(db)
                    st.success(f"Propuesta '{tit_item.strip()}' archivada en {mes_item} con su presentación de 1 hoja lista.")
                    st.rerun()

        st.markdown("---")
        filtro_cajon = st.radio(
            "Mostrar expedientes de:",
            [f"📂 Solo cajón activo ({mes_activo})", f"🗄️ Todos los cajones de {marca_activa}"],
            horizontal=True,
            key=f"filtro_bov_{marca_activa}",
        )

        if filtro_cajon.startswith("📂"):
            items_boveda = [
                it for it in almacen_db.get("boveda_items", [])
                if it.get("mes") == mes_activo and it.get("marca") == marca_activa
            ]
        else:
            items_boveda = [
                it for it in almacen_db.get("boveda_items", [])
                if it.get("marca") == marca_activa
            ]

        if not items_boveda:
            st.info(f"Aún no hay propuestas o proyectos archivados en esta vista para **{marca_activa}**.")
        else:
            for it in reversed(items_boveda):
                archivos_item = list(it.get("archivos", []))
                if not archivos_item and it.get("archivo"):
                    archivos_item = [{
                        "nombre_original": os.path.basename(it["archivo"]),
                        "ruta": it["archivo"],
                    }]

                enlaces_item = list(it.get("enlaces", []))
                if not enlaces_item and it.get("enlace"):
                    enlaces_item = [it["enlace"]]

                with st.container(border=True):
                    head_c1, head_c2 = st.columns([4, 1])
                    head_c1.markdown(f"#### {it['titulo']}  —  `{it['categoria']}`")
                    head_c1.caption(f"🏢 {it['marca']} • 📂 Cajón: **{it['mes']}** • Registrado: {it.get('fecha_registro', '')} • 📎 {len(archivos_item)} archivo(s) • 🔗 {len(enlaces_item)} enlace(s)")

                    if head_c2.button("🗑️ Eliminar", key=f"del_bov_{it['id']}", use_container_width=True):
                        for a_dict in archivos_item:
                            r_del = a_dict.get("ruta", "")
                            if r_del and os.path.exists(r_del):
                                try:
                                    os.remove(r_del)
                                except Exception:
                                    pass
                        almacen_db["boveda_items"] = [x for x in almacen_db["boveda_items"] if x["id"] != it["id"]]
                        guardar_datos(db)
                        st.rerun()

                    # LÁMINA EDITORIAL DE 1 HOJA (ONE-SHEET BRIEF)
                    one_sheet_img = _generar_one_sheet_propuesta_pil(it, marca_activa)
                    st.image(one_sheet_img, caption=f"Presentación Ejecutiva (1 Hoja) — {it['titulo']}", use_container_width=True)

                    dl1, dl2 = st.columns(2)
                    slug_tit = re.sub(r"[^a-zA-Z0-9_-]", "_", it["titulo"])[:30]
                    dl1.download_button(
                        label="📥 Descargar Presentación 1 Hoja (PDF)",
                        data=_one_sheet_a_bytes(one_sheet_img, "PDF"),
                        file_name=f"Propuesta_{slug_tit}.pdf",
                        mime="application/pdf",
                        type="primary",
                        key=f"dl_pdf_os_{it['id']}",
                        use_container_width=True,
                    )
                    dl2.download_button(
                        label="🖼️ Descargar Lámina (PNG Alta Res.)",
                        data=_one_sheet_a_bytes(one_sheet_img, "PNG"),
                        file_name=f"Propuesta_{slug_tit}.png",
                        mime="image/png",
                        key=f"dl_png_os_{it['id']}",
                        use_container_width=True,
                    )

                    if it.get("notas"):
                        st.write(it["notas"])

                    if enlaces_item:
                        cols_links = st.columns(min(len(enlaces_item), 3))
                        for idx_l, url_ext in enumerate(enlaces_item):
                            lbl_btn = _etiqueta_enlace_externo(url_ext)
                            cols_links[idx_l % 3].link_button(lbl_btn, url_ext, use_container_width=True)

                    if archivos_item:
                        cols_files = st.columns(min(len(archivos_item), 3))
                        for idx_f, a_info in enumerate(archivos_item):
                            ruta_f = a_info.get("ruta", "")
                            nom_orig = a_info.get("nombre_original", os.path.basename(ruta_f))
                            icono_f = _obtener_icono_archivo(nom_orig)
                            col_target = cols_files[idx_f % 3]

                            with col_target:
                                if ruta_f and os.path.exists(ruta_f):
                                    if _es_video(ruta_f):
                                        st.video(ruta_f)
                                    with open(ruta_f, "rb") as f_dl:
                                        st.download_button(
                                            label=f"{icono_f} {nom_orig[:28]}",
                                            data=f_dl.read(),
                                            file_name=nom_orig,
                                            key=f"dl_bov_{it['id']}_{idx_f}",
                                            use_container_width=True,
                                        )
                                else:
                                    st.caption(f"⚠️ Archivo no encontrado: {nom_orig}")