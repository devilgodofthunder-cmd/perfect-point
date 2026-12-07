import io
import re
import html as html_lib
import json
import uuid
import calendar
from pathlib import Path
from datetime import datetime, date, timedelta
from urllib.parse import urlparse, parse_qs, unquote, quote_plus
import requests
import pandas as pd
import streamlit as st
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from storage import guardar_datos

ETAPAS_EVENTO = [
    "📝 Borrador (Para Junta)",
    "🤝 En Junta / Revisión",
    "✅ Aprobado en Ejecución",
    "🏆 Completado / Realizado",
    "❌ Cancelado",
]

ETAPAS_APROBADAS_TALENTO = {
    "✅ Aprobado en Ejecución",
    "🏆 Completado / Realizado",
}

OPCIONES_DECISION = [
    "⏳ Pendiente",
    "✅ Aprobado",
    "❌ No aprobado",
]

MESES_ES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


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


def _formatear_direccion_nominatim_mx(address_dict: dict) -> str:
    """Formatea componentes estructurados al estilo Google Maps México:
    Calle Número, Colonia, Alcaldía/Municipio, C.P. Ciudad, Estado"""
    if not address_dict:
        return ""

    calle = address_dict.get("road") or address_dict.get("pedestrian") or address_dict.get("avenue") or ""
    numero = address_dict.get("house_number") or ""
    calle_num = f"{calle} {numero}".strip()

    colonia = (
        address_dict.get("neighbourhood")
        or address_dict.get("suburb")
        or address_dict.get("quarter")
        or address_dict.get("residential")
        or ""
    )
    alcaldia = (
        address_dict.get("borough")
        or address_dict.get("city_district")
        or address_dict.get("municipality")
        or address_dict.get("county")
        or ""
    )
    cp = address_dict.get("postcode") or ""
    ciudad = address_dict.get("city") or address_dict.get("town") or address_dict.get("village") or ""
    estado = address_dict.get("state") or ""

    if "ciudad de méxico" in estado.lower() or "ciudad de méxico" in ciudad.lower():
        ciudad_estado = f"{cp} Ciudad de México, CDMX".strip()
    else:
        cp_ciudad = f"{cp} {ciudad}".strip()
        ciudad_estado = ", ".join(p for p in [cp_ciudad, estado] if p)

    partes = []
    for p in [calle_num, colonia, alcaldia, ciudad_estado]:
        if p and p not in partes:
            partes.append(p)

    return ", ".join(partes)


def _extraer_info_google_maps(entrada: str, google_api_key: str = "") -> dict:
    """
    A partir de una URL de Google Maps (larga o corta) o búsqueda de lugar,
    resuelve redirecciones y obtiene la dirección escrita completa estilo Google Maps
    (Ej. Calz. de la Viga 146, Jamaica, Venustiano Carranza, 15800 Ciudad de México, CDMX).
    """
    texto = (entrada or "").strip()
    if not texto:
        return {"url_maps": "", "direccion": ""}

    headers_http = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "es-MX,es;q=0.9",
    }

    url_final = texto
    html_maps = ""
    es_url = bool(re.match(r"^https?://", texto, re.IGNORECASE))

    if es_url:
        try:
            resp = requests.get(texto, allow_redirects=True, timeout=12, headers=headers_http)
            if resp.url:
                url_final = resp.url
            html_maps = resp.text or ""
        except Exception:
            url_final = texto

        # 1. Intentar leer dirección oficial directamente desde meta tags de Google Maps
        if html_maps:
            m_meta = re.search(
                r'<meta[^>]+(?:property="og:description"|name="description")[^>]+content="([^"]+)"',
                html_maps,
                re.IGNORECASE,
            )
            if m_meta:
                desc_meta = html_lib.unescape(m_meta.group(1)).strip()
                if any(c.isdigit() for c in desc_meta) and "," in desc_meta and "google" not in desc_meta.lower():
                    dir_limpia = desc_meta.split("·")[0].strip()
                    if len(dir_limpia) > 12:
                        return {"url_maps": texto, "direccion": dir_limpia}

        # 2. Extraer coordenadas exactas del pin (!3dLAT!4dLNG tiene prioridad sobre @LAT,LNG)
        m_pin = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", url_final)
        m_at = re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", url_final)
        m_q = re.search(r"[?&](?:q|query|ll)=(-?\d+\.\d+),(-?\d+\.\d+)", url_final)
        m_coords = m_pin or m_q or m_at

        lugar_url = ""
        m_place = re.search(r"/place/([^/@?]+)", url_final)
        if m_place:
            lugar_url = unquote(m_place.group(1)).replace("+", " ").strip()
        else:
            qs = parse_qs(urlparse(url_final).query)
            if "q" in qs and qs["q"]:
                lugar_url = qs["q"][0].strip()

        if m_coords:
            lat, lng = m_coords.group(1), m_coords.group(2)

            if google_api_key:
                try:
                    g_resp = requests.get(
                        "https://maps.googleapis.com/maps/api/geocode/json",
                        params={"latlng": f"{lat},{lng}", "key": google_api_key, "language": "es", "region": "mx"},
                        timeout=10,
                    ).json()
                    if g_resp.get("results"):
                        dir_g = g_resp["results"][0].get("formatted_address", "")
                        if dir_g:
                            return {"url_maps": texto, "direccion": dir_g}
                except Exception:
                    pass

            try:
                nom_resp = requests.get(
                    "https://nominatim.openstreetmap.org/reverse",
                    params={
                        "lat": lat,
                        "lon": lng,
                        "format": "jsonv2",
                        "addressdetails": 1,
                        "zoom": 18,
                        "accept-language": "es",
                    },
                    headers=headers_http,
                    timeout=10,
                ).json()
                dir_fmt = _formatear_direccion_nominatim_mx(nom_resp.get("address", {}))
                if dir_fmt:
                    return {"url_maps": texto, "direccion": dir_fmt}
                if nom_resp.get("display_name"):
                    return {"url_maps": texto, "direccion": nom_resp["display_name"]}
            except Exception:
                pass

        if lugar_url:
            res_lugar = _extraer_info_google_maps(lugar_url, google_api_key)
            return {"url_maps": texto, "direccion": res_lugar["direccion"] or lugar_url}

        return {"url_maps": texto, "direccion": ""}

    # 3. Si el usuario escribió texto (ej. "Circo Volador" o "Circo Volador CDMX")
    url_generada = f"https://www.google.com/maps/search/?api=1&query={quote_plus(texto)}"

    if google_api_key:
        try:
            g_resp = requests.get(
                "https://maps.googleapis.com/maps/api/geocode/json",
                params={"address": texto, "key": google_api_key, "language": "es", "region": "mx"},
                timeout=10,
            ).json()
            if g_resp.get("results"):
                res0 = g_resp["results"][0]
                dir_g = res0.get("formatted_address", "")
                place_id = res0.get("place_id", "")
                if place_id:
                    url_generada = f"https://www.google.com/maps/search/?api=1&query={quote_plus(texto)}&query_place_id={place_id}"
                if dir_g:
                    return {"url_maps": url_generada, "direccion": dir_g}
        except Exception:
            pass

    consultas_nom = [texto]
    if "méxico" not in texto.lower() and "mexico" not in texto.lower():
        consultas_nom.append(f"{texto}, México")

    for q_nom in consultas_nom:
        try:
            nom_s = requests.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": q_nom,
                    "format": "jsonv2",
                    "addressdetails": 1,
                    "limit": 1,
                    "accept-language": "es",
                },
                headers=headers_http,
                timeout=10,
            ).json()
            if isinstance(nom_s, list) and nom_s:
                top = nom_s[0]
                dir_fmt = _formatear_direccion_nominatim_mx(top.get("address", {}))
                if not dir_fmt:
                    dir_fmt = top.get("display_name", texto)
                return {"url_maps": url_generada, "direccion": dir_fmt}
        except Exception:
            continue

    return {"url_maps": url_generada, "direccion": texto}


# =============================================================================
# CALLBACKS SEGUROS DE SESSION_STATE PARA JALAR DIRECCIÓN DE GOOGLE MAPS
# =============================================================================
def _cb_jalar_direccion_nuevo(google_api_key: str):
    consulta = st.session_state.get("new_ev_maps_query", "").strip()
    if not consulta:
        return
    res = _extraer_info_google_maps(consulta, google_api_key)
    st.session_state["new_ev_url_maps"] = res["url_maps"]
    if res["direccion"]:
        st.session_state["new_ev_dir_completa"] = res["direccion"]


def _cb_jalar_direccion_editar(db, ev_actual, id_ev_activo: str, google_api_key: str):
    key_in = f"ed_maps_in_{id_ev_activo}"
    key_dir = f"ed_dir_comp_{id_ev_activo}"
    consulta = st.session_state.get(key_in, "").strip()
    if not consulta:
        return
    res = _extraer_info_google_maps(consulta, google_api_key)
    ev_actual["url_maps"] = res["url_maps"]
    st.session_state[key_in] = res["url_maps"]
    if res["direccion"]:
        ev_actual["direccion_completa"] = res["direccion"]
        st.session_state[key_dir] = res["direccion"]
    _persistir_todo(db)


def _asegurar_stock_marca(db, marca_activa):
    if "stock_inventario" not in db or not isinstance(db["stock_inventario"], dict):
        db["stock_inventario"] = {}
    if marca_activa not in db["stock_inventario"] or not isinstance(db["stock_inventario"][marca_activa], list):
        db["stock_inventario"][marca_activa] = []
    return db["stock_inventario"][marca_activa]


def _obtener_decision_item(item):
    if "decision" in item and item["decision"] in OPCIONES_DECISION:
        return item["decision"]
    return "✅ Aprobado" if item.get("aprobado") else "⏳ Pendiente"


def _calcular_avance_evento(ev):
    etapa = ev.get("etapa", ETAPAS_EVENTO[0])
    if etapa == "🏆 Completado / Realizado":
        return 100.0
    if etapa == "❌ Cancelado":
        return 0.0

    checklist = ev.get("checklist", [])
    activos = [i for i in checklist if _obtener_decision_item(i) != "❌ No aprobado"]

    if not activos:
        mapa_etapas = {
            "📝 Borrador (Para Junta)": 15.0,
            "🤝 En Junta / Revisión": 40.0,
            "✅ Aprobado en Ejecución": 75.0,
        }
        return mapa_etapas.get(etapa, 10.0)

    puntos = 0.0
    for item in activos:
        dec = _obtener_decision_item(item)
        if dec == "✅ Aprobado":
            puntos += 0.5
        if item.get("pagado"):
            puntos += 0.5

    return round((puntos / len(activos)) * 100, 1)


def _formatear_rango_fechas(f_ini_str, f_fin_str):
    try:
        d1 = datetime.strptime(f_ini_str, "%Y-%m-%d").date()
        d2 = datetime.strptime(f_fin_str, "%Y-%m-%d").date()
        dias = (d2 - d1).days + 1
        if d1 == d2:
            return f"{d1.strftime('%d/%m/%Y')} (1 día)"
        return f"{d1.strftime('%d/%m/%Y')} al {d2.strftime('%d/%m/%Y')} ({dias} días)"
    except Exception:
        return f"{f_ini_str} - {f_fin_str}"


