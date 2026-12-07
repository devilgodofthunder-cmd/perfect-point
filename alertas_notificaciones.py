import json
import os
from datetime import datetime, timedelta, timezone
import streamlit as st
import streamlit.components.v1 as components

ALERTAS_POR_CUENTA_FILE = "alertas_por_cuenta.json"
REGISTRO_COMPRADORES_FILE = "cuentas_clientes_pp.json"
SUPER_ADMIN_USUARIO_DEFAULT = "Luis Gonzalez"

PRIORIDAD_NIVEL = {
    "rojo": 0,
    "amarillo": 1,
    "verde": 2,
}


def _cargar_json(ruta, default):
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default
    return default


def _guardar_json(ruta, data):
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def obtener_hora_local_actual():
    offset_min = st.session_state.get("offset_minutos_local")
    if isinstance(offset_min, (int, float)):
        dt_utc = datetime.now(timezone.utc).replace(tzinfo=None)
        return dt_utc - timedelta(minutes=int(offset_min))
    return datetime.now()


def a_formato_12h(dt_obj):
    hora24 = dt_obj.hour
    periodo = "PM" if hora24 >= 12 else "AM"
    hora12 = hora24 % 12
    if hora12 == 0:
        hora12 = 12
    return f"{hora12}:{dt_obj.minute:02d} {periodo}"


def _construir_dt_desde_12h(fecha_prog, hora_12, minuto_sel, periodo_ampm):
    h12 = int(hora_12) % 12
    hora24 = h12 + 12 if periodo_ampm == "PM" else h12
    return datetime.combine(fecha_prog, datetime.min.time()).replace(
        hour=hora24, minute=int(minuto_sel), second=0
    )


def _formatear_prog_para_mostrar(alerta):
    if alerta.get("programada_12h"):
        return alerta["programada_12h"]
    prog_raw = alerta.get("programada_para", alerta.get("fecha_creacion", ""))
    try:
        dt_p = datetime.strptime(prog_raw, "%Y-%m-%d %H:%M")
        return f"{dt_p.strftime('%Y-%m-%d')} {a_formato_12h(dt_p)}"
    except Exception:
        return prog_raw


def _parsear_dt_programada(prog_str):
    if not prog_str:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(prog_str, fmt)
        except Exception:
            continue
    return None


def _clave_cuenta_efectiva(id_cuenta=None):
    cta_id = id_cuenta or st.session_state.get("id_cuenta_activa")
    if cta_id:
        return cta_id
    if st.session_state.get("es_super_admin_plataforma"):
        return "cta-super-admin-equipo"
    return "default"


def obtener_alertas_cuenta(id_cuenta=None):
    todas = _cargar_json(ALERTAS_POR_CUENTA_FILE, {})
    if not isinstance(todas, dict):
        todas = {}
    clave = _clave_cuenta_efectiva(id_cuenta)
    if clave not in todas or not isinstance(todas[clave], dict):
        todas[clave] = {"activas": [], "archivadas": []}
        _guardar_json(ALERTAS_POR_CUENTA_FILE, todas)
    todas[clave].setdefault("activas", [])
    todas[clave].setdefault("archivadas", [])
    return todas


def _obtener_integrantes_cuenta(id_cuenta=None):
    clave = _clave_cuenta_efectiva(id_cuenta)
    nombres = []
    cuentas = _cargar_json(REGISTRO_COMPRADORES_FILE, [])

    candidatos_ids = [clave]
    if clave in ("super-admin-global", "cta-super-admin-equipo"):
        candidatos_ids = ["cta-super-admin-equipo", "super-admin-global"]

    cta = next((c for c in cuentas if c.get("id_cuenta") in candidatos_ids), None)
    if cta:
        admin_nom = str(cta.get("admin_nombre", "")).strip()
        if admin_nom and admin_nom not in nombres:
            nombres.append(admin_nom)
        for u in cta.get("usuarios", []):
            nom = str(u.get("nombre", "")).strip()
            if nom and nom not in nombres:
                nombres.append(nom)

    if "cta-super-admin-equipo" in candidatos_ids and SUPER_ADMIN_USUARIO_DEFAULT not in nombres:
        nombres.insert(0, SUPER_ADMIN_USUARIO_DEFAULT)

    usr_act = st.session_state.get("usuario_activo") or {}
    nom_act = str(usr_act.get("nombre", "")).strip()
    if nom_act and nom_act not in nombres:
        nombres.append(nom_act)

    if not nombres:
        nombres.append(SUPER_ADMIN_USUARIO_DEFAULT)

    return nombres


