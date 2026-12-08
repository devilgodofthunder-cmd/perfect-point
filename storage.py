# storage.py
import copy
import hashlib
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent
CARPETA_USUARIOS = BASE_DIR / "datos_usuarios"
CARPETA_USUARIOS.mkdir(exist_ok=True)
ARCHIVO_CUENTAS = CARPETA_USUARIOS / "registro_cuentas.json"
ARCHIVO_LEGACY = BASE_DIR / "datos_marketing.json"
BACKUP_LEGACY = Path.home() / ".perfect_point_data" / "datos_marketing.json"

DIAS_DEMO_DEFAULT = 12
CORREO_ADMIN_PRINCIPAL = "contacto@pointgridmx.com"
CUENTA_SUPER_ADMIN_ID = "cta-super-admin-equipo"


def estructura_marca_limpia() -> dict:
    return {
        "presupuestos": [],
        "gastos": [],
        "contenidos": [],
        "parrilla": [],
        "eventos": [],
        "resultados": [],
        "archivos": [],
        "logo_b64": None,
    }


DATOS_POR_DEFECTO = {
    "gemini_api_key": "",
    "marcas": {
        "Mi Marca": estructura_marca_limpia(),
    },
    "marca_activa": "Mi Marca",
    "datos_presupuesto": {},
    "stock_inventario": {},
    "datos_contenido": {},
    "calendario_nativo": {},
    "config_calendario": {},
    "config_resultados": {},
    "almacen_creativo": {
        "top5_curado": {},
        "prospeccion_eventos_ia": {},
        "boveda_items": [],
    },
}


def obtener_api_key_servidor() -> str:
    try:
        if "GEMINI_API_KEY" in st.secrets:
            return str(st.secrets["GEMINI_API_KEY"]).strip()
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY", "").strip()


def obtener_admin_emails() -> list[str]:
    raw = ""
    try:
        if "ADMIN_EMAILS" in st.secrets:
            raw = str(st.secrets["ADMIN_EMAILS"])
    except Exception:
        pass
    if not raw:
        raw = os.getenv("ADMIN_EMAILS", "")

    correos = {CORREO_ADMIN_PRINCIPAL.strip().lower()}
    for e in raw.split(","):
        if e.strip():
            correos.add(e.strip().lower())
    return list(correos)


def generar_user_id(email: str) -> str:
    clean = str(email).strip().lower()
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()[:16]


def es_cuenta_super_admin(user_id: str | None = None) -> bool:
    uid = user_id or st.session_state.get("id_cuenta_activa", "")
    if uid in (CUENTA_SUPER_ADMIN_ID, "super-admin-global"):
        return True
    if st.session_state.get("es_super_admin_plataforma", False):
        return True
    return False


def obtener_user_id_actual() -> str:
    try:
        cta_id = st.session_state.get("id_cuenta_activa", "")
        if cta_id:
            return str(cta_id)
        uid = st.session_state.get("auth_user_id", "")
        if uid:
            return str(uid)
        ukey = st.session_state.get("auth_user_key", "invitado")
        return generar_user_id(ukey)
    except Exception:
        return generar_user_id("invitado")


def obtener_carpeta_media_usuario(subcarpeta: str, user_id: str | None = None) -> str:
    """Crea y devuelve una subcarpeta aislada por cuenta para archivos multimedia y adjuntos."""
    uid = user_id or obtener_user_id_actual()
    ruta = BASE_DIR / subcarpeta / uid
    ruta.mkdir(parents=True, exist_ok=True)
    return str(ruta)


def obtener_archivo_usuario(user_id: str | None = None) -> Path:
    uid = user_id or obtener_user_id_actual()
    return CARPETA_USUARIOS / f"user_{uid}.json"


# =============================================================================
# GESTIÓN DE CUENTAS, DEMO Y SUSCRIPCIONES
# =============================================================================
def cargar_registro_cuentas() -> dict:
    if not ARCHIVO_CUENTAS.exists():
        return {"usuarios": {}}
    try:
        with open(ARCHIVO_CUENTAS, "r", encoding="utf-8") as f:
            data = json.load(f)
        if "usuarios" not in data or not isinstance(data["usuarios"], dict):
            return {"usuarios": {}}
        return data
    except Exception:
        return {"usuarios": {}}


def guardar_registro_cuentas(registro: dict) -> None:
    with open(ARCHIVO_CUENTAS, "w", encoding="utf-8") as f:
        json.dump(registro, f, ensure_ascii=False, indent=4)


def autenticar_o_registrar_usuario(nombre_usuario: str, email: str) -> dict:
    email_norm = str(email).strip().lower()
    nombre_clean = str(nombre_usuario).strip()
    uid = generar_user_id(email_norm)
    ahora = datetime.now()

    registro = cargar_registro_cuentas()
    usuarios = registro["usuarios"]
    admins = obtener_admin_emails()
    es_admin = email_norm in admins

    if uid not in usuarios:
        vence_demo = ahora + timedelta(days=DIAS_DEMO_DEFAULT)
        usuarios[uid] = {
            "user_id": uid,
            "nombre": nombre_clean,
            "email": email_norm,
            "fecha_registro": ahora.isoformat(),
            "ultimo_acceso": ahora.isoformat(),
            "plan": "admin" if es_admin else "demo",
            "estatus": "activo",
            "expira_el": (ahora + timedelta(days=3650)).isoformat() if es_admin else vence_demo.isoformat(),
            "notas_admin": "",
        }
        guardar_registro_cuentas(registro)
    else:
        if nombre_clean:
            usuarios[uid]["nombre"] = nombre_clean
        usuarios[uid]["ultimo_acceso"] = ahora.isoformat()
        if es_admin:
            usuarios[uid]["plan"] = "admin"
            usuarios[uid]["estatus"] = "activo"
        guardar_registro_cuentas(registro)

    return verificar_estado_suscripcion(uid)


