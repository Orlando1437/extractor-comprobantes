# Extractor de comprobantes — frontend

React + Vite + TypeScript + Tailwind v4 + shadcn/ui. Contrato con el backend: `../docs/contrato-api.md`.

```bash
npm install
npm run dev      # http://localhost:5176
npm run build
npm run lint
npm test
```

El backend se configura con `VITE_API_URL` (por defecto `http://localhost:8045`, ver `.env.example`).

Para probar la interfaz sin backend ni GPU hay uno simulado (no entra en el build):

```bash
npm run mock                                       # http://localhost:8145
VITE_API_URL=http://localhost:8145 npm run dev     # PowerShell: $env:VITE_API_URL='http://localhost:8145'; npm run dev
```

```bash
docker build -t extractor-comprobantes-front --build-arg VITE_API_URL=http://localhost:8045 .
docker run -p 5176:80 extractor-comprobantes-front
```
