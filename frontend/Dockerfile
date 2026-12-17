# ---- base: shared install layer ----
FROM node:20-alpine AS base
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

# Install deps only (cached across dev + build)
COPY package.json package-lock.json* ./
RUN npm install

# ---- dev: used by docker-compose (mounts source, keeps node_modules in volume) ----
FROM base AS dev
COPY . .
EXPOSE 3000
CMD ["npm", "run", "dev"]

# ---- builder: production build ----
FROM base AS builder
COPY . .
# NEXT_PUBLIC_API_URL must be available at build time — Next.js inlines NEXT_PUBLIC_* env vars
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN npm run build

# ---- runner: slim production image ----
FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
ENV NEXT_TELEMETRY_DISABLED=1

# Non-root user
RUN addgroup -S app && adduser -S app -G app

# Copy standalone server + static assets only (no node_modules — standalone bundles them)
COPY --from=builder --chown=app:app /app/.next/standalone ./
COPY --from=builder --chown=app:app /app/.next/static ./.next/static

USER app
EXPOSE 3000
ENV PORT=3000
ENV HOSTNAME=0.0.0.0

CMD ["node", "server.js"]