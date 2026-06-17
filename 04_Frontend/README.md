# 04_Frontend — Panel de Control MLOps (TFM)

Frontend del panel para monitorizar modelos de IA. SPA en **React + Vite + TypeScript**,
estilada con **Tailwind CSS**, gráficas con **Recharts** e iconos **Lucide**. Diseño
minimalista B2B inspirado en Snowflake y Google Analytics 4.

Hoy funciona con **datos simulados (mock)**, pero está preparado para conectarse a una API
real con un cambio mínimo (capa de servicios aislada + variables de entorno). Pensado para
migrarse a **GCP** fácilmente.

## Vistas

1. **Dashboard** — grid de modelos (tarjeta reutilizable con estado semafórico, sparkline y
   acciones: añadir datos, copiar endpoint, exportar) + botón "Añadir Nuevo Modelo".
2. **Añadir Modelo** — Opción A (entrenar en la nube, CSV + tooltip Vertex AI) y Opción B
   (modelo preentrenado, drag & drop). Simula el despliegue con barra de progreso (~2 s),
   muestra un toast de éxito y **añade dinámicamente** la nueva tarjeta al Dashboard.
3. **Detalle del Modelo** — KPIs (Accuracy, Total de Predicciones y **Salud del Dato**),
   gráfica de **Data Drift** (área temporal) e **Importancia de Variables** (barras
   horizontales / feature importance).

## Estructura

```
src/
├── components/
│   ├── layout/   Sidebar (colapsable), Layout
│   ├── ui/       Card, Button, Modal, Tooltip, StatusBadge, KpiCard, Toast
│   └── charts/   Sparkline, DriftChart, FeatureImportanceChart
├── features/models/  ModelCard, AddDataModal, ExportModal
├── pages/        Dashboard, AddModel, ModelDetail, Settings
├── context/      ModelsContext (estado global), ToastContext
├── services/     modelsService.ts  ← capa aislada mock → API
├── data/         mockModels.ts
├── types/        model.ts
└── config.ts     lee VITE_API_BASE_URL / VITE_USE_MOCK
```

## Desarrollo local

```bash
cd 04_Frontend
npm install
npm run dev        # http://localhost:5173
```

## Producción local con Docker

Desde la raíz del repo (servicio `frontend` del compose):

```bash
docker compose up --build frontend      # http://localhost:8080
```

O de forma autónoma:

```bash
cd 04_Frontend
docker build -t mlops-frontend .
docker run --rm -p 8080:80 mlops-frontend
```

Nginx incluye `try_files $uri /index.html` para que el enrutado SPA funcione al recargar
en rutas como `/model/credit-risk`.

## Migración a API real (futuro)

1. En `.env`: `VITE_USE_MOCK=false` y `VITE_API_BASE_URL=https://...`.
2. Sustituir el cuerpo de las funciones de `src/services/modelsService.ts` por llamadas
   `fetch`. Los componentes no cambian.
```
