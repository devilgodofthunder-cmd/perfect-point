import streamlit as st


def render_sala_videollamada_equipo():
    with st.expander("📹 Sala Interna de Videollamada de Equipo", expanded=True):
        st.caption(
            "Módulo independiente listo para conectarse a tu app o repositorio de videollamadas. "
            "Mientras enlazas tu servidor propio, abre la sala en ventana/pestaña nueva para evitar límites de demostración embebida."
        )
        col_cod, col_usr = st.columns([2.2, 1.8])
        with col_cod:
            nuevo_cod = st.text_input(
                "Código de sala interna del equipo",
                value=st.session_state.codigo_sala_equipo,
                key="mod_input_cod_sala_equipo",
            )
            st.session_state.codigo_sala_equipo = nuevo_cod.strip() or "PP-EQUIPO-INTERNO"
        with col_usr:
            nombre_sala = st.session_state.usuario_activo.get("nombre", "Integrante")
            st.text_input("Participante conectado", value=nombre_sala, disabled=True)

        sala_slug = "".join(ch if ch.isalnum() or ch in ("-", "_") else "-" for ch in st.session_state.codigo_sala_equipo)
        room_url = f"https://meet.jit.si/PerfectPoint-{sala_slug}"
        st.link_button("🚀 Abrir Sala Completa en Nueva Pestaña", room_url, use_container_width=True)