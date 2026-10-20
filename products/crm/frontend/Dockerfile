FROM node:20-alpine AS base
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .

FROM base AS dev
EXPOSE 5173
CMD ["npm", "run", "dev"]

FROM base AS build
ARG VITE_API_URL
ARG VITE_RAZORPAY_PAYMENT_PAGE_URL
ENV VITE_API_URL=$VITE_API_URL
ENV VITE_RAZORPAY_PAYMENT_PAGE_URL=$VITE_RAZORPAY_PAYMENT_PAGE_URL
RUN npm run build

FROM nginxinc/nginx-unprivileged:alpine AS prod
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
USER nginx
EXPOSE 8080
