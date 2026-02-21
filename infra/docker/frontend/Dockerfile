# Placeholder - See TASK 0.2 for full multi-stage Dockerfile
FROM node:20-alpine AS dev
WORKDIR /app
COPY frontend/package*.json ./
RUN npm install
COPY frontend/ .
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