def usuario_puede_accionar_videollamada(usuario_actual=None):
    return True


def alerta_visible_para_usuario(alerta, usuario_actual):
    nombre_usr = str((usuario_actual or {}).get("nombre", "")).strip().lower()
    creador = str(alerta.get("creado_por", "")).strip().lower()
    excluir_creador = bool(alerta.get("excluir_creador", False))

    if excluir_creador and nombre_usr and creador == nombre_usr:
        return False

    destino_tipo = str(alerta.get("destino_tipo", "equipo")).strip().lower()
    if destino_tipo in ("equipo", "todos", "para todo el equipo"):
        return True

    destino_persona = str(alerta.get("destino_persona", "")).strip().lower()
    if destino_tipo in ("mi", "persona", "especifico", "específico"):
        return (bool(nombre_usr) and nombre_usr == destino_persona) or (
            not excluir_creador and bool(nombre_usr) and nombre_usr == creador
        )
    return True


def _sincronizar_motor_notificaciones_en_parent(activas_visibles, solicitar_permiso=False):
    if "offset_minutos_local" not in st.session_state:
        st.session_state.offset_minutos_local = 360

    if "pp_tz" in st.query_params:
        try:
            st.session_state.offset_minutos_local = int(st.query_params["pp_tz"])
        except Exception:
            pass
    if "pp_np" in st.query_params:
        st.session_state.estado_permiso_notif = str(st.query_params["pp_np"])

    ahora_loc = obtener_hora_local_actual()
    payload_alertas = []
    for a in activas_visibles:
        dt_p = _parsear_dt_programada(a.get("programada_para", ""))
        if not dt_p:
            continue
        diff_ms = int((dt_p - ahora_loc).total_seconds() * 1000)
        payload_alertas.append(
            {
                "id": str(a.get("id", "")),
                "prog_key": f"{a.get('id', '')}_{a.get('programada_para', '')}",
                "titulo": f"PERFECT POINT • {a.get('categoria', 'Recordatorio')}: {a.get('titulo', '')}",
                "cuerpo": f"{a.get('mensaje', '')} • {a.get('destino_etiqueta', 'Equipo')} ({_formatear_prog_para_mostrar(a)})",
                "nivel": a.get("nivel", "verde"),
                "delay_ms": diff_ms,
            }
        )

    safe_alertas_json = json.dumps(payload_alertas)
    force_req_js = "true" if solicitar_permiso else "false"

    components.html(
        f"""
        <script>
        (function() {{
            const parentWin = window.parent;
            const alertas = {safe_alertas_json};
            const forceReq = {force_req_js};

            function syncUrlParams() {{
                try {{
                    const off = new Date().getTimezoneOffset();
                    const perm = ("Notification" in parentWin) ? parentWin.Notification.permission : "unsupported";
                    const url = new URL(parentWin.location.href);
                    let changed = false;
                    if (url.searchParams.get("pp_tz") !== String(off)) {{
                        url.searchParams.set("pp_tz", String(off));
                        changed = true;
                    }}
                    if (url.searchParams.get("pp_np") !== String(perm)) {{
                        url.searchParams.set("pp_np", String(perm));
                        changed = true;
                    }}
                    if (changed) {{
                        parentWin.history.replaceState({{}}, "", url.toString());
                    }}
                }} catch (e) {{}}
            }}

            function playChime(nivel) {{
                try {{
                    const AudioCtx = parentWin.AudioContext || parentWin.webkitAudioContext;
                    if (!AudioCtx) return;
                    const ctx = new AudioCtx();
                    const osc = ctx.createOscillator();
                    const gain = ctx.createGain();
                    osc.type = "sine";
                    const baseFreq = nivel === "rojo" ? 740 : (nivel === "amarillo" ? 620 : 520);
                    osc.frequency.setValueAtTime(baseFreq, ctx.currentTime);
                    osc.frequency.exponentialRampToValueAtTime(baseFreq * 1.25, ctx.currentTime + 0.16);
                    gain.gain.setValueAtTime(0.001, ctx.currentTime);
                    gain.gain.exponentialRampToValueAtTime(0.05, ctx.currentTime + 0.03);
                    gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.30);
                    osc.connect(gain);
                    gain.connect(ctx.destination);
                    osc.start();
                    osc.stop(ctx.currentTime + 0.31);
                }} catch (e) {{}}
            }}

            function fireSystemNotification(item) {{
                try {{
                    parentWin.__ppNotifFired = parentWin.__ppNotifFired || {{}};
                    if (parentWin.__ppNotifFired[item.prog_key]) return;
                    parentWin.__ppNotifFired[item.prog_key] = true;
                    playChime(item.nivel);
                    if ("Notification" in parentWin && parentWin.Notification.permission === "granted") {{
                        const n = new parentWin.Notification(item.titulo, {{
                            body: item.cuerpo,
                            tag: item.prog_key,
                            requireInteraction: true
                        }});
                        n.onclick = function() {{
                            try {{ parentWin.focus(); n.close(); }} catch (err) {{}}
                        }};
                    }}
                }} catch (e) {{}}
            }}

            if ("Notification" in parentWin) {{
                if (forceReq || parentWin.Notification.permission === "default") {{
                    try {{
                        parentWin.Notification.requestPermission().then(function() {{
                            syncUrlParams();
                        }});
                    }} catch (e) {{}}
                }}
            }}
            syncUrlParams();

            parentWin.__ppTimersMap = parentWin.__ppTimersMap || {{}};
            const vigentes = new Set();

            alertas.forEach(function(item) {{
                vigentes.add(item.prog_key);
                if (item.delay_ms <= 0 && item.delay_ms >= -86400000) {{
                    fireSystemNotification(item);
                }} else if (item.delay_ms > 0 && item.delay_ms <= 86400000) {{
                    if (!parentWin.__ppTimersMap[item.prog_key]) {{
                        parentWin.__ppTimersMap[item.prog_key] = parentWin.setTimeout(function() {{
                            fireSystemNotification(item);
                            delete parentWin.__ppTimersMap[item.prog_key];
                        }}, item.delay_ms);
                    }}
                }}
            }});

            Object.keys(parentWin.__ppTimersMap).forEach(function(k) {{
                if (!vigentes.has(k)) {{
                    parentWin.clearTimeout(parentWin.__ppTimersMap[k]);
                    delete parentWin.__ppTimersMap[k];
                }}
            }});
        }})();
        </script>
        """,
        height=0,
    )


