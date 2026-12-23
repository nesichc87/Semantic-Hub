# Build stage: installs the dependencies from package-lock.json and builds the application.
FROM node:24-slim AS build

WORKDIR /app

# Copied before the sources so that this layer stays cached.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

# Runtime stage: nginx serves the built application and forwards /api to the API.
# The image contains no Node.js.
FROM nginx:1.30-alpine

COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD ["wget", "-q", "--spider", "http://127.0.0.1/"]