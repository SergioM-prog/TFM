"""
Demo Streamlit — Detector de Impago de Crédito
Ciclo completo: carga CSV raw -> transform -> inferencia -> resultados
"""
import io
import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import streamlit as st

warnings.filterwarnings("ignore")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT      = Path(__file__).parent.parent
ARTIFACTS = ROOT / "impagos" / "artefactos_mlops"
DATA_PKG  = ROOT / "data" / "ingestion" / "transformers"

sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# Carga de artefactos (cacheados — solo se leen una vez por sesión)
# ---------------------------------------------------------------------------

@st.cache_resource(show_spinner="Cargando modelo...")
def load_artifacts():
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        model       = joblib.load(ARTIFACTS / "modelo_lgbm.pkl")
        preprocessor = joblib.load(ARTIFACTS / "preprocessor_lgbm.pkl")
    thresholds = json.loads((ARTIFACTS / "umbrales_optimos.json").read_text())
    return model, preprocessor, thresholds


# ---------------------------------------------------------------------------
# Configuración de página
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Detector de Impago — TFM MLOps",
    page_icon="💳",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.title("💳 Detector de Impago")
    st.caption("TFM MLOps · GCP + Vertex AI")
    st.divider()

    try:
        model, preprocessor, thresholds = load_artifacts()
        threshold = thresholds["lgbm"]

        st.success("Modelo cargado", icon="✅")
        st.markdown("**Modelo activo**")
        st.markdown(f"- Tipo: `LGBMClassifier`")
        st.markdown(f"- Umbral óptimo: `{threshold:.4f}`")
        st.markdown(f"- Features: `{sum(len(cols) for _, _, cols in preprocessor.transformers_)}`")

        st.divider()
        st.markdown("**Ajuste de umbral**")
        custom_threshold = st.slider(
            "Umbral de clasificación",
            min_value=0.05,
            max_value=0.95,
            value=float(threshold),
            step=0.01,
            help="Probabilidad mínima para clasificar como 'Impago'. "
                 "Bajar el umbral → más sensibilidad (más falsos positivos). "
                 "Subir → más precisión (más falsos negativos).",
        )
    except Exception as e:
        st.error(f"Error al cargar artefactos: {e}")
        st.stop()

    st.divider()
    st.markdown("**Formato CSV esperado**")
    st.markdown("Separador `;` · Encoding `UTF-8` · Mismo formato que `df_completo_cr.csv`")

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
st.title("Detección de Impago de Crédito")
st.markdown(
    "Sube un fichero CSV con datos de solicitudes de crédito. "
    "La app aplica las transformaciones del pipeline y predice la probabilidad de impago."
)

# ── Tabs ────────────────────────────────────────────────────────────────────
tab_upload, tab_results, tab_analysis = st.tabs([
    "📂 Carga de datos",
    "📊 Predicciones",
    "🔍 Análisis",
])

