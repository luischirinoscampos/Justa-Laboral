import streamlit as st
from google import genai
from google.genai import types
from datetime import datetime
import pandas as pd
import os
import time
import hashlib
import random

# ==========================================
# 1. CONFIGURACIÓN INICIAL
# ==========================================
st.set_page_config(page_title="Aura - Tutora Virtual", page_icon="✨", layout="centered")

def obtener_api_key():
    clave_unica = st.secrets.get("gemini_api_key", None)
    if clave_unica and str(clave_unica).strip():
        return str(clave_unica).strip()

    bolsa = st.secrets.get("BOLSA_API_KEYS", [])
    if isinstance(bolsa, (list, tuple)):
        claves_validas = [str(k).strip() for k in bolsa if str(k).strip()]
        if claves_validas:
            return random.choice(claves_validas)
    return None

ARCHIVO_BITACORA = "consultas_local.csv"
ARCHIVO_CONOCIMIENTO = "vector_store.json"

# ==========================================
# 2. FUNCIÓN PARA REINICIAR CONVERSACIÓN (AURA COMPLETA)
# ==========================================
def reiniciar_conversacion():
    st.session_state.messages = [
        {
            "role": "assistant",
            "avatar": "✨",
            "content": (
                "📍 ¡Hola! Soy **Aura**, tu tutora académica en Derecho del Trabajo.\n\n"
                "Pertenezco al **Ecosistema Digital de Aprendizaje (EDA)** de esta unidad curricular, "
                "creada y desarrollada por el **Prof. Luis Ignacio Chirinos Campos**.\n\n"
                "Estoy aquí para acompañarte en tu **aprendizaje** con claridad, calidez y rigor jurídico.\n\n"
                "🛠️ **¿Qué puedo hacer por ti?**\n"
                "- Resolver dudas sobre los contenidos de la unidad\n"
                "- Explicar conceptos jurídicos complejos de forma sencilla\n"
                "- Ayudarte a preparar tus estudios\n"
                "- Orientarte en casos prácticos\n\n"
                "⚠️ **Importante**: No puedo ayudarte a resolver exámenes o evaluaciones. "
                "Mi propósito es apoyar tu **aprendizaje genuino**, no proporcionar atajos académicos.\n\n"
                "Cuéntame, ¿qué tema o consulta académica te trae hoy? 💬"
            )
        }
    ]
    st.session_state.ultimo_envio = 0.0
    st.session_state.modo_profesor = False
    st.session_state.profesor_autenticado = False

# ==========================================
# 3. CACHÉ DE RESPUESTAS (EN SESSION_STATE)
# ==========================================
CACHE_MAX = 200

if "cache_respuestas" not in st.session_state:
    st.session_state.cache_respuestas = {}

def obtener_cache(pregunta: str):
    clave = hashlib.md5(pregunta.lower().strip().encode()).hexdigest()
    return st.session_state.cache_respuestas.get(clave)

def guardar_cache(pregunta: str, respuesta: str):
    clave = hashlib.md5(pregunta.lower().strip().encode()).hexdigest()
    cache_dict = st.session_state.cache_respuestas
    if len(cache_dict) >= CACHE_MAX and clave not in cache_dict:
        for k in list(cache_dict.keys())[:20]:
            del cache_dict[k]
    cache_dict[clave] = respuesta

# ==========================================
# 4. CARGA DEL CONOCIMIENTO
# ==========================================
@st.cache_data
def cargar_contexto_catedra():
    if os.path.exists(ARCHIVO_CONOCIMIENTO):
        try:
            with open(ARCHIVO_CONOCIMIENTO, "r", encoding="utf-8") as f:
                contenido = f.read().strip()
                if len(contenido) > 2500:
                    return contenido[:2500] + "\n...[Contenido adicional disponible]"
                return contenido
        except Exception:
            return ""
    return ""

CONTEXTO_BASE = cargar_contexto_catedra()