def _calcular_totales_presupuesto(checklist):
    total_cotizado = sum(float(i.get("costo", 0)) for i in checklist)
    total_aprobado = sum(
        float(i.get("costo", 0))
        for i in checklist
        if _obtener_decision_item(i) == "✅ Aprobado"
    )
    total_pagado = sum(
        float(i.get("costo", 0))
        for i in checklist
        if i.get("pagado") and _obtener_decision_item(i) != "❌ No aprobado"
    )
    return total_cotizado, total_aprobado, total_pagado


# =============================================================================
# GENERACIÓN E IMPORTACIÓN DE PLANTILLA EXCEL (.XLSX)
# =============================================================================
def _generar_plantilla_excel_bytes(marca_activa, todas_las_marcas):
    wb = Workbook()
    ws = wb.active
    ws.title = "Requerimiento Evento"

    fill_navy = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    fill_slate = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
    fill_input = PatternFill(start_color="F8FAFC", end_color="F8FAFC", fill_type="solid")
    fill_note = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")

    font_sec = Font(color="FFFFFF", bold=True, size=11)
    font_lbl = Font(color="0F172A", bold=True, size=10)
    font_val = Font(color="1E293B", size=10)
    font_hint = Font(color="475569", italic=True, size=9)

    borde = Border(
        left=Side(style="thin", color="CBD5E1"),
        right=Side(style="thin", color="CBD5E1"),
        top=Side(style="thin", color="CBD5E1"),
        bottom=Side(style="thin", color="CBD5E1"),
    )

    ws.merge_cells("A1:F1")
    ws["A1"] = f"PLANTILLA DE REQUERIMIENTO DE EVENTO  |  Marcas disponibles: {', '.join(todas_las_marcas)}"
    ws["A1"].fill = fill_note
    ws["A1"].font = Font(color="1E3A8A", bold=True, size=10)
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 24

    ws.merge_cells("A3:F3")
    ws["A3"] = "1. DATOS GENERALES DEL EVENTO"
    ws["A3"].fill = fill_navy
    ws["A3"].font = font_sec
    ws.row_dimensions[3].height = 24

    fecha_sugerida = (date.today() + timedelta(days=7)).strftime("%Y-%m-%d")
    campos_sec1 = [
        ("Nombre del Evento *:", "", "Ej. Rodada Nocturna / Open House Fin de Mes"),
        ("Marcas Asociadas (separadas por coma) *:", marca_activa, "Si participan varias marcas, sepáralas con coma"),
        ("¿Quién lo solicita?:", "", "Ej. Gerencia de Ventas / Sucursal Ecatepec"),
        ("Responsable de Marketing:", "Área de Marketing", "Nombre del responsable asignado"),
        ("Fecha de Inicio (AAAA-MM-DD) *:", fecha_sugerida, "Formato Año-Mes-Día (Ej. 2026-11-28)"),
        ("Fecha de Término (AAAA-MM-DD) *:", fecha_sugerida, "Si es de 1 día, pon la misma fecha de inicio"),
        ("Horario del Evento:", "10:00 AM a 06:00 PM", "Horario operativo del evento"),
        ("Enlace de Google Maps:", "", "Pega aquí el link de Google Maps de la ubicación"),
        ("Dirección Completa Escrita:", "", "Si pegas el link arriba, el sistema jalará la dirección escrita automáticamente"),
        ("Meta de Ventas Proyectadas (Unidades):", 0, "Número entero de unidades proyectadas"),
        ("Objetivo del Evento:", "", "Ej. Generar 80 cotizaciones en piso y cerrar 15 unidades"),
        ("Alcance y Detalles Generales:", "", "Ej. Carpa exterior, exhibición de gama, registro de prospectos"),
    ]

    r_idx = 4
    for lbl, val_def, hint in campos_sec1:
        ws.row_dimensions[r_idx].height = 22
        c_lbl = ws.cell(row=r_idx, column=1, value=lbl)
        c_lbl.font = font_lbl
        c_lbl.border = borde

        ws.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=4)
        c_val = ws.cell(row=r_idx, column=2, value=val_def)
        c_val.font = font_val
        c_val.fill = fill_input
        c_val.border = borde
        ws.cell(row=r_idx, column=3).border = borde
        ws.cell(row=r_idx, column=4).border = borde

        ws.merge_cells(start_row=r_idx, start_column=5, end_row=r_idx, end_column=6)
        c_hint = ws.cell(row=r_idx, column=5, value=hint)
        c_hint.font = font_hint
        c_hint.border = borde
        ws.cell(row=r_idx, column=6).border = borde
        r_idx += 1

    r_idx += 1
    ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=6)
    ws.cell(row=r_idx, column=1, value="2. LOGÍSTICA INTERNA Y DINÁMICAS (Opcional - Llenar solo si incluye logística)").fill = fill_slate
    ws.cell(row=r_idx, column=1).font = font_sec
    ws.row_dimensions[r_idx].height = 24
    r_idx += 1

    campos_sec2 = [
        ("¿Incluir Logística Interna en el Brief? (Sí / No):", "No", "Escribe 'Sí' si deseas incluir horarios de comida, descansos y dinámicas"),
        ("Dinámicas Internas del Evento:", "", "Ej. Pruebas de manejo, tómbola de regalos, dinámica de cierre en piso"),
        ("Horarios de Comida y Descanso del Equipo:", "", "Ej. Comida escalonada 2:00 PM a 3:00 PM, descansos de 15 min"),
        ("Elementos Externos / Edecanes / Dinámica Externa:", "", "Ej. 2 edecanes de 11:00 AM a 5:00 PM, volanteo exterior, animador"),
    ]

    for lbl, val_def, hint in campos_sec2:
        ws.row_dimensions[r_idx].height = 24
        c_lbl = ws.cell(row=r_idx, column=1, value=lbl)
        c_lbl.font = font_lbl
        c_lbl.border = borde

        ws.merge_cells(start_row=r_idx, start_column=2, end_row=r_idx, end_column=4)
        c_val = ws.cell(row=r_idx, column=2, value=val_def)
        c_val.font = font_val
        c_val.fill = fill_input
        c_val.border = borde
        ws.cell(row=r_idx, column=3).border = borde
        ws.cell(row=r_idx, column=4).border = borde

        ws.merge_cells(start_row=r_idx, start_column=5, end_row=r_idx, end_column=6)
        c_hint = ws.cell(row=r_idx, column=5, value=hint)
        c_hint.font = font_hint
        c_hint.border = borde
        ws.cell(row=r_idx, column=6).border = borde
        r_idx += 1

    r_idx += 1
    ws.merge_cells(start_row=r_idx, start_column=1, end_row=r_idx, end_column=6)
    ws.cell(row=r_idx, column=1, value="3. CHECKLIST DE REQUERIMIENTOS Y PRESUPUESTO DESGLOSADO").fill = fill_navy
    ws.cell(row=r_idx, column=1).font = font_sec
    ws.row_dimensions[r_idx].height = 24
    r_idx += 1

    headers_chk = [
        "Concepto / Material / Servicio",
        "Costo Estimado ($)",
        "Nota / Estatus de Stock (Ej. Hay en stock)",
        "Responsable",
        "¿Es Talento? (Sí / No)",
        "¿Qué necesitamos del Talento? (Solo si es Talento)",
    ]
    ws.row_dimensions[r_idx].height = 22
    for c_i, h_txt in enumerate(headers_chk, 1):
        cell_h = ws.cell(row=r_idx, column=c_i, value=h_txt)
        cell_h.fill = fill_slate
        cell_h.font = font_sec
        cell_h.alignment = Alignment(horizontal="center", vertical="center")
        cell_h.border = borde
    r_idx += 1

    fila_inicio_items = r_idx
    for _ in range(20):
        ws.row_dimensions[r_idx].height = 20
        for c_i in range(1, 7):
            celda = ws.cell(row=r_idx, column=c_i, value="")
            celda.border = borde
            celda.fill = fill_input
            if c_i == 2:
                celda.number_format = '"$"#,##0.00'
        r_idx += 1
    fila_fin_items = r_idx - 1

    ws.row_dimensions[r_idx].height = 24
    c_tot_lbl = ws.cell(row=r_idx, column=1, value="PRESUPUESTO TOTAL COTIZADO:")
    c_tot_lbl.font = Font(bold=True, color="0F172A", size=11)
    c_tot_lbl.alignment = Alignment(horizontal="right", vertical="center")

    c_tot_val = ws.cell(row=r_idx, column=2, value=f"=SUM(B{fila_inicio_items}:B{fila_fin_items})")
    c_tot_val.font = Font(bold=True, color="0F172A", size=11)
    c_tot_val.number_format = '"$"#,##0.00'
    c_tot_val.fill = fill_note
    c_tot_val.border = borde

    ws.column_dimensions["A"].width = 40
    ws.column_dimensions["B"].width = 20
    ws.column_dimensions["C"].width = 30
    ws.column_dimensions["D"].width = 24
    ws.column_dimensions["E"].width = 20
    ws.column_dimensions["F"].width = 38

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def _parsear_fecha_excel(val_raw, fallback_date):
    if val_raw is None or str(val_raw).strip() == "":
        return fallback_date.strftime("%Y-%m-%d")
    if isinstance(val_raw, (datetime, date, pd.Timestamp)):
        return val_raw.strftime("%Y-%m-%d")
    txt = str(val_raw).strip()
    try:
        return pd.to_datetime(txt, dayfirst="/" in txt).strftime("%Y-%m-%d")
    except Exception:
        return fallback_date.strftime("%Y-%m-%d")