def _quitar_de_cola_lateral(alerta_id):
    cola = st.session_state.get("avisos_laterales_activos")
    if isinstance(cola, list):
        st.session_state.avisos_laterales_activos = [
            x for x in cola if isinstance(x, dict) and x.get("alerta_id") != alerta_id
        ]
    if isinstance(st.session_state.get("aviso_lateral_activo"), dict) and st.session_state["aviso_lateral_activo"].get("alerta_id") == alerta_id:
        st.session_state.aviso_lateral_activo = None


def _resolver_alerta_por_id(alerta_id, nota_resolucion=""):
    clave = _clave_cuenta_efectiva()
    todas_alertas = obtener_alertas_cuenta(clave)
    activas = todas_alertas[clave]["activas"]
    archivadas = todas_alertas[clave]["archivadas"]
    autor_actual = (st.session_state.get("usuario_activo") or {}).get("nombre", "Usuario")
    ahora_loc = obtener_hora_local_actual()

    for i, item in enumerate(list(activas)):
        if item.get("id") == alerta_id:
            resuelta = activas.pop(i)
            resuelta["acuse_por"] = autor_actual
            resuelta["acuse_fecha"] = f"{ahora_loc.strftime('%Y-%m-%d')} {a_formato_12h(ahora_loc)}"
            resuelta["nota_resolucion"] = (nota_resolucion or "").strip() or "Resuelto"
            archivadas.insert(0, resuelta)
            todas_alertas[clave]["activas"] = activas
            todas_alertas[clave]["archivadas"] = archivadas
            _guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
            break

    st.session_state.alerta_resolviendo_id = None
    st.session_state.alerta_postergando_id = None
    _quitar_de_cola_lateral(alerta_id)


