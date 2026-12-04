require('dotenv').config();
const { ApolloServer, gql } = require('apollo-server-express');
const express = require('express');
const axios = require('axios');

const typeDefs = gql`
  type ProductoAgregado {
    cantidad: Int!
    nombre: String!
    precio: Int!
    categoria: String!
  }
  type PedidoAgregado {
    pedido_id: String!
    total: Int!
    estado: String!
    productos_detalle: [ProductoAgregado]!
  }
  type Query {
    resumen_pedido(pedido_id: String!): PedidoAgregado
  }
`;

const API_GATEWAY = process.env.GATEWAY_URL || 'http://localhost:8000/api';

const resolvers = {
  Query: {
    resumen_pedido: async (_, { pedido_id }, { authorization }) => {
      try {
        const { data } = await axios.get(
          `${API_GATEWAY}/orders/pedidos/${encodeURIComponent(pedido_id)}`,
          { headers: { Authorization: authorization }, timeout: 10000 }
        );
        return {
          pedido_id: data.id,
          total: data.total,
          estado: data.estado,
          productos_detalle: data.items,
        };
      } catch (error) {
        throw new Error(error.response?.data?.detail || 'Error en agregación');
      }
    },
  },
};

async function startServer() {
  const app = express();
  const server = new ApolloServer({
    typeDefs,
    resolvers,
    context: ({ req }) => ({ authorization: req.headers.authorization || '' }),
  });
  
  await server.start();
  server.applyMiddleware({ app, path: '/graphql' });

  app.listen({ port: 4000 }, () =>
    console.log(`graphql gateway en http://localhost:4000${server.graphqlPath}`)
  );
}

startServer();
