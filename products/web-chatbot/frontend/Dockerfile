FROM node:24-alpine AS deps

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:24-alpine AS builder

WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

# NEXT_PUBLIC_* values are embedded by Next.js during the build.
ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=$NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_META_CONFIG_ID
ENV NEXT_PUBLIC_META_CONFIG_ID=$NEXT_PUBLIC_META_CONFIG_ID
ARG NEXT_PUBLIC_MESSENGER_CONFIG_ID
ENV NEXT_PUBLIC_MESSENGER_CONFIG_ID=$NEXT_PUBLIC_MESSENGER_CONFIG_ID
ARG NEXT_PUBLIC_INSTAGRAM_APP_ID
ENV NEXT_PUBLIC_INSTAGRAM_APP_ID=$NEXT_PUBLIC_INSTAGRAM_APP_ID
ARG PUBLIC_APP_BASE_URL=http://localhost:3000
ENV PUBLIC_APP_BASE_URL=$PUBLIC_APP_BASE_URL
ARG NEXT_PUBLIC_APP_BASE_URL=http://localhost:3000
ENV NEXT_PUBLIC_APP_BASE_URL=$NEXT_PUBLIC_APP_BASE_URL
ENV NODE_OPTIONS="--max-old-space-size=2048"
RUN npm run build

# next.config.ts sets output: "standalone", which produces a minimal
# server bundle with only the node_modules it actually needs.
FROM node:24-alpine AS runner

WORKDIR /app
ENV NODE_ENV=production
ENV PORT=3000
ENV PUBLIC_APP_BASE_URL=$PUBLIC_APP_BASE_URL
ENV NEXT_PUBLIC_APP_BASE_URL=$NEXT_PUBLIC_APP_BASE_URL

COPY --from=builder /app/public ./public
COPY --from=builder /app/.next/standalone ./
COPY --from=builder /app/.next/static ./.next/static

EXPOSE 3000
CMD ["node", "server.js"]
