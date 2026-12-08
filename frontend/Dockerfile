FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
EXPOSE 5173
# Dev server so the /api proxy to the backend container works as-is.
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
