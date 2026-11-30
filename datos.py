from pathlib import Path

import pandas as pd

COLUMNAS = [
    "id_venta", "fecha", "ciudad", "canal", "categoria", "producto",
    "cantidad", "precio_unitario", "descuento_pct", "total_neto",
    "estado", "satisfaccion",
]
COLS_TEXTO = ["id_venta", "ciudad", "canal", "categoria", "producto", "estado"]
COLS_NUMERICAS = ["cantidad", "precio_unitario", "descuento_pct", "total_neto", "satisfaccion"]


def cargar_datos(ruta="ventas.csv"):
    ruta = Path(ruta)
    if not ruta.exists():
        raise FileNotFoundError(f"No se encontró {ruta} en la carpeta del proyecto.")

    df = pd.read_csv(ruta)
    df.columns = df.columns.str.strip()

    faltantes = [c for c in COLUMNAS if c not in df.columns]
    if faltantes:
        raise ValueError(f"Faltan columnas en {ruta}: {', '.join(faltantes)}")

    df = df[COLUMNAS].copy()

    for col in COLS_TEXTO:
        df[col] = (
            df[col].astype("string").str.strip()
            .str.replace(r"\s+", " ", regex=True)
            .replace("", pd.NA)
        )

    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce")
    for col in COLS_NUMERICAS:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df