FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_API_URL=http://localhost:8045
ENV VITE_API_URL=$VITE_API_URL
RUN npm run build

FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
# La política de seguridad de contenido (CSP) debe permitir el origen de la API con la que se compiló el front.
ARG VITE_API_URL=http://localhost:8045
COPY cabeceras.conf /etc/nginx/cabeceras.conf
RUN origen=$(echo "$VITE_API_URL" | sed -nE 's#^(https?://[^/]+).*#\1#p') \
    && sed -i "s#__API_ORIGEN__#${origen}#g" /etc/nginx/cabeceras.conf \
    && nginx -t
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