# ===========================================================================
# TAB 1: CARGA
# ===========================================================================
with tab_upload:
    uploaded = st.file_uploader(
        "Sube el fichero CSV de solicitudes de crédito",
        type=["csv"],
        help="Formato: separador ';', encoding UTF-8 o UTF-8-BOM",
    )

    if uploaded is None:
        st.info("Sube un fichero CSV para comenzar.", icon="ℹ️")

        # Mostrar muestra del formato esperado
        with st.expander("Ver columnas esperadas"):
            from data.ingestion.extractors.extract_credit import COLUMNS
            st.markdown("El CSV debe contener **al menos** estas columnas (pueden estar en cualquier orden):")
            cols_df = pd.DataFrame({"Columna": COLUMNS})
            st.dataframe(cols_df, use_container_width=True, hide_index=True)
    else:
        # ── Leer CSV raw ────────────────────────────────────────────────────
        try:
            raw_bytes = uploaded.read()
            raw_df = pd.read_csv(
                io.BytesIO(raw_bytes),
                sep=";",
                dtype=str,
                keep_default_na=False,
                encoding="utf-8-sig",
            )
            st.session_state["raw_df"] = raw_df
            st.success(f"Fichero cargado: **{len(raw_df):,} filas** · {len(raw_df.columns)} columnas", icon="✅")

            with st.expander("Vista previa de datos crudos (primeras 5 filas)"):
                st.dataframe(raw_df.head(), use_container_width=True)

        except Exception as e:
            st.error(f"Error al leer el CSV: {e}")
            st.stop()

        # ── Transformación ──────────────────────────────────────────────────
        st.markdown("### Transformación")
        with st.spinner("Aplicando transformaciones del pipeline..."):
            try:
                from data.ingestion.transformers.transform_credit import transform_credit
                transformed_df = transform_credit(raw_df)
                st.session_state["transformed_df"] = transformed_df
                st.success(
                    f"Transformación completada: **{len(transformed_df):,} filas** "
                    f"· {len(transformed_df.columns)} features",
                    icon="✅",
                )
                dropped = len(raw_df) - len(transformed_df)
                if dropped > 0:
                    st.info(
                        f"{dropped:,} filas eliminadas (estado de préstamo no etiquetado, "
                        "ej. 'Recién emitido').",
                        icon="ℹ️",
                    )

                with st.expander("Vista previa de datos transformados (primeras 5 filas)"):
                    st.dataframe(transformed_df.head(), use_container_width=True)

            except Exception as e:
                st.error(f"Error en la transformación: {e}")
                st.stop()

        # ── Botón inferencia ────────────────────────────────────────────────
        st.divider()
        if st.button("🚀 Ejecutar inferencia", type="primary", use_container_width=True):
            st.session_state["run_inference"] = True
            st.rerun()

# ===========================================================================
# TAB 2: PREDICCIONES
# ===========================================================================
with tab_results:
    if "transformed_df" not in st.session_state or not st.session_state.get("run_inference"):
        st.info("Carga un fichero CSV y ejecuta la inferencia en la pestaña 'Carga de datos'.", icon="ℹ️")
    else:
        transformed_df = st.session_state["transformed_df"]

        with st.spinner("Procesando predicciones..."):
            try:
                # Features que espera el preprocessor
                num_cols = [col for _, _, cols in preprocessor.transformers_ if _ == "num" for col in cols]
                cat_cols = [col for _, _, cols in preprocessor.transformers_ if _ == "cat" for col in cols]
                # Extraer num_cols y cat_cols correctamente
                num_cols, cat_cols = [], []
                for name, trans, cols in preprocessor.transformers_:
                    if name == "num":
                        num_cols = list(cols)
                    elif name == "cat":
                        cat_cols = list(cols)

                all_features = num_cols + cat_cols
                target_col   = "es_default"

                # Columnas disponibles para inferencia (sin la target si existe)
                infer_df = transformed_df.drop(columns=[target_col], errors="ignore")

                # Verificar que tenemos todas las features
                missing = [c for c in all_features if c not in infer_df.columns]
                if missing:
                    st.error(f"Faltan estas columnas tras la transformación: {missing}")
                    st.stop()

                X = infer_df[all_features].copy()
                # Los ratios calculados pueden generar inf cuando el divisor es 0;
                # el SimpleImputer del preprocessor maneja NaN pero no inf.
                X[num_cols] = X[num_cols].replace([np.inf, -np.inf], np.nan)
                X_preprocessed = preprocessor.transform(X)
                probas = model.predict_proba(X_preprocessed)[:, 1]
                preds  = (probas >= custom_threshold).astype(int)

                # Construir resultado
                results_df = infer_df[["puntuacion_crediticia_media", "importe_solicitado",
                                        "ingresos_anuales", "grado_riesgo", "finalidad_prestamo"]].copy()
                results_df["probabilidad_impago"] = probas.round(4)
                results_df["prediccion"]          = np.where(preds == 1, "⚠️ Impago", "✅ Al corriente")
                results_df["riesgo"]              = pd.cut(
                    probas,
                    bins=[0, 0.15, 0.35, 0.60, 1.0],
                    labels=["Bajo", "Medio", "Alto", "Muy alto"],
                )

                # Si hay etiquetas reales, calcular métricas
                has_labels = target_col in transformed_df.columns and transformed_df[target_col].notna().any()
                if has_labels:
                    y_true = transformed_df[target_col].astype(float)
                    results_df["real"] = np.where(y_true == 1, "Impago", "Al corriente")

                st.session_state["results_df"] = results_df
                st.session_state["probas"]      = probas
                st.session_state["preds"]        = preds
                st.session_state["has_labels"]   = has_labels

            except Exception as e:
                st.error(f"Error durante la inferencia: {e}")
                import traceback
                st.code(traceback.format_exc())
                st.stop()

        results_df = st.session_state["results_df"]
        probas      = st.session_state["probas"]
        preds       = st.session_state["preds"]
        has_labels  = st.session_state["has_labels"]

        # ── KPIs ────────────────────────────────────────────────────────────
        total      = len(results_df)
        n_impago   = int(preds.sum())
        n_ok       = total - n_impago
        pct_impago = n_impago / total * 100

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total evaluados", f"{total:,}")
        col2.metric("Predichos: Al corriente", f"{n_ok:,}", f"{100-pct_impago:.1f}%")
        col3.metric("Predichos: Impago", f"{n_impago:,}", f"{pct_impago:.1f}%", delta_color="inverse")
        col4.metric("Umbral aplicado", f"{custom_threshold:.3f}")

        # ── Métricas reales si hay labels ────────────────────────────────────
        if has_labels:
            from sklearn.metrics import roc_auc_score, classification_report
            y_true = st.session_state["transformed_df"]["es_default"].astype(float)
            auc = roc_auc_score(y_true, probas)
            st.success(f"ROC-AUC sobre este conjunto: **{auc:.4f}**", icon="📈")

        st.divider()

        # ── Tabla de resultados ─────────────────────────────────────────────
        st.markdown("### Resultados por solicitud")
        st.dataframe(
            results_df.sort_values("probabilidad_impago", ascending=False),
            use_container_width=True,
            height=400,
        )

        # ── Descarga ────────────────────────────────────────────────────────
        csv_out = results_df.to_csv(index=False, sep=";").encode("utf-8")
        st.download_button(
            label="⬇️ Descargar predicciones (CSV)",
            data=csv_out,
            file_name="predicciones_impago.csv",
            mime="text/csv",
        )