def _postergar_alerta_por_id(alerta_id, minutos=30):
    clave = _clave_cuenta_efectiva()
    todas_alertas = obtener_alertas_cuenta(clave)
    activas = todas_alertas[clave]["activas"]
    dt_nueva = obtener_hora_local_actual() + timedelta(minutes=minutos)
    nueva_hora_24 = dt_nueva.strftime("%Y-%m-%d %H:%M")
    nueva_hora_12 = f"{dt_nueva.strftime('%Y-%m-%d')} {a_formato_12h(dt_nueva)}"

    for item in activas:
        if item.get("id") == alerta_id:
            item["programada_para"] = nueva_hora_24
            item["programada_12h"] = nueva_hora_12
            st.session_state.notificaciones_disparadas = [
                k for k in st.session_state.get("notificaciones_disparadas", []) if str(alerta_id) not in str(k)
            ]
            break

    todas_alertas[clave]["activas"] = activas
    _guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
    st.session_state.alerta_postergando_id = None
    _quitar_de_cola_lateral(alerta_id)


def activar_aviso_en_hora(alerta, clave_unica):
    if "notificaciones_disparadas" not in st.session_state:
        st.session_state.notificaciones_disparadas = []
    if clave_unica in st.session_state.notificaciones_disparadas:
        return
    st.session_state.notificaciones_disparadas.append(clave_unica)

    ahora_loc = obtener_hora_local_actual()
    nv = alerta.get("nivel", "verde")
    nv_limpio = nv if nv in ("verde", "amarillo", "rojo") else "verde"
    prog_12h = _formatear_prog_para_mostrar(alerta)
    titulo = f"PERFECT POINT • {alerta.get('categoria', 'Recordatorio')}: {alerta.get('titulo', '')}"
    cuerpo = f"{alerta.get('mensaje', '')} • {alerta.get('destino_etiqueta', '')} (Prog: {prog_12h})"

    item_aviso = {
        "titulo": titulo,
        "cuerpo": cuerpo,
        "nivel": nv_limpio,
        "clave": clave_unica,
        "alerta_id": alerta.get("id"),
        "tipo_aviso": alerta.get("tipo_aviso", "alerta"),
        "url_videollamada": alerta.get("url_videollamada", ""),
        "hora": a_formato_12h(ahora_loc),
        "orden_llegada": len(st.session_state.get("notificaciones_disparadas", [])),
    }

    if not isinstance(st.session_state.get("avisos_laterales_activos"), list):
        st.session_state.avisos_laterales_activos = []

    aid_actual = item_aviso.get("alerta_id")
    st.session_state.avisos_laterales_activos = [
        x for x in st.session_state.avisos_laterales_activos
        if not (aid_actual and x.get("alerta_id") == aid_actual)
    ]
    st.session_state.avisos_laterales_activos.append(item_aviso)
    st.session_state.aviso_lateral_activo = item_aviso


def _render_caja_resolucion_o_postergacion(alerta, idx_sufijo):
    aid = alerta.get("id")
    if not aid:
        return

    if st.session_state.get("alerta_resolviendo_id") == aid:
        with st.container(border=True):
            nota_txt = st.text_input(
                "¿Cómo se resolvió?",
                placeholder="Ej. Ya le llamé a Juan",
                key=f"inp_res_{aid}_{idx_sufijo}",
            )
            c1, c2 = st.columns(2, gap="small")
            with c1:
                if st.button("Confirmar", key=f"btn_conf_res_{aid}_{idx_sufijo}", use_container_width=True):
                    _resolver_alerta_por_id(aid, nota_resolucion=nota_txt)
                    st.rerun()
            with c2:
                if st.button("Cancelar", key=f"btn_canc_res_{aid}_{idx_sufijo}", use_container_width=True):
                    st.session_state.alerta_resolviendo_id = None
                    st.rerun()

    if st.session_state.get("alerta_postergando_id") == aid:
        with st.container(border=True):
            st.markdown(
                """<div class="pp-monito-dialog">
<div class="pp-monito-avatar">🤖</div>
<div class="pp-monito-bubble">Ya no postergues¡¡ Debes avanzar</div>
</div>""",
                unsafe_allow_html=True,
            )
            p1, p2, p3 = st.columns(3, gap="small")
            with p1:
                if st.button("+30 min", key=f"btn_pos_30_{aid}_{idx_sufijo}", use_container_width=True):
                    _postergar_alerta_por_id(aid, minutos=30)
                    st.rerun()
            with p2:
                if st.button("+1 hora", key=f"btn_pos_60_{aid}_{idx_sufijo}", use_container_width=True):
                    _postergar_alerta_por_id(aid, minutos=60)
                    st.rerun()
            with p3:
                if st.button("Cancelar", key=f"btn_canc_pos_{aid}_{idx_sufijo}", use_container_width=True):
                    st.session_state.alerta_postergando_id = None
                    st.rerun()


