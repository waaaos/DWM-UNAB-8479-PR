require('dotenv').config();
const { ApolloServer, gql } = require('apollo-server-express');
const { GraphQLError } = require('graphql');
const express = require('express');
const axios = require('axios');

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

const consultar = async (ruta, authorization) => {
  const { data } = await axios.get(`${API_GATEWAY}${ruta}`, {
    headers: authorization ? { Authorization: authorization } : {},
    timeout: 5000,
  });
  return data;
};

const resolvers = {
  Query: {
    resumen_pedido: async (_, { pedido_id }, { authorization }) => {
      // Orders es obligatorio: además valida que el pedido sea del usuario
      let pedido;
      try {
        pedido = await consultar(`/orders/pedidos/${encodeURIComponent(pedido_id)}`, authorization);
      } catch (error) {
        throw new Error(error.response?.data?.detail || 'Orders no disponible');
      }

      // Clients e Inventory complementan: si fallan, se responde parcialmente
      const [perfil, catalogo] = await Promise.allSettled([
        consultar('/clients/me', authorization),
        consultar('/inventory/productos'),
      ]);
      const avisos = [];
      if (perfil.status === 'rejected') avisos.push('Clients no disponible');
      if (catalogo.status === 'rejected') avisos.push('Inventory no disponible');
      const productos = new Map(
        (catalogo.value?.productos || []).map((p) => [p.nombre, p])
      );

      return {
        pedido_id: pedido.id,
        total: pedido.total,
        estado: pedido.estado,
        cliente: perfil.value || null,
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

// Límite: evita pedir muchos pedidos en una sola petición usando alias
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
    context: ({ req }) => ({ authorization: req.headers.authorization || '' }),
  });

  await server.start();
  server.applyMiddleware({ app, path: '/graphql' });

  app.listen({ port: 4000 }, () =>
    console.log(`graphql gateway en http://localhost:4000${server.graphqlPath}`)
  );
}

startServer();
