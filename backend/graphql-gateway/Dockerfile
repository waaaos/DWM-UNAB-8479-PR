FROM node:22-slim
WORKDIR /app
COPY package*.json ./
RUN npm install --omit=dev
COPY graphql_gateway.js .
CMD ["node", "graphql_gateway.js"]
