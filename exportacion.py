import json
from datetime import datetime
from html import escape
from pathlib import Path

import pandas as pd

from datos import cargar_datos


def _num(valor, decimales=2):
    return None if pd.isna(valor) else round(float(valor), decimales)


def _por_mes(df):
    d = df.dropna(subset=["fecha"])
    return d.groupby(d["fecha"].dt.to_period("M").astype(str))["total_neto"].sum().sort_index()


def _suma_por(df, col):
    return df.groupby(col)["total_neto"].sum().sort_values(ascending=False)


def construir_resumen(df):
    return {
        "generado": datetime.now().isoformat(timespec="seconds"),
        "registros": int(len(df)),
        "unidades": int(df["cantidad"].sum()),
        "total_neto": _num(df["total_neto"].sum(), 0),
        "descuento_promedio": _num(df["descuento_pct"].mean()),
        "satisfaccion_promedio": _num(df["satisfaccion"].mean()),
        "total_por_categoria": {k: _num(v, 0) for k, v in _suma_por(df, "categoria").items()},
        "total_por_ciudad": {k: _num(v, 0) for k, v in _suma_por(df, "ciudad").items()},
        "total_por_canal": {k: _num(v, 0) for k, v in _suma_por(df, "canal").items()},
        "total_por_mes": {k: _num(v, 0) for k, v in _por_mes(df).items()},
        "registros_por_estado": {k: int(v) for k, v in df["estado"].value_counts().items()},
    }


def resumen_json(df):
    return json.dumps(construir_resumen(df), ensure_ascii=False, indent=2)


def registros_json(df):
    return df.to_json(orient="records", force_ascii=False, date_format="iso", indent=2)


def _tabla(serie, titulo, moneda=True):
    maximo = max(float(serie.max()), 1) if len(serie) else 1
    filas = ""
    for clave, valor in serie.items():
        texto = f"${valor:,.0f}" if moneda else f"{valor:,.0f}"
        ancho = max(float(valor), 0) / maximo * 100
        filas += (
            f"<tr><td>{escape(str(clave))}</td><td class='n'>{texto}</td>"
            f"<td class='g'><div style='width:{ancho:.1f}%'></div></td></tr>"
        )
    return f"<section><h2>{escape(titulo)}</h2><table>{filas}</table></section>"


CSS = """
body{font-family:system-ui,Arial,sans-serif;background:#f6f8fb;color:#1e293b;margin:0;padding:24px}
main{max-width:980px;margin:auto}
h1{margin-bottom:4px} .sub{color:#64748b;margin-top:0}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:20px 0}
.kpi{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:12px 14px}
.kpi span{display:block;color:#64748b;font-size:.85rem}.kpi b{font-size:1.3rem}
section{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:8px 16px 14px;margin-bottom:16px;overflow-x:auto}
table{width:100%;border-collapse:collapse}td{padding:5px 6px;border-bottom:1px solid #f1f5f9}
td.n{text-align:right;white-space:nowrap}td.g{width:40%}
td.g div{background:#3b82f6;height:10px;border-radius:3px}
footer{color:#64748b;font-size:.8rem;margin-top:20px}
@media (prefers-color-scheme:dark){
body{background:#0f172a;color:#e2e8f0}.kpi,section{background:#1e293b;border-color:#334155}
td{border-color:#334155}.sub,.kpi span,footer{color:#94a3b8}}
"""


def reporte_html(df):
    r = construir_resumen(df)
    desc = f"{r['descuento_promedio']:.1f}%" if r["descuento_promedio"] is not None else "-"
    sat = f"{r['satisfaccion_promedio']:.2f} / 5" if r["satisfaccion_promedio"] is not None else "-"
    kpis = [
        ("Registros", f"{r['registros']:,}"),
        ("Unidades", f"{r['unidades']:,}"),
        ("Total neto", f"${r['total_neto']:,.0f}"),
        ("Descuento prom.", desc),
        ("Satisfacción prom.", sat),
    ]
    kpis_html = "".join(f"<div class='kpi'><span>{k}</span><b>{v}</b></div>" for k, v in kpis)
    cuerpo = (
        _tabla(_suma_por(df, "categoria"), "Total neto por categoría")
        + _tabla(_suma_por(df, "ciudad"), "Total neto por ciudad")
        + _tabla(_suma_por(df, "canal"), "Total neto por canal")
        + _tabla(_por_mes(df), "Total neto por mes")
        + _tabla(df["estado"].value_counts(), "Registros por estado", moneda=False)
    )
    return (
        "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
        "<meta name='viewport' content='width=device-width, initial-scale=1'>"
        f"<title>Análisis de ventas</title><style>{CSS}</style></head><body><main>"
        "<h1>Análisis de ventas</h1><p class='sub'>Tienda de ropa</p>"
        f"<div class='kpis'>{kpis_html}</div>{cuerpo}"
        f"<footer>Generado el {r['generado'].replace('T', ' ')}</footer></main></body></html>"
    )


def exportar(df, carpeta="docs"):
    carpeta = Path(carpeta)
    carpeta.mkdir(exist_ok=True)
    (carpeta / "index.html").write_text(reporte_html(df), encoding="utf-8")
    (carpeta / "resumen.json").write_text(resumen_json(df), encoding="utf-8")
    (carpeta / "registros.json").write_text(registros_json(df), encoding="utf-8")
    return carpeta


if __name__ == "__main__":
    salida = exportar(cargar_datos())
    print(f"Archivos generados en {salida}/")