import calendar
import streamlit as st
import pandas as pd

from datetime import datetime, date
from zoneinfo import ZoneInfo

from database import (
    obtener_operadores_operacion,
    guardar_operador_operacion,
    actualizar_operador_operacion,
    obtener_asistencia_operadores,
    registrar_asistencia_operadores,
    eliminar_asistencia_operador
)


MESES = [
    "Enero", "Febrero", "Marzo", "Abril",
    "Mayo", "Junio", "Julio", "Agosto",
    "Septiembre", "Octubre", "Noviembre", "Diciembre"
]


def fecha_colombia():
    return datetime.now(ZoneInfo("America/Bogota")).date()


def es_administrador():
    return st.session_state.get("rol") in ["admin", "socio"]


# =========================================================
# REGISTRO DIARIO
# =========================================================

@st.dialog("Registro de jornada")
def modal_registro_jornada():
    hoy = fecha_colombia()

    st.subheader("☀️ ¡Buenos días!")
    st.caption(hoy.strftime("%d/%m/%Y"))

    st.write("¿Quiénes estarán a cargo de la operación hoy?")

    operadores = obtener_operadores_operacion()

    if not operadores:
        st.warning("No hay operadores activos registrados.")
        return

    nombres = {
        op["id"]: op["nombre"]
        for op in operadores
    }

    seleccionados = st.multiselect(
        "Operadores",
        options=list(nombres),
        format_func=lambda op_id: nombres[op_id]
    )

    if st.button(
        "Confirmar jornada",
        type="primary",
        use_container_width=True
    ):
        if not seleccionados:
            st.warning("Selecciona al menos un operador.")
            return

        try:
            registrar_asistencia_operadores(
                seleccionados,
                hoy
            )

            st.rerun()

        except Exception as error:
            st.error("No se pudo registrar la jornada.")
            st.exception(error)


def verificar_jornada():
    if st.session_state.get("rol") != "operador":
        return

    hoy = fecha_colombia()

    try:
        asistencia = obtener_asistencia_operadores(hoy, hoy)

        if not asistencia:
            modal_registro_jornada()

    except Exception:
        st.error("No se pudo consultar la asistencia diaria.")


# =========================================================
# ADMINISTRACIÓN DE OPERADORES
# =========================================================

def administrar_operadores():

    if not es_administrador():
        return

    with st.expander("⚙️ Administrar operadores"):

        with st.form("form_nuevo_operador"):
            nombre = st.text_input("Nombre del operador")

            agregar = st.form_submit_button(
                "Agregar operador",
                use_container_width=True
            )

        if agregar:
            try:
                guardar_operador_operacion(nombre)
                st.rerun()

            except Exception as error:
                st.error(str(error))

        operadores = obtener_operadores_operacion(False)

        if not operadores:
            st.info("No hay operadores registrados.")
            return

        datos = {
            op["id"]: op
            for op in operadores
        }

        seleccionado = st.selectbox(
            "Seleccionar operador",
            options=list(datos),
            format_func=lambda op_id: datos[op_id]["nombre"]
        )

        operador = datos[seleccionado]

        with st.form(f"editar_operador_{seleccionado}"):

            nuevo_nombre = st.text_input(
                "Nombre",
                value=operador["nombre"]
            )

            activo = st.checkbox(
                "Operador activo",
                value=operador["activo"]
            )

            guardar = st.form_submit_button(
                "Guardar cambios",
                use_container_width=True
            )

        if guardar:
            try:
                actualizar_operador_operacion(
                    seleccionado,
                    nuevo_nombre,
                    activo
                )

                st.rerun()

            except Exception as error:
                st.error(str(error))


# =========================================================
# CALENDARIO Y CONSOLIDADO
# =========================================================