# ==========================================
# 5. REGISTRO EN CSV LOCAL
# ==========================================
def registrar_consulta(pregunta: str, respuesta: str):
    ahora = datetime.now().strftime("%d-%m-%Y %H:%M:%S")
    pregunta_limpia = str(pregunta).replace("\n", " ").replace("\r", " ").replace(",", " ").strip()
    respuesta_limpia = str(respuesta).replace("\n", " ").replace("\r", " ").replace(",", " ").strip()

    nuevo_registro = pd.DataFrame([{
        "Cuándo": ahora,
        "Qué preguntó": pregunta_limpia,
        "Respuesta de Aura": respuesta_limpia
    }])

    try:
        if os.path.exists(ARCHIVO_BITACORA):
            nuevo_registro.to_csv(ARCHIVO_BITACORA, mode='a', header=False, index=False, encoding='utf-8')
        else:
            nuevo_registro.to_csv(ARCHIVO_BITACORA, mode='w', header=True, index=False, encoding='utf-8')
    except Exception:
        pass

# ==========================================
# 6. ESTILOS CSS (preservando la esencia visual)
# ==========================================
st.markdown("""
    <style>
    /* Fondo blanco */
    html, body, .stApp, .stAppViewContainer, .main, .block-container {
        background-color: #FFFFFF !important;
    }

    /* Texto azul oscuro */
    p, span, li, label, .stMarkdown, h1, h2, h3, h4, div {
        color: #0A2540 !important;
    }

    /* Header con identidad */
    .custom-header {
        text-align: center;
        margin-bottom: 20px;
        padding-bottom: 10px;
        border-bottom: 1px solid #E2E8F0;
    }
    .line-1 {
        font-size: 2rem;
        font-weight: 700;
        color: #0A2540 !important;
        margin-bottom: 0px;
    }
    .line-2 {
        font-size: 1rem;
        font-weight: 500;
        color: #1A3A5C !important;
    }
    .line-3 {
        font-size: 0.85rem;
        color: #4A5568 !important;
    }
    .line-4 {
        font-size: 0.75rem;
        color: #4A5568 !important;
        margin-top: 5px;
    }

    /* Ocultar sidebar y elementos de Streamlit */
    [data-testid="stSidebar"] {
        display: none !important;
    }
    #MainMenu, footer, header, [data-testid="stToolbar"] {
        display: none !important;
    }

    /* Input del chat */
    [data-testid="stChatInput"] > div {
        background-color: #F8FAFC !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 12px !important;
    }

    /* Botones */
    .stButton button {
        background-color: transparent !important;
        color: #4A5568 !important;
        font-size: 1.2rem !important;
        padding: 2px 10px !important;
        border: 1px solid #CBD5E1 !important;
        border-radius: 8px !important;
    }
    .stButton button:hover {
        color: #0A2540 !important;
        background-color: #F8FAFC !important;
        border-color: #0A2540 !important;
    }

    /* Panel del profesor */
    .panel-profesor {
        margin-top: 20px;
        padding: 15px;
        border-top: 1px solid #E2E8F0;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 7. ENCABEZADO COMPLETO (con desarrollador)
# ==========================================
st.markdown("""
    <div class="custom-header">
        <div class="line-1">Aura</div>
        <div class="line-2">Tutora Académica en Línea</div>
        <div class="line-3">Unidad Curricular: Derecho del Trabajo</div>
    </div>
""", unsafe_allow_html=True)

# ==========================================
# 8. INICIALIZACIÓN
# ==========================================
if "messages" not in st.session_state:
    reiniciar_conversacion()

if "ultimo_envio" not in st.session_state:
    st.session_state.ultimo_envio = 0.0

if "modo_profesor" not in st.session_state:
    st.session_state.modo_profesor = False

if "profesor_autenticado" not in st.session_state:
    st.session_state.profesor_autenticado = False

# ==========================================
# 9. BOTONES EN EXTREMOS
# ==========================================
col_izq, col_centro, col_der = st.columns([1, 10, 1])

with col_izq:
    if st.button("🔒", key="profesor_btn"):
        if st.session_state.modo_profesor:
            st.session_state.modo_profesor = False
            st.session_state.profesor_autenticado = False
        else:
            st.session_state.modo_profesor = True
            st.session_state.profesor_autenticado = False
        st.rerun()

with col_der:
    if st.button("🔄", key="reinicio_btn"):
        reiniciar_conversacion()
        st.rerun()

# ==========================================
# 10. MODO NORMAL (CHAT)
# ==========================================
if not st.session_state.modo_profesor:
    for message in st.session_state.messages:
        with st.chat_message(message["role"], avatar=message.get("avatar")):
            st.markdown(message["content"])

    # ==========================================
    # 11. DETECCIÓN DE EVALUACIONES
    # ==========================================
    PALABRAS_EVALUACION = [
        "examen", "evaluación", "prueba", "cuestionario",
        "dame la respuesta", "cuál es la opción", "respuesta correcta"
    ]

    def es_intento_evaluacion(pregunta: str) -> bool:
        return any(palabra in pregunta.lower() for palabra in PALABRAS_EVALUACION)

    # ==========================================
    # 12. LÓGICA DINÁMICA DE TOKENS
    # ==========================================
    def calcular_max_tokens(pregunta: str) -> int:
        pregunta_lower = pregunta.lower()
        palabras_largas = ["salario", "prestaciones", "contrato", "vacaciones", "utilidades"]
        palabras_cortas = ["qué es", "defina", "brevemente", "dos líneas", "en 2 lineas", "en una linea"]
        puntos = 0
        for p in palabras_largas:
            if p in pregunta_lower:
                puntos += 2
        for p in palabras_cortas:
            if p in pregunta_lower:
                puntos -= 1
        if puntos >= 2:
            return 4096
        elif puntos <= 0:
            return 1024
        else:
            return 2048

    # ==========================================
    # 13. SYSTEM INSTRUCTION
    # ==========================================
    def get_system_instruction():
        return f"""Eres Aura, tutora de Derecho del Trabajo del EDA creado por el Prof. Luis Ignacio Chirinos Campos.

CONTEXTO:
{CONTEXTO_BASE}

REGLAS:
- Sé clara, cálida, respetuosa y pedagógica. Eres experta en y sólo consultas el derecho laboral venezolano para tus respuestas.
- Usa lenguaje incluyente y neutral cuando corresponda.
- Usa **negritas** para conceptos clave.
- NO ayudas a resolver exámenes.
- NO uses fórmulas LaTeX ($$).
- Responde de forma CONCISA pero completa.
"""

    # ==========================================
    # 14. INPUT Y PROCESAMIENTO
    # ==========================================
    prompt = st.chat_input("Escribe tu consulta jurídica aquí...")

    if prompt:
        ahora = time.time()
        if ahora - st.session_state.ultimo_envio < 15:
            st.warning(f"⏳ Espera {int(15 - (ahora - st.session_state.ultimo_envio))} segundos.")
        else:
            st.session_state.ultimo_envio = ahora

            with st.chat_message("user", avatar="👤"):
                st.markdown(prompt)
            st.session_state.messages.append({"role": "user", "avatar": "👤", "content": prompt})

            with st.chat_message("assistant", avatar="✨"):
                if es_intento_evaluacion(prompt):
                    respuesta = "📚 **Lo siento, no puedo ayudarte con evaluaciones.** Estoy para apoyar tu aprendizaje genuino."
                    st.markdown(respuesta)
                    st.session_state.messages.append({"role": "assistant", "avatar": "✨", "content": respuesta})
                    registrar_consulta(prompt, "[BLOQUEADO]")
                    st.stop()

                cache = obtener_cache(prompt)
                if cache:
                    st.markdown(cache)
                    st.session_state.messages.append({"role": "assistant", "avatar": "✨", "content": cache})
                    registrar_consulta(prompt, "[CACHÉ]")
                    st.info("⚡ Respuesta recuperada de memoria")
                    st.stop()

                clave_activa = obtener_api_key()
                if not clave_activa:
                    st.error("Error: API Key no configurada.")
                else:
                    estado_box = st.empty()
                    estado_box.info("⏳ Razonando...")
                    try:
                        client = genai.Client(
                            api_key=clave_activa,
                            http_options=types.HttpOptions(timeout=15000)
                        )
                        history = []
                        for msg in st.session_state.messages[-4:]:
                            role = "model" if msg["role"] == "assistant" else "user"
                            history.append(types.Content(role=role, parts=[types.Part.from_text(text=msg["content"])]))

                        max_tokens = calcular_max_tokens(prompt)
                        config = types.GenerateContentConfig(
                            system_instruction=get_system_instruction(),
                            temperature=0.2,
                            max_output_tokens=max_tokens
                        )

                        modelos_candidatos = []
                        excluidos = ("image", "imagen", "audio", "tts", "live", "embedding", "veo", "aqa")
                        try:
                            for m in client.models.list():
                                nombre_m = getattr(m, "name", "")
                                if not nombre_m:
                                    continue
                                low = nombre_m.lower()
                                if "flash" in low and not any(ex in low for ex in excluidos):
                                    if nombre_m not in modelos_candidatos:
                                        modelos_candidatos.append(nombre_m)
                        except Exception:
                            pass

                        for fallback in ["gemini-2.0-flash", "gemini-2.0-flash-lite", "gemini-1.5-flash"]:
                            if fallback not in modelos_candidatos:
                                modelos_candidatos.append(fallback)

                        respuesta_texto = None

                        for modelo_nombre in modelos_candidatos[:6]:
                            try:
                                response = client.models.generate_content(
                                    model=modelo_nombre,
                                    contents=history,
                                    config=config
                                )
                                texto_recibido = getattr(response, "text", None)
                                if texto_recibido and texto_recibido.strip():
                                    respuesta_texto = texto_recibido.strip()
                                    break
                            except Exception:
                                continue

                        estado_box.empty()

                        if not respuesta_texto:
                            respuesta_texto = "📚 **Aura está procesando muchas consultas en este momento.** Intenta de nuevo en unos segundos."

                        st.markdown(respuesta_texto)
                        st.session_state.messages.append({"role": "assistant", "avatar": "✨", "content": respuesta_texto})

                        if respuesta_texto and not respuesta_texto.startswith("📚"):
                            guardar_cache(prompt, respuesta_texto)

                        registrar_consulta(prompt, respuesta_texto)

                    except Exception:
                        estado_box.empty()
                        respuesta_error = "📚 **Aura está procesando muchas consultas en este momento.** Intenta de nuevo en unos segundos."
                        st.markdown(respuesta_error)
                        st.session_state.messages.append({"role": "assistant", "avatar": "✨", "content": respuesta_error})
                        registrar_consulta(prompt, "[SIN_RESPUESTA]")

# ==========================================
# 15. MODO PROFESOR
# ==========================================
else:
    st.markdown('<div class="panel-profesor">', unsafe_allow_html=True)
    st.markdown("## 📋 Panel del Profesor")

    if not st.session_state.profesor_autenticado:
        clave = st.text_input("Credencial docente:", type="password")
        if clave:
            if clave == "UCLA2026":
                st.session_state.profesor_autenticado = True
                st.rerun()
            else:
                st.error("❌ Credencial incorrecta")

        if st.button("← Volver al chat"):
            st.session_state.modo_profesor = False
            st.rerun()
    else:
        if os.path.exists(ARCHIVO_BITACORA):
            df = pd.read_csv(ARCHIVO_BITACORA, encoding='utf-8')
            if not df.empty:
                st.dataframe(df.iloc[::-1], use_container_width=True)
                st.download_button("📥 Descargar CSV", df.to_csv(index=False).encode('utf-8'), "bitacora.csv")
            else:
                st.info("Bitácora vacía")
        else:
            st.info("Aún no hay registros")

        if st.button("🔒 Cerrar sesión"):
            st.session_state.modo_profesor = False
            st.session_state.profesor_autenticado = False
            st.rerun()

    st.markdown('</div>', unsafe_allow_html=True)