def _importar_evento_desde_excel(archivo_xlsx, todas_las_marcas, marca_activa, google_api_key=""):
    df = pd.read_excel(archivo_xlsx, header=None).fillna("")
    matriz = df.values.tolist()

    campos = {}
    fila_header_checklist = -1

    for idx_r, row in enumerate(matriz):
        col0 = str(row[0]).strip() if len(row) > 0 else ""
        col0_up = col0.upper()
        col1 = row[1] if len(row) > 1 else ""

        if "CONCEPTO" in col0_up and ("MATERIAL" in col0_up or "SERVICIO" in col0_up or len(row) >= 3):
            fila_header_checklist = idx_r
            break

        if col0:
            campos[col0_up] = col1

    def _buscar_campo(clave_parcial, default=""):
        for k, v in campos.items():
            if clave_parcial in k:
                return str(v).strip()
        return default

    nombre_ev = _buscar_campo("NOMBRE DEL EVENTO", "")
    if not nombre_ev:
        raise ValueError("El archivo Excel no tiene escrito el 'Nombre del Evento'.")

    marcas_raw = _buscar_campo("MARCAS ASOCIADAS", marca_activa)
    marcas_detectadas = []
    for m_part in marcas_raw.split(","):
        m_clean = m_part.strip()
        match_m = next((m for m in todas_las_marcas if m.lower() == m_clean.lower()), None)
        if match_m and match_m not in marcas_detectadas:
            marcas_detectadas.append(match_m)
    if not marcas_detectadas:
        marcas_detectadas = [marca_activa]

    solicitante = _buscar_campo("SOLICITA", "Solicitud vía Excel") or "Solicitud vía Excel"
    resp_mkt = _buscar_campo("RESPONSABLE DE MARKETING", "Área de Marketing") or "Área de Marketing"

    f_ini_raw = next((v for k, v in campos.items() if "FECHA DE INICIO" in k), "")
    f_fin_raw = next((v for k, v in campos.items() if "FECHA DE TÉRMINO" in k or "FECHA DE TERMINO" in k), "")
    fecha_ini_str = _parsear_fecha_excel(f_ini_raw, date.today() + timedelta(days=7))
    fecha_fin_str = _parsear_fecha_excel(f_fin_raw, datetime.strptime(fecha_ini_str, "%Y-%m-%d").date())

    horario = _buscar_campo("HORARIO DEL EVENTO", "Por definir") or "Por definir"

    url_maps_xl = _buscar_campo("GOOGLE MAPS", "")
    dir_escrita_xl = _buscar_campo("DIRECCIÓN COMPLETA", _buscar_campo("DIRECCION COMPLETA", ""))

    if url_maps_xl and not dir_escrita_xl:
        geo_xl = _extraer_info_google_maps(url_maps_xl, google_api_key)
        url_maps_xl = geo_xl["url_maps"] or url_maps_xl
        dir_escrita_xl = geo_xl["direccion"]
    elif dir_escrita_xl and not url_maps_xl:
        geo_xl = _extraer_info_google_maps(dir_escrita_xl, google_api_key)
        url_maps_xl = geo_xl["url_maps"]

    vta_raw = _buscar_campo("META DE VENTAS", "0")
    try:
        ventas_u = int(round(float(str(vta_raw).replace(",", "").strip() or 0)))
    except Exception:
        ventas_u = 0

    objetivo = _buscar_campo("OBJETIVO DEL EVENTO", "")
    alcance = _buscar_campo("ALCANCE", "")

    flag_log = _buscar_campo("INCLUIR LOGÍSTICA", _buscar_campo("INCLUIR LOGISTICA", "No")).lower()
    din_internas = _buscar_campo("DINÁMICAS INTERNAS", _buscar_campo("DINAMICAS INTERNAS", ""))
    hor_comida = _buscar_campo("HORARIOS DE COMIDA", "")
    elem_externos = _buscar_campo("ELEMENTOS EXTERNOS", "")

    incluir_logistica = (
        flag_log in ("si", "sí", "yes", "true", "1")
        or bool(din_internas or hor_comida or elem_externos)
    )

    checklist = []
    if fila_header_checklist != -1:
        for r in range(fila_header_checklist + 1, len(matriz)):
            row = matriz[r]
            concepto = str(row[0]).strip() if len(row) > 0 else ""
            if not concepto or "PRESUPUESTO TOTAL" in concepto.upper():
                continue

            costo_raw = str(row[1]).replace("$", "").replace(",", "").strip() if len(row) > 1 else "0"
            try:
                costo_val = float(costo_raw) if costo_raw else 0.0
            except Exception:
                costo_val = 0.0

            nota_val = str(row[2]).strip() if len(row) > 2 else ""
            resp_val = str(row[3]).strip() if len(row) > 3 else ""
            es_tal_raw = str(row[4]).strip().lower() if len(row) > 4 else ""
            es_tal_val = es_tal_raw in ("si", "sí", "yes", "true", "1", "x")
            req_tal_val = str(row[5]).strip() if len(row) > 5 else ""

            checklist.append({
                "id": uuid.uuid4().hex[:6],
                "concepto": concepto,
                "costo": costo_val,
                "nota": nota_val,
                "responsable": resp_val or "Por asignar",
                "decision": "⏳ Pendiente",
                "aprobado": False,
                "pagado": False,
                "es_talento": es_tal_val,
                "requerimientos_talento": req_tal_val,
            })

    return {
        "id": uuid.uuid4().hex[:8],
        "nombre": nombre_ev,
        "marcas": marcas_detectadas,
        "solicitante": solicitante,
        "responsable_mkt": resp_mkt,
        "etapa": ETAPAS_EVENTO[0],
        "fecha_inicio": fecha_ini_str,
        "fecha_fin": max(fecha_ini_str, fecha_fin_str),
        "horario": horario,
        "url_maps": url_maps_xl,
        "direccion_completa": dir_escrita_xl,
        "ventas_proyectadas": ventas_u,
        "objetivo": objetivo,
        "descripcion": alcance,
        "incluir_logistica": incluir_logistica,
        "dinamicas_internas": din_internas,
        "horarios_comida": hor_comida,
        "elementos_externos": elem_externos,
        "checklist": checklist,
    }


# =============================================================================
# GESTIÓN DE STOCK DISPONIBLE (CONECTADO CON MÓDULO 1 PRESUPUESTO)
# =============================================================================
def _render_apartado_stock_disponible(db, marca_activa):
    lista_stock = _asegurar_stock_marca(db, marca_activa)

    st.markdown("### 📦 Stock disponible")
    st.caption(
        "Aquí se reflejan automáticamente los materiales comprados desde **Presupuestos (Módulo 1)** "
        "y puedes descontar las piezas utilizadas en cada evento para saber cuándo pedir más."
    )

    with st.container(border=True):
        st.markdown("**➕ Registrar / Ajustar artículo manualmente**")
        a1, a2, a3, a4, a5 = st.columns([2.2, 1.1, 1.1, 1.1, 1.0])
        art_nom = a1.text_input("Artículo:", placeholder="Ej. Flyers / Tazas / Portagafetes", key="m4_stk_nom")
        art_cant = a2.number_input("Cantidad:", min_value=1, step=10, value=50, key="m4_stk_cant")
        art_uni = a3.selectbox("Unidad:", ["piezas", "paquetes", "cajas", "kits", "metros"], key="m4_stk_uni")
        art_min = a4.number_input("Alerta mín.:", min_value=0, step=10, value=50, key="m4_stk_min")
        a5.write("")
        a5.write("")
        if a5.button("Guardar", key="m4_btn_add_stk", use_container_width=True):
            if art_nom.strip():
                ahora_str = datetime.now().strftime("%d/%m/%Y %H:%M")
                existente = next((x for x in lista_stock if x.get("articulo", "").strip().lower() == art_nom.strip().lower()), None)
                if existente:
                    existente["cantidad"] = int(existente.get("cantidad", 0)) + int(art_cant)
                    existente["unidad"] = art_uni
                    existente["minimo_alerta"] = int(art_min)
                    existente["ultima_actualizacion"] = ahora_str
                else:
                    lista_stock.append({
                        "articulo": art_nom.strip(),
                        "cantidad": int(art_cant),
                        "unidad": art_uni,
                        "minimo_alerta": int(art_min),
                        "ultima_actualizacion": ahora_str,
                        "historial": [],
                    })
                _persistir_todo(db)
                st.success(f"Stock de '{art_nom.strip()}' actualizado.")
                st.rerun()

    if not lista_stock:
        st.info("No hay artículos en stock todavía. Cuando registres un pago en Presupuesto marcando 'Sumar a Stock', aparecerá aquí.")
        return

    for idx, item in enumerate(lista_stock):
        cant_actual = int(item.get("cantidad", 0))
        min_alerta = int(item.get("minimo_alerta", 50))
        unidad = item.get("unidad", "piezas")
        bajo = cant_actual <= min_alerta

        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([2.6, 1.3, 1.3, 0.7])
            estado_badge = "🔴 **Pedir más (stock bajo)**" if bajo else "🟢 **Disponible**"
            c1.markdown(f"**{item['articulo']}** — **{cant_actual:,} {unidad}**")
            c1.caption(f"{estado_badge} • Mínimo sugerido: {min_alerta} {unidad}")

            usar_cant = c2.number_input(
                "Usar en evento:",
                min_value=1,
                max_value=max(1, cant_actual),
                value=min(10, max(1, cant_actual)),
                step=5,
                key=f"m4_use_qty_{idx}",
            )
            c3.write("")
            if c3.button("➖ Descontar uso", key=f"m4_btn_use_{idx}", disabled=(cant_actual <= 0), use_container_width=True):
                item["cantidad"] = max(0, cant_actual - int(usar_cant))
                item["ultima_actualizacion"] = datetime.now().strftime("%d/%m/%Y %H:%M")
                _persistir_todo(db)
                st.rerun()

            c4.write("")
            if c4.button("🗑️", key=f"m4_del_stk_{idx}", help="Eliminar artículo del stock"):
                lista_stock.pop(idx)
                _persistir_todo(db)
                st.rerun()


