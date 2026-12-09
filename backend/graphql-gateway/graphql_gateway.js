require('dotenv').config();
const { ApolloServer, gql } = require('apollo-server-express');
const { GraphQLError } = require('graphql');
const express = require('express');
const axios = require('axios');
const crypto = require('crypto');

const API_GATEWAY = process.env.GATEWAY_URL || 'http://localhost:8000/api';
const MAX_CONSULTAS = 3;

const typeDefs = gql`
  type Cliente {
    nombre: String!
    correo: String!
  }
  type ProductoAgregado {
    nombre: String!
    categoria: String!
    cantidad: Int!
    precio: Int!
    precio_actual: Int
    stock_actual: Int
  }
  type PedidoAgregado {
    pedido_id: String!
    total: Int!
    estado: String!
    cliente: Cliente
    productos_detalle: [ProductoAgregado!]!
    avisos: [String!]!
  }
  type Query {
    resumen_pedido(pedido_id: String!): PedidoAgregado
  }
`;

const consultar = async (ruta, authorization, requestId) => {
  const headers = { 'X-Request-ID': requestId };
  if (authorization) headers.Authorization = authorization;

  const { data } = await axios.get(`${API_GATEWAY}${ruta}`, {
    headers,
    timeout: 5000,
  });
  return data;
};

const resolvers = {
  Query: {
    resumen_pedido: async (_, { pedido_id }, { authorization, requestId }) => {
      console.log(`[GRAPHQL][req_id=${requestId}] Consultando resumen_pedido=${pedido_id}`);

      let pedido;
      try {
        pedido = await consultar(`/orders/pedidos/${encodeURIComponent(pedido_id)}`, authorization, requestId);
      } catch (error) {
        throw new Error(error.response?.data?.detail || 'Orders no disponible');
      }

      const [perfil, catalogo] = await Promise.allSettled([
        consultar('/clients/me', authorization, requestId),
        consultar('/inventory/productos', '', requestId),
      ]);

      const avisos = [];
      if (perfil.status === 'rejected') avisos.push('Clients no disponible');
      if (catalogo.status === 'rejected') avisos.push('Inventory no disponible');

      const productos = new Map(
        (catalogo.status === 'fulfilled' ? catalogo.value?.productos || [] : []).map((p) => [p.nombre, p])
      );

      let cliente = null;
      if (perfil.status === 'fulfilled' && perfil.value) {
        if (!pedido.cliente_correo || perfil.value.correo === pedido.cliente_correo) {
          cliente = perfil.value;
        } else {
          // Staff consultando un pedido ajeno: Clients solo devuelve el perfil de quien consulta.
          // Se informa el correo del pedido y se avisa que el resto no se pudo verificar.
          cliente = { nombre: 'No disponible', correo: pedido.cliente_correo };
          avisos.push('Datos del titular limitados al correo del pedido');
        }
      }

      return {
        pedido_id: pedido.id,
        total: pedido.total,
        estado: pedido.estado,
        cliente,
        productos_detalle: pedido.items.map((item) => ({
          ...item,
          precio_actual: productos.get(item.nombre)?.precio ?? null,
          stock_actual: productos.get(item.nombre)?.stock ?? null,
        })),
        avisos,
      };
    },
  },
};

const limitarConsultas = (context) => {
  let total = 0;
  return {
    Field(node) {
      if (node.name.value === 'resumen_pedido' && ++total > MAX_CONSULTAS) {
        context.reportError(new GraphQLError(`Máximo ${MAX_CONSULTAS} pedidos por consulta`));
      }
    },
  };
};

async function startServer() {
  const app = express();
  const server = new ApolloServer({
    typeDefs,
    resolvers,
    validationRules: [limitarConsultas],
    context: ({ req }) => ({
      authorization: req.headers.authorization || '',
      requestId: req.headers['x-request-id'] || crypto.randomUUID(),
    }),
  });

  await server.start();
  server.applyMiddleware({
    app,
    path: '/graphql',
    cors: {
      origin: [/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/],
      allowedHeaders: ['Content-Type', 'Authorization', 'X-Request-ID'],
    },
  });

  app.listen({ port: 4000 }, () =>
    console.log(`graphql gateway en http://localhost:4000${server.graphqlPath}`)
  );
}

startServer();