def mostrar_asistencia_operadores():

    st.subheader("📅 Asistencia de operadores")

    administrar_operadores()

    hoy = fecha_colombia()

    col1, col2, col3 = st.columns(3)

    with col1:
        anio = st.number_input(
            "Año",
            min_value=2020,
            max_value=2100,
            value=hoy.year,
            step=1
        )

    with col2:
        mes = st.selectbox(
            "Mes",
            options=list(range(1, 13)),
            index=hoy.month - 1,
            format_func=lambda m: MESES[m - 1]
        )

    with col3:
        quincena = st.selectbox(
            "Periodo",
            [
                "Mes completo",
                "Primera quincena",
                "Segunda quincena"
            ]
        )

    ultimo_dia = calendar.monthrange(anio, mes)[1]

    if quincena == "Primera quincena":
        inicio = date(anio, mes, 1)
        fin = date(anio, mes, 15)

    elif quincena == "Segunda quincena":
        inicio = date(anio, mes, 16)
        fin = date(anio, mes, ultimo_dia)

    else:
        inicio = date(anio, mes, 1)
        fin = date(anio, mes, ultimo_dia)

    operadores = obtener_operadores_operacion(False)

    nombres = {
        op["id"]: op["nombre"]
        for op in operadores
    }

    registros = obtener_asistencia_operadores(inicio, fin)

    filtro = st.selectbox(
        "Filtrar por operador",
        options=[None] + list(nombres),
        format_func=lambda op_id: (
            "Todos los operadores"
            if op_id is None
            else nombres[op_id]
        )
    )

    if filtro is not None:
        registros = [
            r for r in registros
            if r["operador_id"] == filtro
        ]

    asistencia_por_fecha = {}

    for registro in registros:
        fecha = registro["fecha"]

        asistencia_por_fecha.setdefault(
            fecha, []
        ).append(registro)

    st.markdown(f"### {MESES[mes - 1]} {anio}")

    # Encabezados del calendario
    columnas = st.columns(7)

    for columna, nombre in zip(
        columnas,
        ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
    ):
        columna.markdown(f"**{nombre}**")

    # Días del calendario
    semanas = calendar.monthcalendar(anio, mes)

    for semana in semanas:

        columnas = st.columns(7)

        for columna, dia in zip(columnas, semana):

            if dia == 0:
                continue

            fecha_dia = date(anio, mes, dia)

            with columna:

                with st.container(border=True):

                    st.markdown(f"**{dia}**")

                    if inicio <= fecha_dia <= fin:

                        asistentes = asistencia_por_fecha.get(
                            fecha_dia.isoformat(), []
                        )

                        for asistente in asistentes:

                            nombre = nombres.get(
                                asistente["operador_id"],
                                "Operador"
                            )

                            st.caption(f"🟢 {nombre}")

                        if not asistentes:
                            st.caption("—")

                    else:
                        st.caption("Fuera del periodo")

    # =====================================================
    # REGISTRAR ASISTENCIA ADICIONAL
    # =====================================================

    st.divider()

    with st.expander("➕ Registrar asistencia adicional"):

        fecha_registro = st.date_input(
            "Fecha de asistencia",
            value=hoy,
            max_value=hoy,
            min_value=(
                date(2020, 1, 1)
                if es_administrador()
                else hoy
            ),
            key="fecha_asistencia_adicional"
        )

        activos = {
            op["id"]: op["nombre"]
            for op in operadores
            if op["activo"]
        }

        seleccionados = st.multiselect(
            "Operadores que trabajaron",
            options=list(activos),
            format_func=lambda op_id: activos[op_id],
            key="operadores_asistencia_adicional"
        )

        if st.button(
            "Guardar asistencia",
            use_container_width=True
        ):

            if not seleccionados:
                st.warning("Selecciona un operador.")

            else:
                try:
                    registrar_asistencia_operadores(
                        seleccionados,
                        fecha_registro
                    )

                    st.rerun()

                except Exception as error:
                    st.error(str(error))

    # =====================================================
    # CONSOLIDADO DEL PERIODO
    # =====================================================

    st.divider()
    st.markdown("### Consolidado de asistencia")

    resumen = []

    for operador in operadores:

        op_id = operador["id"]

        if filtro is not None and op_id != filtro:
            continue

        fechas_trabajadas = sorted({
            r["fecha"]
            for r in registros
            if r["operador_id"] == op_id
        })

        if not operador["activo"] and not fechas_trabajadas:
            continue

        resumen.append({
            "Operador": operador["nombre"],
            "Días trabajados": len(fechas_trabajadas),
            "Fechas": ", ".join(
                date.fromisoformat(f).strftime("%d/%m")
                for f in fechas_trabajadas
            )
        })

    if resumen:

        df = pd.DataFrame(resumen)

        st.metric(
            "Total de jornadas registradas",
            int(df["Días trabajados"].sum())
        )

        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No hay operadores para mostrar.")

    # =====================================================
    # CORRECCIÓN DE ASISTENCIAS
    # =====================================================

    if es_administrador() and registros:

        with st.expander("✏️ Corregir asistencia"):

            datos_registros = {
                r["id"]: r
                for r in registros
            }

            registro_id = st.selectbox(
                "Seleccionar registro",
                options=list(datos_registros),
                format_func=lambda rid: (
                    datos_registros[rid]["fecha"]
                    + " - "
                    + nombres.get(
                        datos_registros[rid]["operador_id"],
                        "Operador"
                    )
                )
            )

            confirmar = st.checkbox(
                "Confirmo que deseo eliminar esta asistencia"
            )

            if st.button(
                "Eliminar asistencia",
                disabled=not confirmar
            ):
                try:
                    eliminar_asistencia_operador(registro_id)
                    st.rerun()

                except Exception as error:
                    st.error(str(error))