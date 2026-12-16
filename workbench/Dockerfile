# The workbench's own folder is the build context; this Dockerfile lives in the
# gateway project so that folder stays unchanged. package-lock.json pins every
# dependency, so npm ci is the install.
FROM node:24-alpine

WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1

COPY package.json package-lock.json ./
RUN npm ci

COPY . .
RUN npm run build

ENV NODE_ENV=production
EXPOSE 3000
CMD ["npm", "run", "start"]