# =============================================================================
# GENERADOR DE DOCUMENTO BRIEF EJECUTIVO (PRINCIPAL)
# =============================================================================
def _generar_html_brief(ev):
    avance = _calcular_avance_evento(ev)
    rango_fechas = _formatear_rango_fechas(ev.get("fecha_inicio", ""), ev.get("fecha_fin", ""))
    marcas_lista = ev.get("marcas", [])
    marcas_txt = "  •  ".join(m.upper() for m in marcas_lista) if marcas_lista else "GENERAL"
    checklist = ev.get("checklist", [])
    ventas_unidades = int(round(float(ev.get("ventas_proyectadas", 0))))

    total_cotizado, total_autorizado, total_pagado = _calcular_totales_presupuesto(checklist)

    url_maps = str(ev.get("url_maps", "")).strip()
    direccion_completa = str(ev.get("direccion_completa", "")).strip()

    ubicacion_html = ""
    if direccion_completa or url_maps:
        link_tag = (
            f"<div style='margin-top:6px;'><a href='{url_maps}' target='_blank' style='color:#1D4ED8; font-weight:700; text-decoration:underline;'>🗺️ Abrir ubicación en Google Maps ↗</a></div>"
            if url_maps else ""
        )
        ubicacion_html = f"""
        <div class="location-banner">
            <div style="font-size:11px; font-weight:800; color:#1E3A8A; text-transform:uppercase; letter-spacing:0.6px; margin-bottom:4px;">
                📍 Dirección y Ubicación del Evento
            </div>
            <div style="font-size:14.5px; font-weight:700; color:#0F172A; line-height:1.45;">
                {direccion_completa or 'Dirección escrita pendiente de capturar'}
            </div>
            {link_tag}
        </div>
        """

    alcance_base = ev.get("descripcion", "").strip() or "Sin descripción adicional."
    logistica_html = ""
    if ev.get("incluir_logistica"):
        items_log = []
        if str(ev.get("dinamicas_internas", "")).strip():
            items_log.append(f"<li><strong>Dinámicas internas:</strong> {ev['dinamicas_internas']}</li>")
        if str(ev.get("horarios_comida", "")).strip():
            items_log.append(f"<li><strong>Horarios de comida y descanso:</strong> {ev['horarios_comida']}</li>")
        if str(ev.get("elementos_externos", "")).strip():
            items_log.append(f"<li><strong>Elementos / Personal externo (edecanes, etc.):</strong> {ev['elementos_externos']}</li>")

        if items_log:
            logistica_html = f"""
            <div style="margin-top:12px; padding-top:10px; border-top:1px dashed #CBD5E1;">
                <div style="font-size:11.5px; font-weight:800; color:#1E3A8A; text-transform:uppercase; margin-bottom:6px;">
                    Logística Interna y Dinámicas
                </div>
                <ul style="margin:0; padding-left:18px; font-size:13px; color:#1E293B; line-height:1.5;">
                    {''.join(items_log)}
                </ul>
            </div>
            """

    if not checklist:
        lista_html = "<p style='color:#64748B; font-style:italic;'>Aún no se han agregado conceptos al presupuesto del evento.</p>"
    else:
        filas_html = ""
        for idx, item in enumerate(checklist, 1):
            dec = _obtener_decision_item(item)
            nota = str(item.get("nota", "")).strip()
            nota_txt = f" <span style='color:#475569; font-style:italic;'>({nota})</span>" if nota else ""
            talento_badge = " <span class='badge badge-talent'>🎭 Talento</span>" if item.get("es_talento") else ""
            resp = item.get("responsable", "Por asignar") or "Por asignar"
            costo = float(item.get("costo", 0))

            if item.get("pagado"):
                icono = "✔"
                badge = "<span class='badge badge-paid'>Autorizado • Pagado</span>"
            elif dec == "✅ Aprobado":
                icono = "◉"
                badge = "<span class='badge badge-app'>Autorizado</span>"
            elif dec == "❌ No aprobado":
                icono = "✕"
                badge = "<span class='badge badge-rej'>No autorizado</span>"
            else:
                icono = "○"
                badge = "<span class='badge badge-pend'>Pendiente</span>"

            tachado = "text-decoration: line-through; opacity: 0.55;" if dec == "❌ No aprobado" else ""

            filas_html += f"""
            <tr style='{tachado}'>
                <td style='width:38px; font-weight:700; color:#1E293B;'>{idx}. {icono}</td>
                <td>
                    <strong style='color:#0F172A;'>{item.get('concepto', '')}</strong>{talento_badge}{nota_txt}<br>
                    <small style='color:#64748B;'>Responsable: {resp}</small>
                </td>
                <td style='text-align:center;'>{badge}</td>
                <td style='text-align:right; font-weight:700; font-size:14px; color:#0F172A;'>${costo:,.2f}</td>
            </tr>
            """

        lista_html = f"""
        <table class='budget-table'>
            <thead>
                <tr>
                    <th>#</th>
                    <th>Concepto / Observación</th>
                    <th style='text-align:center;'>Estatus Junta</th>
                    <th style='text-align:right;'>Costo</th>
                </tr>
            </thead>
            <tbody>
                {filas_html}
            </tbody>
        </table>
        <div class='totals-bar'>
            <div style='color:#475569; font-size:13px;'>
                Total Pagado / Ejercido: <strong style='color:#0F172A;'>${total_pagado:,.2f}</strong>
            </div>
            <div class='totals-right'>
                <div class='tot-sub'>Presupuesto Cotizado: <strong>${total_cotizado:,.2f}</strong></div>
                <div class='tot-auth'>PRESUPUESTO AUTORIZADO: ${total_autorizado:,.2f}</div>
            </div>
        </div>
        """

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
    <meta charset="UTF-8">
    <title>Requerimiento - {ev.get('nombre', 'Evento')}</title>
    <style>
        body {{
            background-color: #E2E8F0;
            font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            margin: 0;
            padding: 28px;
            color: #1E293B;
        }}
        .sheet {{
            max-width: 880px;
            margin: 0 auto;
            background-color: #FFFFFF;
            border-radius: 16px;
            padding: 38px 44px;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12);
            border-top: 8px solid #0F172A;
        }}
        .doc-label {{
            text-align: center;
            font-size: 11px;
            letter-spacing: 2.5px;
            text-transform: uppercase;
            color: #64748B;
            font-weight: 700;
            margin-bottom: 6px;
        }}
        .brands-hero {{
            text-align: center;
            font-size: 27px;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: 0.8px;
            margin: 0 0 6px 0;
            padding: 10px 16px;
            background-color: #F1F5F9;
            border-radius: 10px;
            border: 1px solid #CBD5E1;
        }}
        h1.event-title {{
            font-size: 24px;
            font-weight: 700;
            color: #1E3A8A;
            text-align: center;
            margin: 8px 0 20px 0;
        }}
        .pills-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            justify-content: center;
            margin-bottom: 18px;
        }}
        .pill-outline {{
            border: 1.5px solid #334155;
            color: #0F172A;
            background: #FFFFFF;
            padding: 7px 16px;
            border-radius: 8px;
            font-size: 13px;
        }}
        .pill-filled {{
            background: #1E293B;
            color: #FFFFFF;
            padding: 7px 16px;
            border-radius: 8px;
            font-size: 13px;
        }}
        .location-banner {{
            background-color: #EFF6FF;
            border: 1.5px solid #BFDBFE;
            border-radius: 10px;
            padding: 12px 18px;
            margin-bottom: 20px;
        }}
        .kpi-hero-grid {{
            display: grid;
            grid-template-columns: 1fr 1.15fr 0.85fr;
            gap: 14px;
            margin-bottom: 22px;
        }}
        .kpi-box {{
            background-color: #F8FAFC;
            border: 1.5px solid #CBD5E1;
            border-radius: 12px;
            padding: 16px 18px;
            text-align: center;
        }}
        .kpi-box-auth {{
            background-color: #0F172A;
            border: 1.5px solid #0F172A;
            border-radius: 12px;
            padding: 16px 18px;
            text-align: center;
            color: #FFFFFF;
        }}
        .kpi-title {{
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 1px;
            font-weight: 700;
            color: #64748B;
            margin-bottom: 6px;
        }}
        .kpi-box-auth .kpi-title {{ color: #94A3B8; }}
        .kpi-value {{ font-size: 24px; font-weight: 800; color: #0F172A; }}
        .kpi-box-auth .kpi-value {{ font-size: 26px; font-weight: 800; color: #38BDF8; }}
        .checklist-box {{
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-radius: 12px;
            padding: 20px 24px;
            margin-bottom: 18px;
        }}
        .checklist-box h3 {{
            color: #0F172A;
            margin: 0 0 14px 0;
            font-size: 17px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .banner-status {{
            background-color: #1E293B;
            color: #FFFFFF;
            border-radius: 12px;
            padding: 14px 22px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 18px;
        }}
        .banner-status h3 {{ margin: 0; font-size: 18px; }}
        .banner-status .pct {{ font-size: 22px; font-weight: 800; color: #38BDF8; }}
        .grid-2 {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 18px;
            margin-bottom: 0;
        }}
        .card {{
            background-color: #F8FAFC;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 18px 20px;
        }}
        .card h3 {{
            color: #0F172A;
            margin: 0 0 8px 0;
            font-size: 16px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            border-bottom: 1px solid #E2E8F0;
            padding-bottom: 6px;
        }}
        .card p {{ margin: 0; font-size: 13.5px; line-height: 1.55; color: #334155; }}
        .budget-table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
        .budget-table th {{
            text-align: left;
            color: #475569;
            border-bottom: 2px solid #CBD5E1;
            padding: 8px 6px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .budget-table td {{ padding: 10px 6px; border-bottom: 1px solid #E2E8F0; vertical-align: middle; }}
        .totals-bar {{
            margin-top: 18px;
            padding-top: 14px;
            border-top: 2px solid #0F172A;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }}
        .totals-right {{ display: flex; flex-direction: column; align-items: flex-end; gap: 6px; }}
        .tot-sub {{ font-size: 15px; color: #334155; }}
        .tot-auth {{
            background-color: #0F172A;
            color: #FFFFFF;
            padding: 10px 18px;
            border-radius: 8px;
            font-size: 18px;
            font-weight: 800;
            letter-spacing: 0.3px;
        }}
        .badge {{ font-size: 11px; padding: 3px 8px; border-radius: 6px; font-weight: 600; display: inline-block; }}
        .badge-paid {{ background: #DCFCE7; color: #166534; }}
        .badge-app {{ background: #DBEAFE; color: #1E40AF; }}
        .badge-rej {{ background: #FEE2E2; color: #991B1B; }}
        .badge-pend {{ background: #E2E8F0; color: #334155; }}
        .badge-talent {{ background: #F3E8FF; color: #6B21A8; margin-left: 6px; }}
        @media print {{
            body {{ background: #FFFFFF; padding: 0; }}
            .sheet {{ box-shadow: none; border: 1px solid #CBD5E1; }}
        }}
    </style>
    </head>
    <body>
        <div class="sheet">
            <div class="doc-label">Requerimiento Ejecutivo de Evento</div>
            <div class="brands-hero">{marcas_txt}</div>
            <h1 class="event-title">{ev.get('nombre', 'Brief de Evento')}</h1>

            <div class="pills-row">
                <div class="pill-outline"><strong>Solicita:</strong> {ev.get('solicitante', 'N/A')}</div>
                <div class="pill-filled"><strong>Responsable Mkt:</strong> {ev.get('responsable_mkt', 'Marketing')}</div>
                <div class="pill-filled"><strong>Fecha:</strong> {rango_fechas} &bull; {ev.get('horario', '')}</div>
            </div>

            {ubicacion_html}

            <div class="kpi-hero-grid">
                <div class="kpi-box">
                    <div class="kpi-title">Presupuesto Cotizado</div>
                    <div class="kpi-value">${total_cotizado:,.2f}</div>
                </div>
                <div class="kpi-box-auth">
                    <div class="kpi-title">Presupuesto Autorizado</div>
                    <div class="kpi-value">${total_autorizado:,.2f}</div>
                </div>
                <div class="kpi-box">
                    <div class="kpi-title">Ventas Proyectadas</div>
                    <div class="kpi-value">{ventas_unidades} u.</div>
                </div>
            </div>

            <div class="checklist-box">
                <h3>Checklist de Requerimientos y Presupuesto Desglosado</h3>
                {lista_html}
            </div>

            <div class="banner-status">
                <div>
                    <h3>{ev.get('etapa', '')}</h3>
                    <small style="color:#CBD5E1;">Última actualización: {datetime.now().strftime('%d/%m/%Y %H:%M')}</small>
                </div>
                <div class="pct">{avance:.0f}% Avance</div>
            </div>

            <div class="grid-2">
                <div class="card">
                    <h3>Objetivo del Evento</h3>
                    <p>{ev.get('objetivo', 'Sin objetivo especificado.')}</p>
                </div>
                <div class="card">
                    <h3>Alcance y Logística</h3>
                    <p>{alcance_base}</p>
                    {logistica_html}
                </div>
            </div>
        </div>
    </body>
    </html>
    """


# =============================================================================
# GENERADOR DE DOCUMENTO BRIEF EXCLUSIVO PARA TALENTO (SIN COSTOS NI DATOS INTERNOS)
# =============================================================================
def _generar_html_brief_talento(ev, item_talento):
    rango_fechas = _formatear_rango_fechas(ev.get("fecha_inicio", ""), ev.get("fecha_fin", ""))
    marcas_lista = ev.get("marcas", [])
    marcas_txt = "  •  ".join(m.upper() for m in marcas_lista) if marcas_lista else "MARCA"

    url_maps = str(ev.get("url_maps", "")).strip()
    direccion_completa = str(ev.get("direccion_completa", "")).strip() or "Dirección por confirmar con coordinación"

    boton_maps_html = (
        f"<div style='margin-top:10px;'><a href='{url_maps}' target='_blank' class='maps-btn'>🗺️ Abrir Ubicación en Google Maps ↗</a></div>"
        if url_maps else "<div style='margin-top:6px; color:#64748B; font-size:12.5px;'>Solicitar enlace de ubicación a coordinación</div>"
    )

    req_talento = str(item_talento.get("requerimientos_talento", "")).strip()
    if not req_talento:
        req_talento = "Presentarse puntualmente con excelente imagen y actitud acorde a la marca. Apoyar en recepción, atención al público y presencia de marca durante el horario indicado."
    req_talento_html = req_talento.replace("\n", "<br>")

    return f"""
    <!DOCTYPE html>
    <html lang="es">
    <head>
    <meta charset="UTF-8">
    <title>Brief de Talento - {item_talento.get('concepto', 'Talento')}</title>
    <style>
        body {{
            background-color: #E2E8F0;
            font-family: 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
            margin: 0;
            padding: 28px;
            color: #1E293B;
        }}
        .sheet {{
            max-width: 780px;
            margin: 0 auto;
            background-color: #FFFFFF;
            border-radius: 16px;
            padding: 36px 42px;
            box-shadow: 0 10px 28px rgba(15, 23, 42, 0.12);
            border-top: 8px solid #0F172A;
        }}
        .doc-label {{
            text-align: center;
            font-size: 11px;
            letter-spacing: 2.5px;
            text-transform: uppercase;
            color: #64748B;
            font-weight: 700;
            margin-bottom: 6px;
        }}
        .brands-hero {{
            text-align: center;
            font-size: 26px;
            font-weight: 800;
            color: #0F172A;
            letter-spacing: 0.8px;
            margin: 0 0 8px 0;
            padding: 12px 16px;
            background-color: #F1F5F9;
            border-radius: 10px;
            border: 1px solid #CBD5E1;
        }}
        .role-pill {{
            text-align: center;
            margin: 10px 0 22px 0;
        }}
        .role-pill span {{
            background-color: #0F172A;
            color: #38BDF8;
            font-weight: 800;
            font-size: 15px;
            padding: 8px 20px;
            border-radius: 999px;
            display: inline-block;
            letter-spacing: 0.4px;
        }}
        .info-grid {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 14px;
            margin-bottom: 18px;
        }}
        .info-card {{
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-radius: 12px;
            padding: 14px 18px;
        }}
        .info-title {{
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 1px;
            font-weight: 800;
            color: #64748B;
            margin-bottom: 6px;
        }}
        .info-val {{
            font-size: 15px;
            font-weight: 700;
            color: #0F172A;
        }}
        .loc-box {{
            background-color: #EFF6FF;
            border: 1.5px solid #BFDBFE;
            border-radius: 12px;
            padding: 18px 20px;
            margin-bottom: 18px;
        }}
        .maps-btn {{
            display: inline-block;
            background-color: #1E3A8A;
            color: #FFFFFF;
            text-decoration: none;
            font-weight: 700;
            font-size: 13px;
            padding: 8px 16px;
            border-radius: 8px;
        }}
        .req-box {{
            background-color: #F8FAFC;
            border: 1.5px solid #0F172A;
            border-radius: 12px;
            padding: 20px 22px;
        }}
        .req-box h3 {{
            margin: 0 0 10px 0;
            font-size: 15px;
            text-transform: uppercase;
            letter-spacing: 0.6px;
            color: #0F172A;
            border-bottom: 1px solid #CBD5E1;
            padding-bottom: 6px;
        }}
        .req-box p {{
            margin: 0;
            font-size: 14.5px;
            line-height: 1.6;
            color: #1E293B;
        }}
        @media print {{
            body {{ background: #FFFFFF; padding: 0; }}
            .sheet {{ box-shadow: none; border: 1px solid #CBD5E1; }}
        }}
    </style>
    </head>
    <body>
        <div class="sheet">
            <div class="doc-label">Brief Operativo para Talento</div>
            <div class="brands-hero">{marcas_txt}</div>

            <div class="role-pill">
                <span>🎭 {item_talento.get('concepto', 'Talento')} • {ev.get('nombre', 'Evento')}</span>
            </div>

            <div class="info-grid">
                <div class="info-card">
                    <div class="info-title">📅 Día / Fechas</div>
                    <div class="info-val">{rango_fechas}</div>
                </div>
                <div class="info-card">
                    <div class="info-title">⏰ Horarios</div>
                    <div class="info-val">{ev.get('horario', 'Por confirmar')}</div>
                </div>
            </div>

            <div class="loc-box">
                <div class="info-title" style="color:#1E3A8A;">📍 Dirección y Ubicación del Evento</div>
                <div class="info-val" style="font-size:15.5px; line-height:1.45;">{direccion_completa}</div>
                {boton_maps_html}
            </div>

            <div class="req-box">
                <h3>Lo que necesitamos de ti (Actividades e Indicaciones)</h3>
                <p>{req_talento_html}</p>
            </div>
        </div>
    </body>
    </html>
    """


# =============================================================================
# EDITOR DE CHECKLIST, PRESUPUESTO Y BRIEF DE TALENTO
# =============================================================================
def _render_editor_checklist_y_presupuesto(db, ev_actual, prefijo_key="int"):
    id_ev = ev_actual["id"]
    checklist = ev_actual.setdefault("checklist", [])

    st.markdown("#### 💰 Checklist y Presupuesto")
    st.caption(
        "Agrega conceptos con su costo y nota (ej. *Hay en stock*). Marca la casilla **🎭 Talento** cuando el concepto "
        "corresponda a personal/talento para generar su brief operativo."
    )

    with st.container(border=True):
        add1, add2, add3, add4, add5, add6 = st.columns([2.3, 1.2, 1.8, 1.5, 0.95, 1.0])
        nuevo_item_nom = add1.text_input("Concepto:", placeholder="Ej. Tazas / Portagafetes / Edecán", key=f"{prefijo_key}_new_nom_{id_ev}")
        nuevo_item_costo = add2.number_input("Costo ($):", min_value=0.0, step=50.0, key=f"{prefijo_key}_new_cos_{id_ev}")
        nuevo_item_nota = add3.text_input("Nota / Stock (opcional):", placeholder="Ej. Hay en stock", key=f"{prefijo_key}_new_not_{id_ev}")
        nuevo_item_resp = add4.text_input("Responsable:", placeholder="Ej. Compras / Mkt", key=f"{prefijo_key}_new_res_{id_ev}")
        add5.write("")
        add5.write("")
        nuevo_item_tal = add5.checkbox(
            "🎭 Talento",
            key=f"{prefijo_key}_new_tal_{id_ev}",
            help="Si marcas esta casilla, se habilitará un Brief exclusivo para este talento.",
        )
        add6.write("")
        add6.write("")
        if add6.button("➕ Añadir", type="primary", key=f"{prefijo_key}_btn_add_{id_ev}", use_container_width=True):
            if nuevo_item_nom.strip():
                checklist.append({
                    "id": uuid.uuid4().hex[:6],
                    "concepto": nuevo_item_nom.strip(),
                    "costo": nuevo_item_costo,
                    "nota": nuevo_item_nota.strip(),
                    "responsable": nuevo_item_resp.strip() or "Por asignar",
                    "decision": "⏳ Pendiente",
                    "aprobado": False,
                    "pagado": False,
                    "es_talento": nuevo_item_tal,
                    "requerimientos_talento": "",
                })
                _persistir_todo(db)
                st.rerun()

    if checklist:
        h1, h2, h3, h4, h5, h6, h7, h8 = st.columns([2.1, 1.1, 1.6, 1.4, 1.5, 0.7, 0.8, 0.55])
        h1.caption("**Concepto**")
        h2.caption("**Costo ($)**")
        h3.caption("**Nota / Stock**")
        h4.caption("**Responsable**")
        h5.caption("**Estatus Junta**")
        h6.caption("**Pagado**")
        h7.caption("**Talento**")
        h8.caption("**Quitar**")

        hubo_cambio_check = False
        for idx, item in enumerate(checklist):
            it_id = item["id"]
            c_con, c_cos, c_not, c_res, c_dec, c_pag, c_tal, c_del = st.columns([2.1, 1.1, 1.6, 1.4, 1.5, 0.7, 0.8, 0.55])

            con_edit = c_con.text_input("Concepto", value=item.get("concepto", ""), label_visibility="collapsed", key=f"{prefijo_key}_con_{id_ev}_{it_id}")
            if con_edit != item.get("concepto", ""):
                item["concepto"] = con_edit
                hubo_cambio_check = True

            costo_edit = c_cos.number_input("Costo", value=float(item.get("costo", 0)), min_value=0.0, step=50.0, label_visibility="collapsed", key=f"{prefijo_key}_cos_{id_ev}_{it_id}")
            if costo_edit != float(item.get("costo", 0)):
                item["costo"] = costo_edit
                hubo_cambio_check = True

            nota_edit = c_not.text_input("Nota", value=item.get("nota", ""), placeholder="Nota...", label_visibility="collapsed", key=f"{prefijo_key}_not_{id_ev}_{it_id}")
            if nota_edit != item.get("nota", ""):
                item["nota"] = nota_edit
                hubo_cambio_check = True

            resp_edit = c_res.text_input("Resp", value=item.get("responsable", ""), label_visibility="collapsed", key=f"{prefijo_key}_res_{id_ev}_{it_id}")
            if resp_edit != item.get("responsable", ""):
                item["responsable"] = resp_edit
                hubo_cambio_check = True

            dec_actual = _obtener_decision_item(item)
            dec_edit = c_dec.selectbox(
                "Decisión",
                OPCIONES_DECISION,
                index=OPCIONES_DECISION.index(dec_actual),
                label_visibility="collapsed",
                key=f"{prefijo_key}_dec_{id_ev}_{it_id}",
            )
            if dec_edit != dec_actual:
                item["decision"] = dec_edit
                item["aprobado"] = dec_edit == "✅ Aprobado"
                if dec_edit == "❌ No aprobado":
                    item["pagado"] = False
                hubo_cambio_check = True

            pag_val = c_pag.checkbox("Pagado", value=bool(item.get("pagado", False)), label_visibility="collapsed", key=f"{prefijo_key}_pag_{id_ev}_{it_id}")
            if pag_val != bool(item.get("pagado", False)):
                item["pagado"] = pag_val
                if pag_val:
                    item["decision"] = "✅ Aprobado"
                    item["aprobado"] = True
                hubo_cambio_check = True

            tal_val = c_tal.checkbox("🎭", value=bool(item.get("es_talento", False)), label_visibility="collapsed", key=f"{prefijo_key}_tal_{id_ev}_{it_id}", help="Marcar como Talento")
            if tal_val != bool(item.get("es_talento", False)):
                item["es_talento"] = tal_val
                hubo_cambio_check = True

            if c_del.button("🗑️", key=f"{prefijo_key}_del_{id_ev}_{it_id}"):
                checklist.pop(idx)
                _persistir_todo(db)
                st.rerun()

        if hubo_cambio_check:
            _persistir_todo(db)
            st.rerun()

        # =====================================================================
        # APARTADO: BRIEF PARA TALENTO (SI HAY CONCEPTOS MARCADOS COMO TALENTO)
        # =====================================================================
        talentos_evento = [i for i in checklist if i.get("es_talento")]
        if talentos_evento:
            st.markdown("---")
            st.markdown("#### 🎭 Brief para Talento")
            st.caption(
                "Arrastra automáticamente la **marca, día, horarios, dirección completa escrita y enlace de Google Maps** del brief principal. "
                "Oculta presupuestos, costos, dinámicas internas y responsables."
            )

            brief_aprobado = ev_actual.get("etapa") in ETAPAS_APROBADAS_TALENTO
            if not brief_aprobado:
                st.warning(
                    f"🔒 **Descarga bloqueada:** El brief general está en etapa **{ev_actual.get('etapa')}**. "
                    "Cambia la etapa del evento a **✅ Aprobado en Ejecución** para habilitar la descarga del Brief de Talento."
                )
            else:
                st.success("✅ **Brief General Aprobado:** Ya puedes descargar los briefs operativos para enviar al talento.")

            rango_tal = _formatear_rango_fechas(ev_actual.get("fecha_inicio", ""), ev_actual.get("fecha_fin", ""))
            marcas_tal_str = ", ".join(ev_actual.get("marcas", []))

            for tal in talentos_evento:
                t_id = tal["id"]
                with st.container(border=True):
                    tc1, tc2 = st.columns([2.3, 1.3], gap="medium")
                    with tc1:
                        st.markdown(f"**🎭 {tal.get('concepto', 'Talento')}** — Marca: **{marcas_tal_str}**")
                        st.caption(
                            f"📅 **Día:** {rango_tal}  |  ⏰ **Horarios:** {ev_actual.get('horario', 'Por confirmar')}\n\n"
                            f"📍 **Dirección escrita:** {ev_actual.get('direccion_completa') or '⚠️ Sin dirección escrita (agrégala en Editar Datos Generales)'}\n\n"
                            f"🗺️ **Enlace Maps:** {ev_actual.get('url_maps') or '⚠️ Sin enlace de Google Maps'}"
                        )

                        req_edit = st.text_area(
                            f"¿Qué necesitamos de {tal.get('concepto', 'este talento')}? (Actividades, vestimenta, puntualidad, indicaciones):",
                            value=tal.get("requerimientos_talento", ""),
                            height=85,
                            placeholder="Ej. Presentarse 15 min antes con vestimenta formal negra. Recepción de clientes, toma de datos y apoyo en fotografías.",
                            key=f"{prefijo_key}_req_tal_{id_ev}_{t_id}",
                        )
                        if req_edit != tal.get("requerimientos_talento", ""):
                            tal["requerimientos_talento"] = req_edit
                            _persistir_todo(db)

                    with tc2:
                        st.markdown("**Información incluida:**")
                        st.caption("✔️ Marca, día y horarios\n✔️ Dirección escrita y enlace Maps\n✔️ Qué se necesita del talento\n🚫 Sin costos ni presupuestos\n🚫 Sin dinámicas ni responsables")

                        html_tal = _generar_html_brief_talento(ev_actual, tal)
                        st.download_button(
                            label=f"📥 Descargar Brief ({tal.get('concepto', 'Talento')[:16]})",
                            data=html_tal.encode("utf-8"),
                            file_name=f"Brief_Talento_{tal.get('concepto', 'Talento').replace(' ', '_')}_{ev_actual['nombre'].replace(' ', '_')}.html",
                            mime="text/html",
                            disabled=not brief_aprobado,
                            use_container_width=True,
                            key=f"{prefijo_key}_dl_tal_{id_ev}_{t_id}",
                        )

        total_cotizado, total_autorizado, total_pagado = _calcular_totales_presupuesto(checklist)
        avance_pct = _calcular_avance_evento(ev_actual)

        st.markdown("##### 🧾 Resumen del Presupuesto del Evento")
        with st.container(border=True):
            for item in checklist:
                dec = _obtener_decision_item(item)
                nota_str = f" *({item['nota']})*" if item.get("nota") else ""
                pago_str = " • 💳 Pagado" if item.get("pagado") else ""
                tal_str = " • 🎭 Talento" if item.get("es_talento") else ""
                st.markdown(f"- **{item['concepto']}** — Costo: **${float(item.get('costo', 0)):,.2f}**{nota_str} &nbsp;|&nbsp; {dec}{pago_str}{tal_str}")

            st.markdown("---")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Presupuesto Cotizado", f"${total_cotizado:,.2f}")
            m2.metric("Presupuesto Autorizado", f"${total_autorizado:,.2f}")
            m3.metric("Total Pagado / Ejercido", f"${total_pagado:,.2f}")
            m4.metric("Avance Checklist", f"{avance_pct:.0f}%")
    else:
        st.info("Aún no se han agregado conceptos al presupuesto de este evento. Añade arriba ítems como tazas, portagafetes, edecanes, etc.")


def _render_calendario_anual(eventos_marca, marca_activa):
    st.markdown("### 📅 Calendario Anual de Eventos")

    anio_sel = st.selectbox("Selecciona el año a visualizar:", [2025, 2026, 2027], index=1)
    hoy = date.today()

    mapa_dias = {}
    for ev in eventos_marca:
        try:
            d1 = datetime.strptime(ev["fecha_inicio"], "%Y-%m-%d").date()
            d2 = datetime.strptime(ev["fecha_fin"], "%Y-%m-%d").date()
            cursor = d1
            while cursor <= d2:
                if cursor.year == anio_sel:
                    clave = cursor.strftime("%Y-%m-%d")
                    mapa_dias.setdefault(clave, []).append(ev)
                cursor += timedelta(days=1)
        except Exception:
            continue

    st.caption("🔵 **Azul Marino:** Evento próximo o en curso &nbsp;&nbsp;|&nbsp;&nbsp; 🟢 **Verde:** Evento realizado/pasado &nbsp;&nbsp;|&nbsp;&nbsp; 💠 **Borde celeste:** Día de hoy")

    cal = calendar.Calendar(firstweekday=0)
    for fila in range(4):
        cols = st.columns(3)
        for col_idx in range(3):
            mes = fila * 3 + col_idx + 1
            semanas = cal.monthdayscalendar(anio_sel, mes)

            html_mes = f"""
            <div style="background:#1A1C24; border:1px solid #2E3240; border-radius:12px; padding:10px; margin-bottom:12px;">
                <div style="text-align:center; font-weight:700; color:#F1F5F9; margin-bottom:6px; font-size:14px;">
                    {MESES_ES[mes]} {anio_sel}
                </div>
                <table style="width:100%; border-collapse:collapse; text-align:center; font-size:11px; color:#CBD5E1;">
                    <tr style="color:#94A3B8; border-bottom:1px solid #2E3240;">
                        <th>Lu</th><th>Ma</th><th>Mi</th><th>Ju</th><th>Vi</th><th>Sá</th><th>Do</th>
                    </tr>
            """
            for sem in semanas:
                html_mes += "<tr>"
                for dia in sem:
                    if dia == 0:
                        html_mes += "<td style='padding:4px;'></td>"
                    else:
                        fecha_celda = date(anio_sel, mes, dia)
                        clave_f = fecha_celda.strftime("%Y-%m-%d")
                        evs_dia = mapa_dias.get(clave_f, [])

                        estilo = "padding:4px; border-radius:6px;"
                        tooltip = ""
                        if fecha_celda == hoy:
                            estilo += " border:1.5px solid #38BDF8; font-weight:bold;"

                        if evs_dia:
                            nombres_ev = " | ".join(e["nombre"] for e in evs_dia)
                            tooltip = f"title='{nombres_ev}'"
                            if fecha_celda < hoy:
                                estilo += " background:#166534; color:#FFFFFF; font-weight:bold;"
                            else:
                                estilo += " background:#1E3A8A; color:#FFFFFF; font-weight:bold;"

                        html_mes += f"<td style='{estilo}' {tooltip}>{dia}</td>"
                html_mes += "</tr>"
            html_mes += "</table></div>"

            with cols[col_idx]:
                st.markdown(html_mes, unsafe_allow_html=True)

    st.markdown("---")
    c_prox, c_pas = st.columns(2)

    proximos = []
    pasados = []
    for ev in eventos_marca:
        try:
            d_fin = datetime.strptime(ev["fecha_fin"], "%Y-%m-%d").date()
            if d_fin >= hoy:
                proximos.append(ev)
            else:
                pasados.append(ev)
        except Exception:
            proximos.append(ev)

    proximos.sort(key=lambda x: x.get("fecha_inicio", ""))
    pasados.sort(key=lambda x: x.get("fecha_inicio", ""), reverse=True)

    with c_prox:
        st.markdown("#### 🚀 Próximos Eventos / En Curso")
        if not proximos:
            st.info(f"No hay eventos próximos registrados para {marca_activa}.")
        for ev in proximos:
            avance = _calcular_avance_evento(ev)
            _, ppto_auth, _ = _calcular_totales_presupuesto(ev.get("checklist", []))
            rango = _formatear_rango_fechas(ev["fecha_inicio"], ev["fecha_fin"])
            v_unid = int(round(float(ev.get("ventas_proyectadas", 0))))
            with st.container(border=True):
                st.markdown(f"**{ev['nombre']}** ({ev['etapa']})")
                st.caption(f"📅 {rango} • ⏰ {ev.get('horario', '')}")
                if ev.get("direccion_completa"):
                    st.caption(f"📍 {ev['direccion_completa']}")
                st.caption(f"🏢 Marcas: {', '.join(ev.get('marcas', []))} • 💰 Autorizado: **${ppto_auth:,.2f}** • 🎯 Meta: **{v_unid} u.** • Avance: **{avance}%**")

    with c_pas:
        st.markdown("#### 🏁 Eventos Pasados")
        if not pasados:
            st.caption("Aún no hay eventos pasados en el historial.")
        for ev in pasados:
            _, ppto_auth, _ = _calcular_totales_presupuesto(ev.get("checklist", []))
            rango = _formatear_rango_fechas(ev["fecha_inicio"], ev["fecha_fin"])
            v_unid = int(round(float(ev.get("ventas_proyectadas", 0))))
            with st.container(border=True):
                st.markdown(f"**{ev['nombre']}** ({ev['etapa']})")
                st.caption(f"📅 {rango} • 💰 Autorizado: **${ppto_auth:,.2f}** • Meta: **{v_unid} unidades**")


def render_portal_externo():
    render()


# =============================================================================
# VISTA PRINCIPAL DENTRO DE LA PLATAFORMA DE MARKETING
# =============================================================================
def render():
    db = st.session_state.db
    marca_activa = db["marca_activa"]
    todas_las_marcas = list(db["marcas"].keys())
    google_api_key = db.get("google_maps_api_key", "")

    st.subheader(f"🎪 Requerimientos — {marca_activa}")

    if "eventos" not in db:
        db["eventos"] = []

    if "borrador_items_evento" not in st.session_state:
        st.session_state.borrador_items_evento = []
    if "m4_vista_activa" not in st.session_state:
        st.session_state.m4_vista_activa = "requerimientos"
    if "m4_mostrar_nuevo_ev" not in st.session_state:
        st.session_state.m4_mostrar_nuevo_ev = False

    lista_stock = _asegurar_stock_marca(db, marca_activa)
    total_articulos_stock = len(lista_stock)
    bajos_stock = sum(1 for x in lista_stock if int(x.get("cantidad", 0)) <= int(x.get("minimo_alerta", 50)))

    # =========================================================================
    # BLOQUE SUPERIOR: PLANTILLAS EXCEL (IZQUIERDA) + STOCK DISPONIBLE DISCRETO (DERECHA)
    # =========================================================================
    col_excel, col_stock_side = st.columns([2.55, 1.15], gap="medium")

    with col_excel:
        with st.container(border=True):
            st.markdown("**📊 Solicitud Externa vía Hoja de Cálculo (Excel)**")
            st.caption("Descarga la plantilla en Excel, envíala para que la llenen y súbela aquí para cargar el evento.")

            ex_c1, ex_c2 = st.columns([1.15, 2.05], gap="small")
            with ex_c1:
                st.write("")
                plantilla_bytes = _generar_plantilla_excel_bytes(marca_activa, todas_las_marcas)
                st.download_button(
                    label="📥 Plantilla Excel",
                    data=plantilla_bytes,
                    file_name=f"Plantilla_Evento_{marca_activa.replace(' ', '_')}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                )

            with ex_c2:
                archivo_excel_subido = st.file_uploader(
                    "Subir Excel lleno (.xlsx):",
                    type=["xlsx"],
                    key=f"up_excel_evento_{marca_activa}",
                )
                if archivo_excel_subido is not None:
                    if st.button("🚀 Importar Excel", type="primary", key=f"btn_imp_excel_{marca_activa}", use_container_width=True):
                        try:
                            evento_importado = _importar_evento_desde_excel(
                                archivo_excel_subido,
                                todas_las_marcas,
                                marca_activa,
                                google_api_key=google_api_key,
                            )
                            db["eventos"].append(evento_importado)
                            _persistir_todo(db)
                            st.success(f"✅ Evento '{evento_importado['nombre']}' importado.")
                            st.rerun()
                        except Exception as e:
                            st.error(f"No se pudo importar el Excel: {e}")

    with col_stock_side:
        with st.container(border=True):
            st.markdown("**📦 Stock disponible**")
            if total_articulos_stock == 0:
                st.caption("Sin artículos aún")
            else:
                resumen_corto = ", ".join(
                    f"{it['articulo']}: {int(it.get('cantidad', 0))}" for it in lista_stock[:2]
                )
                st.caption(resumen_corto + ("..." if total_articulos_stock > 2 else ""))
                if bajos_stock > 0:
                    st.caption(f"🔴 {bajos_stock} artículo(s) por resurtir")
                else:
                    st.caption(f"🟢 {total_articulos_stock} artículo(s) listos")

            lbl_stk_btn = "▾ 📦 Ver / Descontar stock" if st.session_state.m4_vista_activa == "stock" else "📦 Stock disponible"
            if st.button(lbl_stk_btn, key="btn_side_stock_disp", use_container_width=True):
                st.session_state.m4_vista_activa = "requerimientos" if st.session_state.m4_vista_activa == "stock" else "stock"
                st.rerun()

    # =========================================================================
    # BOTONES DE NAVEGACIÓN PRINCIPAL DEL MÓDULO 4
    # =========================================================================
    v_act = st.session_state.m4_vista_activa
    nv1, nv2, nv3, nv4 = st.columns(4, gap="small")
    with nv1:
        lbl_req = "▾ 📋 Requerimientos" if v_act == "requerimientos" else "📋 Requerimientos"
        if st.button(lbl_req, key="btn_m4_nav_req", use_container_width=True):
            st.session_state.m4_vista_activa = "requerimientos"
            st.rerun()
    with nv2:
        lbl_cal = "▾ 📅 Calendario Anual" if v_act == "calendario" else "📅 Calendario Anual"
        if st.button(lbl_cal, key="btn_m4_nav_cal", use_container_width=True):
            st.session_state.m4_vista_activa = "calendario"
            st.rerun()
    with nv3:
        lbl_st = "▾ 📦 Stock disponible" if v_act == "stock" else "📦 Stock disponible"
        if st.button(lbl_st, key="btn_m4_nav_stk", use_container_width=True):
            st.session_state.m4_vista_activa = "stock"
            st.rerun()
    with nv4:
        lbl_new = "▾ ➕ Nuevo evento" if st.session_state.m4_mostrar_nuevo_ev else "➕ Nuevo evento"
        if st.button(lbl_new, key="btn_m4_nav_new", use_container_width=True):
            st.session_state.m4_vista_activa = "requerimientos"
            st.session_state.m4_mostrar_nuevo_ev = not st.session_state.m4_mostrar_nuevo_ev
            st.rerun()

    st.markdown("---")

    eventos_marca = [ev for ev in db["eventos"] if marca_activa in ev.get("marcas", [])]

    if st.session_state.m4_vista_activa == "calendario":
        _render_calendario_anual(eventos_marca, marca_activa)
        return

    if st.session_state.m4_vista_activa == "stock":
        _render_apartado_stock_disponible(db, marca_activa)
        return

    # =========================================================================
    # SECCIÓN 1: CREAR NUEVO REQUERIMIENTO MANUAL
    # =========================================================================
    if st.session_state.m4_mostrar_nuevo_ev or len(st.session_state.borrador_items_evento) > 0:
        with st.container(border=True):
            st.markdown("#### ➕ Crear Nuevo Requerimiento de Evento")
            c1, c2 = st.columns(2)
            nombre_ev = c1.text_input("Nombre del evento:", placeholder="Ej. Rodada Nocturna / Open House Fin de Mes", key="new_ev_nom")
            marcas_ev = c2.multiselect(
                "Marcas asociadas a este evento:",
                todas_las_marcas,
                default=[marca_activa],
                help="Si seleccionas varias marcas, el evento aparecerá automáticamente al consultar cualquiera de ellas.",
                key="new_ev_marcas",
            )

            c3, c4, c5 = st.columns(3)
            solicitante_ev = c3.text_input("¿Quién lo solicita?", placeholder="Ej. Gerencia de Ventas / Dirección", key="new_ev_sol")
            resp_mkt_ev = c4.text_input("Responsable Marketing:", value="Área de Marketing", key="new_ev_resp")
            etapa_inicial = c5.selectbox("Etapa inicial:", ETAPAS_EVENTO, index=0, key="new_ev_etapa")

            f1, f2, f3, f4 = st.columns(4)
            fecha_ini = f1.date_input("Fecha de inicio:", value=date.today() + timedelta(days=7), key="new_ev_fi")
            fecha_fin = f2.date_input("Fecha de término:", value=date.today() + timedelta(days=7), key="new_ev_ff")
            horario_ev = f3.text_input("Horario del evento:", placeholder="Ej. 10:00 AM a 06:00 PM", key="new_ev_hor")
            ventas_proy_ev = f4.number_input("Ventas proyectadas (unidades):", min_value=0, step=1, key="new_ev_vta")

            # Ubicación con Google Maps (usando on_click antes de instanciar los inputs destino)
            st.markdown("**📍 Ubicación del Evento (Google Maps)**")
            gm_c1, gm_c2 = st.columns([3.2, 1.2])
            gm_c1.text_input(
                "Enlace de Google Maps o búsqueda de lugar:",
                placeholder="Ej. https://maps.app.goo.gl/... o 'Circo Volador CDMX'",
                key="new_ev_maps_query",
            )
            gm_c2.write("")
            gm_c2.write("")
            gm_c2.button(
                "📍 Jalar Dirección",
                key="btn_new_ev_maps",
                use_container_width=True,
                on_click=_cb_jalar_direccion_nuevo,
                args=(google_api_key,),
            )

            u_c1, u_c2 = st.columns([1.4, 2.6])
            url_maps_new = u_c1.text_input("Enlace Google Maps:", key="new_ev_url_maps")
            dir_completa_new = u_c2.text_input(
                "Dirección completa escrita:",
                placeholder="Ej. Calz. de la Viga 146, Jamaica, Venustiano Carranza, 15800 Ciudad de México, CDMX",
                key="new_ev_dir_completa",
            )

            obj_ev = st.text_area("Objetivo del evento:", height=75, placeholder="Ej. Generar 80 cotizaciones en piso y cerrar 15 unidades durante el fin de semana...", key="new_ev_obj")
            desc_ev = st.text_area("Alcance y detalles generales:", height=75, placeholder="Ej. Carpa exterior, exhibición de modelos nuevos...", key="new_ev_desc")

            incluir_log_new = st.checkbox(
                "📋 Incluir detalles de logística interna y dinámicas del evento (comidas, descansos, edecanes, dinámica externa)",
                value=False,
                key="new_ev_inc_log",
            )

            din_internas_new = ""
            hor_comida_new = ""
            elem_externos_new = ""

            if incluir_log_new:
                with st.container(border=True):
                    st.markdown("**⚙️ Logística Interna y Dinámicas del Evento**")
                    din_internas_new = st.text_area(
                        "Dinámicas internas del evento:",
                        height=65,
                        placeholder="Ej. Pruebas de manejo en circuito controlado, tómbola de regalos por cotización, dinámica de cierre en piso...",
                        key="new_ev_din_int",
                    )
                    l_c1, l_c2 = st.columns(2)
                    hor_comida_new = l_c1.text_area(
                        "Horarios de comida y descanso:",
                        height=65,
                        placeholder="Ej. Turno comida escalonado 2:00 PM a 3:00 PM (Grupo A) y 3:00 PM a 4:00 PM (Grupo B), descansos de 15 min...",
                        key="new_ev_hor_com",
                    )
                    elem_externos_new = l_c2.text_area(
                        "Elementos externos / Edecanes / Dinámica externa:",
                        height=65,
                        placeholder="Ej. 2 edecanes de 11:00 AM a 5:00 PM, volanteo en crucero principal, perifoneo y animador...",
                        key="new_ev_elem_ext",
                    )

            st.markdown("---")
            st.markdown("**💰 Lista de Requerimientos y Costos del Evento (Borrador)**")
            st.caption("Agrega aquí los materiales o servicios que se necesitarán. Marca **🎭 Talento** si requiere brief para talento.")

            b1, b2, b3, b4, b5, b6 = st.columns([2.3, 1.2, 1.8, 1.5, 0.95, 1.0])
            borr_nom = b1.text_input("Concepto:", placeholder="Ej. Tazas / Portagafetes / Edecán", key="borr_it_nom")
            borr_cos = b2.number_input("Costo ($):", min_value=0.0, step=50.0, key="borr_it_cos")
            borr_not = b3.text_input("Nota / Stock:", placeholder="Ej. Hay en stock", key="borr_it_not")
            borr_res = b4.text_input("Responsable:", placeholder="Ej. Compras / Mkt", key="borr_it_res")
            b5.write("")
            b5.write("")
            borr_tal = b5.checkbox("🎭 Talento", key="borr_it_tal")
            b6.write("")
            b6.write("")
            if b6.button("➕ Agregar", key="btn_add_borr_item", use_container_width=True):
                if borr_nom.strip():
                    st.session_state.borrador_items_evento.append({
                        "id": uuid.uuid4().hex[:6],
                        "concepto": borr_nom.strip(),
                        "costo": borr_cos,
                        "nota": borr_not.strip(),
                        "responsable": borr_res.strip() or "Por asignar",
                        "decision": "⏳ Pendiente",
                        "aprobado": False,
                        "pagado": False,
                        "es_talento": borr_tal,
                        "requerimientos_talento": "",
                    })
                    st.rerun()
                else:
                    st.warning("Escribe el nombre del concepto antes de agregarlo.")

            if st.session_state.borrador_items_evento:
                with st.container(border=True):
                    suma_borr = 0.0
                    for idx_b, it_b in enumerate(st.session_state.borrador_items_evento):
                        suma_borr += float(it_b["costo"])
                        col_bi1, col_bi2 = st.columns([5, 1])
                        nota_b = f" *({it_b['nota']})*" if it_b["nota"] else ""
                        tal_b = " • `🎭 Talento`" if it_b.get("es_talento") else ""
                        col_bi1.write(f"**{idx_b + 1}. {it_b['concepto']}** — Costo: **${it_b['costo']:,.2f}**{nota_b} | Resp: {it_b['responsable']}{tal_b}")
                        if col_bi2.button("🗑️", key=f"del_borr_it_{it_b['id']}"):
                            st.session_state.borrador_items_evento.pop(idx_b)
                            st.rerun()
                    st.markdown(f"**Presupuesto Total Cotizado en Borrador: `${suma_borr:,.2f}`**")

            st.markdown("---")
            if st.button("💾 Guardar Borrador de Requerimiento", type="primary", use_container_width=True):
                if not nombre_ev.strip():
                    st.warning("Escribe el nombre del evento.")
                elif not marcas_ev:
                    st.warning("Asocia al menos una marca al evento.")
                elif fecha_fin < fecha_ini:
                    st.warning("La fecha de término no puede ser anterior a la fecha de inicio.")
                else:
                    nuevo_evento = {
                        "id": uuid.uuid4().hex[:8],
                        "nombre": nombre_ev.strip(),
                        "marcas": marcas_ev,
                        "solicitante": solicitante_ev.strip() or "No especificado",
                        "responsable_mkt": resp_mkt_ev.strip() or "Marketing",
                        "etapa": etapa_inicial,
                        "fecha_inicio": fecha_ini.strftime("%Y-%m-%d"),
                        "fecha_fin": fecha_fin.strftime("%Y-%m-%d"),
                        "horario": horario_ev.strip() or "Por definir",
                        "url_maps": url_maps_new.strip(),
                        "direccion_completa": dir_completa_new.strip(),
                        "ventas_proyectadas": int(ventas_proy_ev),
                        "objetivo": obj_ev.strip(),
                        "descripcion": desc_ev.strip(),
                        "incluir_logistica": incluir_log_new,
                        "dinamicas_internas": din_internas_new.strip() if incluir_log_new else "",
                        "horarios_comida": hor_comida_new.strip() if incluir_log_new else "",
                        "elementos_externos": elem_externos_new.strip() if incluir_log_new else "",
                        "checklist": list(st.session_state.borrador_items_evento),
                    }
                    db["eventos"].append(nuevo_evento)
                    _persistir_todo(db)
                    st.session_state.borrador_items_evento = []
                    st.session_state.m4_mostrar_nuevo_ev = False
                    st.session_state.pop("new_ev_maps_query", None)
                    st.session_state.pop("new_ev_url_maps", None)
                    st.session_state.pop("new_ev_dir_completa", None)
                    st.success(f"Requerimiento '{nombre_ev}' guardado correctamente.")
                    st.rerun()

    # =========================================================================
    # SECCIÓN 2: SEGUIMIENTO, EDICIÓN Y PRESUPUESTO DESGLOSADO ABAJO
    # =========================================================================
    if not eventos_marca:
        st.info(f"No hay eventos guardados aún para **{marca_activa}**. Usa **➕ Nuevo evento** o sube una plantilla Excel arriba.")
        return

    st.markdown("### 📌 Seguimiento de Eventos")

    opciones_ev = {
        f"{ev['nombre']} — {_formatear_rango_fechas(ev['fecha_inicio'], ev['fecha_fin'])} [{ev['etapa']}]": ev["id"]
        for ev in eventos_marca
    }
    sel_label = st.selectbox("Selecciona el evento a gestionar:", list(opciones_ev.keys()))
    id_ev_activo = opciones_ev[sel_label]

    ev_actual = next(e for e in db["eventos"] if e["id"] == id_ev_activo)
    avance_pct = _calcular_avance_evento(ev_actual)
    ventas_unidades = int(round(float(ev_actual.get("ventas_proyectadas", 0))))

    act1, act2, act3 = st.columns([2, 1.5, 1])
    idx_etapa = ETAPAS_EVENTO.index(ev_actual["etapa"]) if ev_actual.get("etapa") in ETAPAS_EVENTO else 0
    nueva_etapa = act1.selectbox("Etapa actual del evento:", ETAPAS_EVENTO, index=idx_etapa, key=f"etapa_{id_ev_activo}")
    if nueva_etapa != ev_actual.get("etapa"):
        ev_actual["etapa"] = nueva_etapa
        _persistir_todo(db)
        st.rerun()

    html_brief = _generar_html_brief(ev_actual)
    act2.download_button(
        label="📥 Descargar Brief Actualizado",
        data=html_brief.encode("utf-8"),
        file_name=f"Requerimiento_{ev_actual['nombre'].replace(' ', '_')}.html",
        mime="text/html",
        use_container_width=True,
        help="Descarga el documento ejecutivo actualizado. Puedes abrirlo e imprimirlo como PDF.",
    )

    if act3.button("🗑️ Eliminar Evento", key=f"del_ev_{id_ev_activo}", use_container_width=True):
        db["eventos"] = [e for e in db["eventos"] if e["id"] != id_ev_activo]
        _persistir_todo(db)
        st.rerun()

    st.progress(min(avance_pct / 100.0, 1.0), text=f"Progreso general del evento: {avance_pct:.0f}% • Meta de ventas: {ventas_unidades} unidades")

    with st.expander("✏️ Editar Datos Generales / Ubicación Maps / Alcance y Logística del Evento", expanded=False):
        ed1, ed2 = st.columns(2)
        ev_actual["nombre"] = ed1.text_input("Nombre del evento:", value=ev_actual["nombre"], key=f"ed_nom_{id_ev_activo}")
        marcas_validas = [m for m in ev_actual.get("marcas", []) if m in todas_las_marcas]
        ev_actual["marcas"] = ed2.multiselect("Marcas asociadas:", todas_las_marcas, default=marcas_validas, key=f"ed_mar_{id_ev_activo}")

        ed3, ed4, ed5 = st.columns(3)
        ev_actual["solicitante"] = ed3.text_input("Solicitante:", value=ev_actual.get("solicitante", ""), key=f"ed_sol_{id_ev_activo}")
        ev_actual["responsable_mkt"] = ed4.text_input("Responsable Mkt:", value=ev_actual.get("responsable_mkt", ""), key=f"ed_res_{id_ev_activo}")
        ev_actual["horario"] = ed5.text_input("Horario:", value=ev_actual.get("horario", ""), key=f"ed_hor_{id_ev_activo}")

        ed6, ed7, ed8 = st.columns(3)
        d_ini_cur = datetime.strptime(ev_actual["fecha_inicio"], "%Y-%m-%d").date()
        d_fin_cur = datetime.strptime(ev_actual["fecha_fin"], "%Y-%m-%d").date()
        n_ini = ed6.date_input("Fecha inicio:", value=d_ini_cur, key=f"ed_fi_{id_ev_activo}")
        n_fin = ed7.date_input("Fecha fin:", value=d_fin_cur, key=f"ed_ff_{id_ev_activo}")
        ev_actual["fecha_inicio"] = n_ini.strftime("%Y-%m-%d")
        ev_actual["fecha_fin"] = max(n_ini, n_fin).strftime("%Y-%m-%d")
        ev_actual["ventas_proyectadas"] = ed8.number_input("Ventas proyectadas (unidades):", min_value=0, value=ventas_unidades, step=1, key=f"ed_vta_{id_ev_activo}")

        # Ubicación con Google Maps (usando on_click antes de instanciar los inputs)
        st.markdown("**📍 Ubicación del Evento (Google Maps)**")
        key_ed_maps = f"ed_maps_in_{id_ev_activo}"
        key_ed_dir = f"ed_dir_comp_{id_ev_activo}"
        if key_ed_maps not in st.session_state:
            st.session_state[key_ed_maps] = ev_actual.get("url_maps", "")
        if key_ed_dir not in st.session_state:
            st.session_state[key_ed_dir] = ev_actual.get("direccion_completa", "")

        gm_ed1, gm_ed2 = st.columns([3.2, 1.2])
        ed_maps_in = gm_ed1.text_input(
            "Enlace de Google Maps (o busca el lugar para jalar la dirección):",
            placeholder="https://maps.app.goo.gl/... o 'Circo Volador CDMX'",
            key=key_ed_maps,
        )
        gm_ed2.write("")
        gm_ed2.write("")
        gm_ed2.button(
            "📍 Jalar Dirección de Maps",
            key=f"btn_ed_maps_{id_ev_activo}",
            use_container_width=True,
            on_click=_cb_jalar_direccion_editar,
            args=(db, ev_actual, id_ev_activo, google_api_key),
        )

        ev_actual["url_maps"] = ed_maps_in.strip()
        ev_actual["direccion_completa"] = st.text_input(
            "Dirección completa escrita:",
            placeholder="Ej. Calz. de la Viga 146, Jamaica, Venustiano Carranza, 15800 Ciudad de México, CDMX",
            key=key_ed_dir,
        )
        if ev_actual.get("url_maps"):
            st.link_button("🗺️ Ver Ubicación en Google Maps ↗", ev_actual["url_maps"])

        ev_actual["objetivo"] = st.text_area("Objetivo:", value=ev_actual.get("objetivo", ""), key=f"ed_obj_{id_ev_activo}")
        ev_actual["descripcion"] = st.text_area("Alcance y detalles generales:", value=ev_actual.get("descripcion", ""), key=f"ed_des_{id_ev_activo}")

        inc_log_edit = st.checkbox(
            "📋 Incluir detalles de logística interna y dinámicas en Alcance",
            value=bool(ev_actual.get("incluir_logistica", False)),
            key=f"ed_inc_log_{id_ev_activo}",
        )
        ev_actual["incluir_logistica"] = inc_log_edit

        if inc_log_edit:
            ev_actual["dinamicas_internas"] = st.text_area(
                "Dinámicas internas del evento:",
                value=ev_actual.get("dinamicas_internas", ""),
                height=65,
                key=f"ed_din_int_{id_ev_activo}",
            )
            el1, el2 = st.columns(2)
            ev_actual["horarios_comida"] = el1.text_area(
                "Horarios de comida y descanso:",
                value=ev_actual.get("horarios_comida", ""),
                height=65,
                key=f"ed_hor_com_{id_ev_activo}",
            )
            ev_actual["elementos_externos"] = el2.text_area(
                "Elementos externos / Edecanes / Dinámica externa:",
                value=ev_actual.get("elementos_externos", ""),
                height=65,
                key=f"ed_elem_ext_{id_ev_activo}",
            )

        if st.button("💾 Guardar Cambios Generales", key=f"save_ed_{id_ev_activo}"):
            _persistir_todo(db)
            st.success("Datos generales actualizados.")
            st.rerun()

    st.markdown("---")
    _render_editor_checklist_y_presupuesto(db, ev_actual, prefijo_key="int")

    st.markdown("---")
    with st.expander("👁️ Vista Previa - Brief Ejecutivo", expanded=True):
        st.components.v1.html(html_brief, height=840, scrolling=True)