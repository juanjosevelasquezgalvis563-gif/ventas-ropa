import pandas as pd
import streamlit as st

from datos import COLUMNAS, COLS_TEXTO, cargar_datos
from exportacion import registros_json, reporte_html, resumen_json

st.set_page_config(page_title="Análisis de ventas", layout="wide")

st.markdown(
    """
    <style>
    .stApp { background-color: #f6f8fb; }
    [data-testid="stMetric"] {
        background-color: #ffffff;
        border: 1px solid #e2e8f0;
        padding: 14px 16px;
        border-radius: 10px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def leer_datos():
    return cargar_datos("ventas.csv")


try:
    df = leer_datos()
except Exception as e:
    st.error(f"No se pudo cargar ventas.csv: {e}")
    st.stop()

st.title("Análisis de ventas · Tienda de ropa")
st.caption("Proyecto final de Ciencia de Datos")

with st.expander("Limpieza de datos y preguntas de negocio"):
    st.markdown(
        """
        **Limpieza**
        - Se validan las 12 columnas esperadas del archivo.
        - Se quitan espacios sobrantes en los textos y las cadenas vacías pasan a nulo.
        - `fecha` se convierte a fecha y las columnas numéricas a número; lo que no se pueda convertir queda como nulo.

        **Preguntas**
        1. ¿Qué categorías y ciudades generan más ingreso y unidades?
        2. ¿Cómo cambia el total neto por mes y qué efecto tienen los descuentos?
        3. ¿Cómo se relaciona el estado de la orden con la satisfacción?
        """
    )

# Filtros

st.sidebar.header("Filtros")

CLAVES_FILTROS = [
    "f_fecha", "f_ciudad", "f_canal", "f_categoria", "f_estado",
    "f_monto", "f_texto", "f_solo_completadas", "f_con_descuento", "f_sat_baja",
]


def restablecer_filtros():
    for clave in CLAVES_FILTROS:
        st.session_state.pop(clave, None)


fechas_validas = df["fecha"].dropna()
if not fechas_validas.empty:
    fecha_min = fechas_validas.min().date()
    fecha_max = fechas_validas.max().date()
    rango_fecha = st.sidebar.date_input(
        "Fecha", value=(fecha_min, fecha_max),
        min_value=fecha_min, max_value=fecha_max, key="f_fecha",
    )
else:
    rango_fecha = None

ciudades = st.sidebar.multiselect("Ciudad", sorted(df["ciudad"].dropna().unique()), key="f_ciudad")
canales = st.sidebar.multiselect("Canal", sorted(df["canal"].dropna().unique()), key="f_canal")
categorias = st.sidebar.multiselect("Categoría", sorted(df["categoria"].dropna().unique()), key="f_categoria")
estados = st.sidebar.multiselect("Estado", sorted(df["estado"].dropna().unique()), key="f_estado")

monto_valido = df["total_neto"].dropna()
if not monto_valido.empty:
    m_min, m_max = int(monto_valido.min()), int(monto_valido.max())
    rango_monto = st.sidebar.slider(
        "Total neto", min_value=m_min, max_value=m_max,
        value=(m_min, m_max), step=5000, key="f_monto",
    )
else:
    rango_monto = None

texto = st.sidebar.text_input("Buscar", placeholder="Producto, ID, ciudad, canal...", key="f_texto")

st.sidebar.subheader("Reglas condicionales")
solo_completadas = st.sidebar.checkbox("Solo ventas completadas", key="f_solo_completadas")
con_descuento = st.sidebar.checkbox("Con descuento (> 0%)", key="f_con_descuento")
sat_baja = st.sidebar.checkbox("Satisfacción baja (<= 2.5)", key="f_sat_baja")

st.sidebar.button("Restablecer filtros", on_click=restablecer_filtros, use_container_width=True)

# Aplicación de filtros

filtrado = df.copy()

if rango_fecha and isinstance(rango_fecha, (tuple, list)) and len(rango_fecha) == 2:
    f_inicio = pd.Timestamp(rango_fecha[0])
    f_fin = pd.Timestamp(rango_fecha[1]) + pd.Timedelta(days=1) - pd.Timedelta(seconds=1)
    filtrado = filtrado[(filtrado["fecha"] >= f_inicio) & (filtrado["fecha"] <= f_fin)]

if ciudades:
    filtrado = filtrado[filtrado["ciudad"].isin(ciudades)]
if canales:
    filtrado = filtrado[filtrado["canal"].isin(canales)]
if categorias:
    filtrado = filtrado[filtrado["categoria"].isin(categorias)]
if estados:
    filtrado = filtrado[filtrado["estado"].isin(estados)]
if rango_monto:
    filtrado = filtrado[filtrado["total_neto"].between(rango_monto[0], rango_monto[1])]

if texto.strip():
    busqueda = texto.strip()
    mascara = pd.Series(False, index=filtrado.index)
    for col in COLS_TEXTO:
        mascara |= filtrado[col].astype("string").str.contains(busqueda, case=False, na=False, regex=False)
    filtrado = filtrado[mascara]

if solo_completadas:
    filtrado = filtrado[filtrado["estado"] == "Completada"]
if con_descuento:
    filtrado = filtrado[filtrado["descuento_pct"].fillna(0) > 0]
if sat_baja:
    filtrado = filtrado[filtrado["satisfaccion"] <= 2.5]

# Indicadores

total_registros = len(filtrado)
total_unidades = filtrado["cantidad"].sum()
total_ventas = filtrado["total_neto"].sum()
prom_descuento = filtrado["descuento_pct"].mean()
prom_satisfaccion = filtrado["satisfaccion"].mean()

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Registros", f"{total_registros:,}")
k2.metric("Unidades", f"{total_unidades:,.0f}")
k3.metric("Total neto", f"${total_ventas:,.0f}")
k4.metric("Descuento prom.", f"{prom_descuento:.1f}%" if pd.notna(prom_descuento) else "—")
k5.metric("Satisfacción prom.", f"{prom_satisfaccion:.2f} / 5" if pd.notna(prom_satisfaccion) else "—")

st.divider()

if total_registros == 0:
    st.warning("Ningún registro cumple con los filtros. Usa «Restablecer filtros».")
    st.stop()

tab_general, tab_comercial, tab_calidad, tab_export = st.tabs(
    ["Vista general", "Canales, ciudades y estados", "Calidad de datos", "Exportar"]
)

top_cat = filtrado.groupby("categoria")["total_neto"].sum().sort_values(ascending=False)
top_ciudad = filtrado.groupby("ciudad")["total_neto"].sum().sort_values(ascending=False)

with tab_general:
    if not top_cat.empty and not top_ciudad.empty:
        st.info(
            f"Categoría con mayor total neto: {top_cat.index[0]} (${top_cat.iloc[0]:,.0f}). "
            f"Ciudad con mayor facturación: {top_ciudad.index[0]} (${top_ciudad.iloc[0]:,.0f})."
        )

    col_izq, col_der = st.columns(2)

    with col_izq:
        st.subheader("Total neto por categoría")
        if not top_cat.empty:
            st.bar_chart(top_cat.rename("Total neto"), use_container_width=True)

    with col_der:
        st.subheader("Evolución mensual")
        por_mes = (
            filtrado.dropna(subset=["fecha"])
            .assign(mes=lambda d: d["fecha"].dt.to_period("M").astype(str))
            .groupby("mes")["total_neto"].sum()
            .sort_index()
            .rename("Total neto")
        )
        if not por_mes.empty:
            st.line_chart(por_mes, use_container_width=True)
        else:
            st.info("No hay fechas válidas.")

    st.subheader("Registros filtrados")
    tabla = filtrado[COLUMNAS].copy()
    tabla["fecha"] = tabla["fecha"].dt.strftime("%Y-%m-%d")
    st.dataframe(tabla, use_container_width=True, hide_index=True)

with tab_comercial:
    c_a, c_b = st.columns(2)

    with c_a:
        st.subheader("Total neto por ciudad")
        st.bar_chart(top_ciudad.rename("Total neto"), use_container_width=True)

    with c_b:
        st.subheader("Total neto por canal")
        por_canal = filtrado.groupby("canal")["total_neto"].sum().sort_values(ascending=False)
        if not por_canal.empty:
            st.bar_chart(por_canal.rename("Total neto"), use_container_width=True)

    st.subheader("Registros por estado")
    por_estado = filtrado["estado"].dropna().value_counts().rename("Registros")
    if not por_estado.empty:
        st.bar_chart(por_estado, use_container_width=True)

with tab_calidad:
    st.subheader("Resumen estadístico")
    cols_resumen = ["cantidad", "precio_unitario", "descuento_pct", "total_neto", "satisfaccion"]
    resumen_num = filtrado[cols_resumen].describe().T[["count", "mean", "std", "min", "50%", "max"]]
    resumen_num.columns = ["No nulos", "Promedio", "Desv. est.", "Mínimo", "Mediana", "Máximo"]
    st.dataframe(resumen_num.round(2), use_container_width=True)

    st.subheader("Valores faltantes")
    nulos = filtrado[COLUMNAS].isna().sum()
    st.dataframe(
        pd.DataFrame({"Columna": nulos.index, "Valores NA": nulos.values}),
        use_container_width=True, hide_index=True,
    )

with tab_export:
    st.subheader("Exportar la selección actual")
    st.write("Los archivos se generan con los filtros aplicados en la barra lateral.")

    e1, e2, e3, e4 = st.columns(4)
    e1.download_button(
        "Reporte HTML", reporte_html(filtrado).encode("utf-8"),
        file_name="reporte_ventas.html", mime="text/html", use_container_width=True,
    )
    e2.download_button(
        "Resumen JSON", resumen_json(filtrado).encode("utf-8"),
        file_name="resumen_ventas.json", mime="application/json", use_container_width=True,
    )
    e3.download_button(
        "Registros JSON", registros_json(filtrado).encode("utf-8"),
        file_name="registros_ventas.json", mime="application/json", use_container_width=True,
    )
    e4.download_button(
        "Registros CSV", tabla.to_csv(index=False).encode("utf-8-sig"),
        file_name="ventas_filtradas.csv", mime="text/csv", use_container_width=True,
    )