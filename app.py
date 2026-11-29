import streamlit as st
from google import genai
from google.genai import types
from datetime import datetime
import pandas as pd
import os
import time
import json
import hashlib
import random
import re

# ==========================================
# 1. CONFIGURACIÓN INICIAL
# ==========================================
st.set_page_config(page_title="Aura - Tutora Virtual", page_icon="✨", layout="centered")

def obtener_api_key():
    bolsa = st.secrets.get("BOLSA_API_KEYS", [])
    if isinstance(bolsa, (list, tuple)):
        claves_validas = [str(k).strip() for k in bolsa if str(k).strip()]
        if claves_validas:
            return random.choice(claves_validas)
    clave_unica = st.secrets.get("gemini_api_key", None)
    if clave_unica and str(clave_unica).strip():
        return str(clave_unica).strip()
    return None

api_key = obtener_api_key()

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
# 3. CACHÉ DE RESPUESTAS
# ==========================================
CACHE_RESPUESTAS = {}
CACHE_MAX = 200

def obtener_cache(pregunta: str) -> str:
    clave = hashlib.md5(pregunta.lower().encode()).hexdigest()
    return CACHE_RESPUESTAS.get(clave)

def guardar_cache(pregunta: str, respuesta: str):
    clave = hashlib.md5(pregunta.lower().encode()).hexdigest()
    if len(CACHE_RESPUESTAS) >= CACHE_MAX:
        for k in list(CACHE_RESPUESTAS.keys())[:20]:
            del CACHE_RESPUESTAS[k]
    CACHE_RESPUESTAS[clave] = respuesta

# ==========================================
# 4. CARGA Y CONSULTA DEL REPOSITORIO JSON
# ==========================================
def _extraer_fragmentos_json(obj, fragmentos):
    if isinstance(obj, str):
        texto = obj.strip()
        if len(texto) > 20:
            fragmentos.append(texto)
    elif isinstance(obj, dict):
        for v in obj.values():
            _extraer_fragmentos_json(v, fragmentos)
    elif isinstance(obj, list):
        for item in obj:
            _extraer_fragmentos_json(item, fragmentos)

@st.cache_data
def cargar_fragmentos_catedra():
    if not os.path.exists(ARCHIVO_CONOCIMIENTO):
        return []
    try:
        with open(ARCHIVO_CONOCIMIENTO, "r", encoding="utf-8") as f:
            raw = f.read().strip()
        if not raw:
            return []
        try:
            data = json.loads(raw)
            fragmentos = []
            _extraer_fragmentos_json(data, fragmentos)
            return fragmentos if fragmentos else [raw[:4000]]
        except json.JSONDecodeError:
            return [raw[:4000]]
    except Exception:
        return []

FRAGMENTOS_JSON = cargar_fragmentos_catedra()

def obtener_contexto_relevante(pregunta: str, max_chars: int = 2600) -> str:
    if not FRAGMENTOS_JSON:
        return ""
    palabras = [p for p in re.findall(r"[a-záéíóúñ]{4,}", pregunta.lower())]
    if not palabras:
        return "\n\n".join(FRAGMENTOS_JSON[:3])[:max_chars]
    
    puntuados = []
    for frag in FRAGMENTOS_JSON:
        frag_low = frag.lower()
        score = sum(1 for p in palabras if p in frag_low)
        puntuados.append((score, frag))
    
    puntuados.sort(key=lambda x: x[0], reverse=True)
    seleccionados = [frag for score, frag in puntuados if score > 0][:5]
    if not seleccionados:
        seleccionados = FRAGMENTOS_JSON[:3]
    
    acumulado = []
    total = 0
    for frag in seleccionados:
        if total + len(frag) <= max_chars:
            acumulado.append(frag)
            total += len(frag)
        else:
            restante = max_chars - total
            if restante > 120:
                acumulado.append(frag[:restante] + "...")
            break
    return "\n\n".join(acumulado)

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
    # Mostrar mensajes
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
        palabras_cortas = ["qué es", "defina", "brevemente", "dos líneas"]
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
    def get_system_instruction(contexto_relevante: str):
        base_ctx = contexto_relevante if contexto_relevante else "Apóyate en la normativa y doctrina laboral vigente, especialmente la LOTTT."
        return f"""Eres Aura, tutora de Derecho del Trabajo del EDA creado por el Prof. Luis Ignacio Chirinos Campos.

MATERIAL DE REFERENCIA DEL REPOSITORIO:
{base_ctx}

REGLAS:
- Sé clara, cálida y pedagógica.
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
                    st.rerun()
                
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
                        
                        contexto_pregunta = obtener_contexto_relevante(prompt)
                        max_tokens = calcular_max_tokens(prompt)
                        config = types.GenerateContentConfig(
                            system_instruction=get_system_instruction(contexto_pregunta),
                            temperature=0.2,
                            max_output_tokens=max_tokens
                        )
                        
                        modelos_candidatos = []
                        try:
                            for m in client.models.list():
                                nombre_m = getattr(m, "name", "")
                                if nombre_m and "flash" in nombre_m.lower():
                                    modelos_candidatos.append(nombre_m)
                        except Exception:
                            pass
                        
                        if not modelos_candidatos:
                            modelos_candidatos = ["gemini-3.8-flash", "gemini-2.0-flash"]
                        
                        respuesta_texto = None
                        
                        for modelo_nombre in modelos_candidatos[:3]:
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
