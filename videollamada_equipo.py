import streamlit as st


def render_sala_videollamada_equipo():
    with st.expander("📹 Sala Interna de Videollamada de Equipo", expanded=True):
        st.caption("Crea una videollamada con tu equipo de trabajo exclusivo de nuestra app.")
        col_cod, col_usr = st.columns([2.2, 1.8])
        with col_cod:
            nuevo_cod = st.text_input(
                "Código de sala interna del equipo",
                value=st.session_state.get("codigo_sala_equipo", "PP-EQUIPO-INTERNO"),
                key="mod_input_cod_sala_equipo",
            )
            st.session_state.codigo_sala_equipo = nuevo_cod.strip() or "PP-EQUIPO-INTERNO"
        with col_usr:
            nombre_sala = st.session_state.usuario_activo.get("nombre", "Integrante")
            st.text_input("Participante conectado", value=nombre_sala, disabled=True)

        sala_slug = "".join(
            ch if ch.isalnum() or ch in ("-", "_") else "-"
            for ch in st.session_state.codigo_sala_equipo
        )
        room_url = f"https://devilgodofthunder-cmd.github.io/perfectpoint-videollamadas/?sala={sala_slug}"
        st.link_button("🚀 Abrir Videollamada de Equipo", room_url, use_container_width=True)