def render_aviso_flotante_luminoso():
    """Lista de avisos flotantes ordenada por prioridad (rojo > amarillo > verde) mientras no se atiendan."""
    clave = _clave_cuenta_efectiva()
    todas_alertas = obtener_alertas_cuenta(clave)
    ids_activos_en_db = {x.get("id") for x in todas_alertas[clave].get("activas", []) if x.get("id")}

    cola = st.session_state.get("avisos_laterales_activos")
    if not isinstance(cola, list):
        cola = []
    if not cola and isinstance(st.session_state.get("aviso_lateral_activo"), dict):
        cola = [st.session_state["aviso_lateral_activo"]]

    cola_vigente = [
        x for x in cola
        if isinstance(x, dict) and (not x.get("alerta_id") or x.get("alerta_id") in ids_activos_en_db)
    ]

    # Ordenar por prioridad: rojo (0) -> amarillo (1) -> verde (2), y luego por orden de llegada
    cola_ordenada = sorted(
        cola_vigente,
        key=lambda item: (
            PRIORIDAD_NIVEL.get(item.get("nivel", "verde"), 2),
            int(item.get("orden_llegada", 0)),
        ),
    )
    st.session_state.avisos_laterales_activos = cola_ordenada

    if not cola_ordenada:
        return

    st.markdown(
        """
        <style>
        @keyframes ppFlotanteLuminoso {
            0%, 100% {
                transform: translateY(0px);
            }
            50% {
                transform: translateY(-2px);
            }
        }
        .pp-aviso-flotante-box {
            background: rgba(8, 13, 15, 0.98);
            border-radius: 14px;
            padding: 11px 13px;
            margin: 8px 0 6px 0;
            animation: ppFlotanteLuminoso 1.8s ease-in-out infinite;
        }
        .pp-letrero-badge {
            display: inline-block;
            font-size: 0.68rem;
            font-weight: 900;
            text-transform: uppercase;
            letter-spacing: 0.8px;
            padding: 2px 8px;
            border-radius: 999px;
            margin-bottom: 5px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

    colores_nivel = {
        "verde": ("#22c55e", "rgba(34, 197, 94, 0.24)", "rgba(34, 197, 94, 0.72)"),
        "amarillo": ("#eab308", "rgba(234, 179, 8, 0.24)", "rgba(234, 179, 8, 0.75)"),
        "rojo": ("#ef4444", "rgba(239, 68, 68, 0.28)", "rgba(239, 68, 68, 0.85)"),
    }

    for idx_av, aviso in enumerate(cola_ordenada):
        aid = aviso.get("alerta_id") or f"sin-id-{idx_av}"
        nv = aviso.get("nivel", "verde")
        es_videollamada = aviso.get("tipo_aviso") == "videollamada"
        url_vid = aviso.get("url_videollamada", "")
        hex_c, bg_c, glow_c = colores_nivel.get(nv, colores_nivel["verde"])

        st.markdown(
            f"""
            <div class="pp-aviso-flotante-box" style="border: 2px solid {hex_c}; border-left: 7px solid {hex_c}; box-shadow: 0 0 14px {glow_c}, 0 0 22px {bg_c};">
                <div class="pp-letrero-badge" style="color:{hex_c}; background:{bg_c};">#{idx_av + 1} • {"VIDEOLLAMADA" if es_videollamada else nv.upper()} • {aviso.get("hora", "")}</div>
                <div style="font-weight:800; font-size:0.9rem; color:#ffffff; word-wrap:break-word;">{aviso.get("titulo", "")}</div>
                <div style="font-size:0.8rem; color:#e2e8f0; margin-top:4px; word-wrap:break-word;">{aviso.get("cuerpo", "")}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if es_videollamada and url_vid:
            st.link_button("🚀 Unirse a videollamada", url_vid, use_container_width=True)

        if aviso.get("alerta_id"):
            real_id = aviso.get("alerta_id")
            b1, b2 = st.columns(2, gap="small")
            with b1:
                if st.button("✅ Resolver", key=f"flot_res_{real_id}_{idx_av}", use_container_width=True):
                    st.session_state.alerta_resolviendo_id = real_id
                    st.session_state.alerta_postergando_id = None
                    st.rerun()
            with b2:
                if st.button("⏱️ Postergar", key=f"flot_pos_{real_id}_{idx_av}", use_container_width=True):
                    st.session_state.alerta_postergando_id = real_id
                    st.session_state.alerta_resolviendo_id = None
                    st.rerun()

            if st.session_state.get("alerta_resolviendo_id") == real_id:
                nota_flot = st.text_input(
                    "¿Cómo se resolvió?",
                    placeholder="Ej. Ya le llamé a Juan",
                    key=f"flot_nota_{real_id}_{idx_av}",
                )
                fc1, fc2 = st.columns(2, gap="small")
                with fc1:
                    if st.button("Confirmar", key=f"flot_conf_{real_id}_{idx_av}", use_container_width=True):
                        _resolver_alerta_por_id(real_id, nota_resolucion=nota_flot)
                        st.rerun()
                with fc2:
                    if st.button("Cancelar", key=f"flot_canc_{real_id}_{idx_av}", use_container_width=True):
                        st.session_state.alerta_resolviendo_id = None
                        st.rerun()

            if st.session_state.get("alerta_postergando_id") == real_id:
                st.markdown(
                    """<div class="pp-monito-dialog">
<div class="pp-monito-avatar">🤖</div>
<div class="pp-monito-bubble">Ya no postergues¡¡ Debes avanzar</div>
</div>""",
                    unsafe_allow_html=True,
                )
                fp1, fp2, fp3 = st.columns(3, gap="small")
                with fp1:
                    if st.button("+30 min", key=f"flot_pos30_{real_id}_{idx_av}", use_container_width=True):
                        _postergar_alerta_por_id(real_id, minutos=30)
                        st.rerun()
                with fp2:
                    if st.button("+1 hora", key=f"flot_pos60_{real_id}_{idx_av}", use_container_width=True):
                        _postergar_alerta_por_id(real_id, minutos=60)
                        st.rerun()
                with fp3:
                    if st.button("Cancelar", key=f"flot_canc_pos_{real_id}_{idx_av}", use_container_width=True):
                        st.session_state.alerta_postergando_id = None
                        st.rerun()
        else:
            if st.button("✖ Ocultar aviso", key=f"flot_hide_{idx_av}", use_container_width=True):
                st.session_state.avisos_laterales_activos = [
                    x for j, x in enumerate(cola_ordenada) if j != idx_av
                ]
                st.rerun()


@st.fragment(run_every="10s")
def vigilante_tiempo_real_alertas():
    clave = _clave_cuenta_efectiva()
    todas_alertas = obtener_alertas_cuenta(clave)
    activas_todas = todas_alertas[clave]["activas"]
    usuario_actual = st.session_state.get("usuario_activo") or {}
    activas_visibles = [a for a in activas_todas if alerta_visible_para_usuario(a, usuario_actual)]

    solicitar_ahora = bool(st.session_state.get("solicitar_permiso_ahora", False))
    if solicitar_ahora:
        st.session_state.solicitar_permiso_ahora = False

    _sincronizar_motor_notificaciones_en_parent(activas_visibles, solicitar_permiso=solicitar_ahora)

    ahora_local = obtener_hora_local_actual()
    for idx, a in enumerate(activas_visibles):
        dt_p = _parsear_dt_programada(a.get("programada_para", ""))
        if dt_p and dt_p <= ahora_local:
            clave_u = f"due-{a.get('id', idx)}-{a.get('programada_para', '')}"
            era_nuevo = clave_u not in st.session_state.get("notificaciones_disparadas", [])
            activar_aviso_en_hora(a, clave_u)
            if era_nuevo:
                st.rerun()


def render_micro_alertas_en_pantalla():
    clave = _clave_cuenta_efectiva()
    todas_alertas = obtener_alertas_cuenta(clave)
    datos_alerta = todas_alertas[clave]
    activas_todas = datos_alerta["activas"]
    archivadas = datos_alerta["archivadas"]
    usuario_actual = st.session_state.get("usuario_activo") or {}
    autor_actual = usuario_actual.get("nombre", "Usuario")
    integrantes = _obtener_integrantes_cuenta(clave)
    ahora_local = obtener_hora_local_actual()

    perm_raw = st.session_state.get("estado_permiso_notif", "default")
    estado_on_off = "ON" if perm_raw == "granted" else "OFF"
    color_estado = "#22c55e" if estado_on_off == "ON" else "#f59e0b"

    st.markdown('<div class="pp-panel-box">', unsafe_allow_html=True)
    st.markdown("### 🔔 Alertas y Recordatorios")
    st.markdown(
        f'<div style="font-size:0.8rem; font-weight:800; margin-bottom:6px; color:{color_estado};">'
        f'Estado de notificaciones: {estado_on_off}</div>',
        unsafe_allow_html=True,
    )
    if st.button("🔔 Activar mis notificaciones", key="btn_activar_mis_notif", use_container_width=True):
        st.session_state.solicitar_permiso_ahora = True
        st.rerun()

    render_aviso_flotante_luminoso()

    with st.expander("➕ Programar / crear recordatorio", expanded=False):
        tipo_dest = st.radio(
            "¿Para quién es este recordatorio?",
            ["Para mí", "Para todo el equipo", "Para alguien en específico"],
            horizontal=False,
            key="radio_destino_alerta",
        )
        persona_sel = ""
        if tipo_dest == "Para alguien en específico":
            persona_sel = st.selectbox("Selecciona integrante:", integrantes, key="sel_persona_alerta")

        with st.form("form_alerta_programada", clear_on_submit=True):
            sel_nivel = st.selectbox(
                "Foquito",
                [
                    ("verde", "🟢 Verde • Recordatorio"),
                    ("amarillo", "🟡 Amarillo • Aviso"),
                    ("rojo", "🔴 Rojo • Urgencia"),
                ],
                format_func=lambda x: x[1],
            )
            tit = st.text_input("Título")
            msg = st.text_area("Mensaje", height=70)

            sugerida = ahora_local + timedelta(minutes=2)
            h24_sug = sugerida.hour
            per_sug = "PM" if h24_sug >= 12 else "AM"
            h12_sug = h24_sug % 12 or 12

            fecha_prog = st.date_input("Fecha", value=ahora_local.date())
            c_h12, c_m, c_p = st.columns(3, gap="small")
            with c_h12:
                horas_12_lista = list(range(1, 13))
                hora_12 = st.selectbox("Hora", horas_12_lista, index=horas_12_lista.index(h12_sug))
            with c_m:
                min_sel = st.selectbox("Min", list(range(0, 60)), index=sugerida.minute, format_func=lambda x: f"{x:02d}")
            with c_p:
                periodo_ampm = st.selectbox("AM/PM", ["AM", "PM"], index=0 if per_sug == "AM" else 1)

            if st.form_submit_button("Guardar recordatorio"):
                if tit.strip() and msg.strip():
                    nv = sel_nivel[0]
                    cat = {"verde": "Recordatorio", "amarillo": "Aviso", "rojo": "Urgencia"}[nv]
                    dt_prog = _construir_dt_desde_12h(fecha_prog, hora_12, min_sel, periodo_ampm)
                    prog_dt_24 = dt_prog.strftime("%Y-%m-%d %H:%M")
                    prog_dt_12 = f"{dt_prog.strftime('%Y-%m-%d')} {a_formato_12h(dt_prog)}"

                    if tipo_dest == "Para mí":
                        dest_tipo = "mi"
                        dest_persona = autor_actual
                        dest_etiqueta = f"Para mí ({autor_actual})"
                    elif tipo_dest == "Para alguien en específico":
                        dest_tipo = "persona"
                        dest_persona = persona_sel
                        dest_etiqueta = f"Para {persona_sel}"
                    else:
                        dest_tipo = "equipo"
                        dest_persona = ""
                        dest_etiqueta = "Para todo el equipo"

                    alerta_id_nuevo = f"al-{int(datetime.now().timestamp() * 1000)}"
                    nueva_alerta = {
                        "id": alerta_id_nuevo,
                        "nivel": nv,
                        "categoria": cat,
                        "tipo_aviso": "alerta",
                        "titulo": tit.strip(),
                        "mensaje": msg.strip(),
                        "creado_por": autor_actual,
                        "destino_tipo": dest_tipo,
                        "destino_persona": dest_persona,
                        "destino_etiqueta": dest_etiqueta,
                        "fecha_creacion": f"{ahora_local.strftime('%Y-%m-%d')} {a_formato_12h(ahora_local)}",
                        "programada_para": prog_dt_24,
                        "programada_12h": prog_dt_12,
                    }
                    activas_todas.insert(0, nueva_alerta)
                    todas_alertas[clave]["activas"] = activas_todas
                    _guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                    st.rerun()

    if st.button("🗑️ Borrar todo el historial", key="btn_borrar_todo_historial", use_container_width=True):
        todas_alertas[clave] = {"activas": [], "archivadas": []}
        st.session_state.aviso_lateral_activo = None
        st.session_state.avisos_laterales_activos = []
        st.session_state.alerta_resolviendo_id = None
        st.session_state.alerta_postergando_id = None
        _guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
        st.rerun()

    activas_visibles = [a for a in activas_todas if alerta_visible_para_usuario(a, usuario_actual)]

    if not activas_visibles:
        st.caption("Sin recordatorios activos para tu perfil.")
    else:
        for idx, a in enumerate(activas_visibles):
            nv = a.get("nivel", "verde")
            es_vid = a.get("tipo_aviso") == "videollamada"
            dt_p = _parsear_dt_programada(a.get("programada_para", ""))
            prog_mostrar = _formatear_prog_para_mostrar(a)
            ya_llego_hora = bool(dt_p) and dt_p <= ahora_local
            estado_prog = "En hora" if ya_llego_hora else "Programado"

            if ya_llego_hora:
                activar_aviso_en_hora(a, f"due-{a.get('id', idx)}-{a.get('programada_para', '')}")

            alerta_html = f"""<div class="pp-alerta-card">
<div class="pp-alerta-header">
<span class="pp-foco pp-foco-{nv}"></span>
<span>{a["categoria"]}: {a["titulo"]}</span>
</div>
<div class="pp-alerta-msg">{a["mensaje"]}</div>
<div class="pp-alerta-meta"><b>{a.get("destino_etiqueta", "Equipo")}</b> • Por: <b>{a.get("creado_por", "Usuario")}</b> • Prog: {prog_mostrar} ({estado_prog})</div>
</div>"""
            st.markdown(alerta_html, unsafe_allow_html=True)

            if es_vid:
                url_v = a.get("url_videollamada", "")
                if url_v:
                    st.link_button("🚀 Unirse", url_v, use_container_width=True)

            b_res, b_pos = st.columns(2, gap="small")
            with b_res:
                if st.button("✅ Resolver", key=f"res_alerta_{a['id']}_{idx}", use_container_width=True):
                    st.session_state.alerta_resolviendo_id = a["id"]
                    st.session_state.alerta_postergando_id = None
                    st.rerun()
            with b_pos:
                if st.button("⏱️ Postergar", key=f"pos_alerta_{a['id']}_{idx}", use_container_width=True):
                    st.session_state.alerta_postergando_id = a["id"]
                    st.session_state.alerta_resolviendo_id = None
                    st.rerun()

            _render_caja_resolucion_o_postergacion(a, idx)

    if archivadas:
        with st.expander(
            f"📥 Archivadas / Resueltas ({len(archivadas)})",
            expanded=bool(st.session_state.get("archivadas_expandida", False)),
        ):
            for idx_ar, ar in enumerate(list(archivadas)):
                nota_res = ar.get("nota_resolucion", "Resuelto")
                st.markdown(
                    f"**{ar.get('titulo', '')}** — *{nota_res}* (Por {ar.get('acuse_por', '')} • {ar.get('acuse_fecha', '')})"
                )
                if st.button("Eliminar del archivo", key=f"del_arch_{ar['id']}_{idx_ar}"):
                    archivadas.pop(idx_ar)
                    todas_alertas[clave]["archivadas"] = archivadas
                    _guardar_json(ALERTAS_POR_CUENTA_FILE, todas_alertas)
                    st.session_state.archivadas_expandida = True
                    st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)