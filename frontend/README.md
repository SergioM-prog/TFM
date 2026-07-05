# frontend/ — Panel de Control MLOps (TFM)

Frontend del panel para operar los modelos. SPA en **React + Vite + TypeScript**,
estilada con **Tailwind CSS**, gráficas con **Recharts** e iconos **Lucide**.
Diseño minimalista B2B inspirado en Snowflake y Google Analytics 4.

Se autentica con **Firebase Auth** (email/contraseña y Google) y consume la
**API unificada** (FastAPI en Cloud Run) adjuntando el ID token en cada llamada.
Existe un modo **mock** para desarrollo aislado sin backend (`VITE_USE_MOCK`).

## Configuración en runtime

La imagen es agnóstica del entorno: al arrancar, `docker-entrypoint.sh` regenera
`env-config.js` a partir de variables de entorno (`API_BASE_URL`,
`FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`), que Cloud Run
inyecta. Así la misma imagen apunta a cualquier API/proyecto sin recompilar. El
build de producción se compila con `VITE_USE_MOCK=false` para no incluir el mock.

## Estructura

```
src/
├── components/
│   ├── layout/   Sidebar, Layout, ProtectedRoute (gatea por sesión Firebase)
│   ├── ui/       Card, Button, Modal, Tooltip, StatusBadge, KpiCard, Toast
│   └── charts/   Sparkline, DriftChart, FeatureImportanceChart
├── context/      AuthContext (Firebase), ToastContext
├── lib/          firebase.ts (init + login), api.ts (apiFetch con Bearer JWT)
├── pages/        LoginPage, Dashboard, ModelDetail, ...
├── services/     capa aislada que llama a la API vía apiFetch
└── vite-env.d.ts
```

## Desarrollo local

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173
```

Por defecto usa datos mock. Para apuntar a una API real crea `.env.local` con
`VITE_USE_MOCK=false` y la config de Firebase (`VITE_FIREBASE_*`) más
`VITE_API_BASE_URL`.

## Build autónomo con Docker

```bash
cd frontend
docker build -t mlops-frontend .
docker run --rm -p 8080:80 \
  -e API_BASE_URL=https://api-... \
  -e FIREBASE_API_KEY=... -e FIREBASE_AUTH_DOMAIN=... -e FIREBASE_PROJECT_ID=... \
  mlops-frontend                       # http://localhost:8080
```

En un despliegue normal no hace falta: `deploy.sh` / `deploy.ps1` construyen y
publican esta imagen y Cloud Run le inyecta la configuración. Nginx incluye
`try_files $uri /index.html` para que el enrutado SPA funcione al recargar en
rutas como `/model/credit-risk`.