# ===========================================================================
# TAB 3: ANÁLISIS
# ===========================================================================
with tab_analysis:
    if "results_df" not in st.session_state:
        st.info("Ejecuta primero la inferencia.", icon="ℹ️")
    else:
        results_df = st.session_state["results_df"]
        probas      = st.session_state["probas"]

        col_left, col_right = st.columns(2)

        with col_left:
            st.markdown("#### Distribución de probabilidad de impago")
            hist_data = pd.DataFrame({"probabilidad": probas})
            st.bar_chart(
                hist_data["probabilidad"].value_counts(bins=20, sort=False).sort_index(),
                use_container_width=True,
            )
            st.caption("Frecuencia de cada rango de probabilidad predicha")

        with col_right:
            st.markdown("#### Distribución por nivel de riesgo")
            riesgo_counts = results_df["riesgo"].value_counts()
            st.bar_chart(riesgo_counts, use_container_width=True)

        st.divider()

        # ── Importancia de features ──────────────────────────────────────────
        st.markdown("#### Importancia de features (modelo)")
        try:
            feat_names = preprocessor.get_feature_names_out()
            importances = model.feature_importances_
            fi_df = (
                pd.DataFrame({"feature": feat_names, "importance": importances})
                .sort_values("importance", ascending=False)
                .head(20)
            )
            # Limpiar prefijos num__ / cat__
            fi_df["feature"] = fi_df["feature"].str.replace(r"^(num|cat)__", "", regex=True)
            st.bar_chart(fi_df.set_index("feature")["importance"], use_container_width=True)
        except Exception as e:
            st.warning(f"No se pudo mostrar importancia de features: {e}")

        st.divider()

        # ── Estadísticas por nivel de riesgo ────────────────────────────────
        st.markdown("#### Estadísticas por nivel de riesgo")
        risk_stats = results_df.groupby("riesgo", observed=True).agg(
            n_solicitudes=("probabilidad_impago", "count"),
            prob_media=("probabilidad_impago", "mean"),
            importe_medio=("importe_solicitado", "mean"),
        ).reset_index()
        st.dataframe(risk_stats, use_container_width=True, hide_index=True)
