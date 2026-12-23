# =============================================================
# IntelliClaim Frontend - Production Multi-Stage Container Image
# =============================================================

# --- Stage 1: Build Vite Production Assets ---
FROM node:20-alpine as builder

WORKDIR /app

# Install npm dependencies
COPY package*.json ./
RUN npm ci

# Copy frontend source code & build
COPY . .
RUN npm run build

# --- Stage 2: Serve via Nginx ---
FROM nginx:1.27-alpine

# Copy custom Nginx configuration with reverse proxy and font caching
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Copy bundled production assets from builder stage
COPY --from=builder /app/dist /usr/share/nginx/html

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]