def verificar_estado_suscripcion(user_id: str) -> dict:
    registro = cargar_registro_cuentas()
    info = registro["usuarios"].get(user_id)
    if not info:
        return {"acceso_permitido": False, "motivo": "Cuenta no encontrada", "dias_restantes": 0, "info": {}}

    email_norm = info.get("email", "").lower()
    if email_norm in obtener_admin_emails() or info.get("plan") == "admin":
        info["plan"] = "admin"
        info["estatus"] = "activo"
        return {"acceso_permitido": True, "motivo": "Administrador", "dias_restantes": 9999, "info": info}

    if info.get("estatus") == "suspendido":
        return {"acceso_permitido": False, "motivo": "Cuenta suspendida por administración", "dias_restantes": 0, "info": info}

    try:
        expira_dt = datetime.fromisoformat(info.get("expira_el", ""))
    except Exception:
        expira_dt = datetime.now() - timedelta(seconds=1)

    ahora = datetime.now()
    if ahora <= expira_dt:
        segundos_rest = (expira_dt - ahora).total_seconds()
        dias_rest = max(1, int((segundos_rest + 86399) // 86400))
        return {
            "acceso_permitido": True,
            "motivo": "Vigente",
            "dias_restantes": dias_rest,
            "info": info,
        }

    if info.get("estatus") != "vencido":
        info["estatus"] = "vencido"
        guardar_registro_cuentas(registro)

    return {
        "acceso_permitido": False,
        "motivo": "Periodo de prueba o suscripción vencida",
        "dias_restantes": 0,
        "info": info,
    }


def actualizar_suscripcion_usuario(user_id: str, nuevo_plan: str, dias_vigencia: int, estatus: str = "activo", notas: str = "") -> bool:
    registro = cargar_registro_cuentas()
    if user_id not in registro["usuarios"]:
        return False
    u = registro["usuarios"][user_id]
    u["plan"] = nuevo_plan
    u["estatus"] = estatus
    u["expira_el"] = (datetime.now() + timedelta(days=int(dias_vigencia))).isoformat()
    u["notas_admin"] = notas
    guardar_registro_cuentas(registro)
    return True


def listar_todos_los_user_ids() -> list[str]:
    ids = []
    for p in CARPETA_USUARIOS.glob("user_*.json"):
        uid = p.stem.replace("user_", "")
        if uid:
            ids.append(uid)
    return ids


# =============================================================================
# LECTURA Y ESCRITURA ESTRICTAMENTE AISLADA POR CUENTA
# =============================================================================
def cargar_datos(user_id: str | None = None) -> dict:
    uid = user_id or obtener_user_id_actual()
    archivo = obtener_archivo_usuario(uid)
    es_sa = es_cuenta_super_admin(uid)

    # Si es el Superadministrador y aún no tiene archivo propio, migrar su datos_marketing.json intacto
    if es_sa and not archivo.exists():
        for candidato_legacy in (ARCHIVO_LEGACY, BACKUP_LEGACY):
            if candidato_legacy.exists():
                try:
                    with open(candidato_legacy, "r", encoding="utf-8") as f_leg:
                        datos_leg = json.load(f_leg)
                    if isinstance(datos_leg, dict) and datos_leg:
                        if not datos_leg.get("gemini_api_key"):
                            datos_leg["gemini_api_key"] = obtener_api_key_servidor()
                        guardar_datos(datos_leg, user_id=uid)
                        return datos_leg
                except Exception:
                    pass

    # Si es cualquier otro usuario/lead nuevo, crear entorno 100% limpio y sin API Key compartida
    if not archivo.exists():
        datos = copy.deepcopy(DATOS_POR_DEFECTO)
        datos["gemini_api_key"] = obtener_api_key_servidor() if es_sa else ""
        guardar_datos(datos, user_id=uid)
        return datos

    try:
        with open(archivo, "r", encoding="utf-8") as f:
            datos = json.load(f)
        if not isinstance(datos, dict):
            datos = copy.deepcopy(DATOS_POR_DEFECTO)

        if es_sa:
            if not datos.get("gemini_api_key"):
                datos["gemini_api_key"] = obtener_api_key_servidor()
        else:
            # Cada usuario usa exclusivamente la API Key que él mismo guardó en su cuenta
            datos["gemini_api_key"] = str(datos.get("gemini_api_key", "")).strip()
        return datos
    except Exception:
        datos = copy.deepcopy(DATOS_POR_DEFECTO)
        datos["gemini_api_key"] = obtener_api_key_servidor() if es_sa else ""
        return datos


def guardar_datos(datos: dict, user_id: str | None = None) -> None:
    uid = user_id or obtener_user_id_actual()
    archivo = obtener_archivo_usuario(uid)
    datos_a_guardar = copy.deepcopy(dict(datos))
    datos_a_guardar["gemini_api_key"] = str(datos_a_guardar.get("gemini_api_key", "")).strip()

    with open(archivo, "w", encoding="utf-8") as f:
        json.dump(datos_a_guardar, f, ensure_ascii=False, indent=2)

    # Mantener respaldo del Superadministrador únicamente en su propio respaldo
    if es_cuenta_super_admin(uid):
        try:
            with open(ARCHIVO_LEGACY, "w", encoding="utf-8") as f_sa:
                json.dump(datos_a_guardar, f_sa, ensure_ascii=False, indent=2)
            BACKUP_LEGACY.parent.mkdir(parents=True, exist_ok=True)
            with open(BACKUP_LEGACY, "w", encoding="utf-8") as f_bk:
                json.dump(datos_a_guardar, f_bk, ensure_ascii=False, indent=2)
        except Exception:
            pass