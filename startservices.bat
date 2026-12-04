@echo off
cd /d "%~dp0backend"

start "Clients 8001"   cmd /k python -m uvicorn clients_service:app --port 8001
start "Inventory 8002" cmd /k python -m uvicorn inventory_service:app --port 8002
start "Orders 8003"    cmd /k python -m uvicorn orders_service:app --port 8003
start "Payments 8004"  cmd /k python -m uvicorn payment_service:app --port 8004
start "Gateway 8000"   cmd /k python -m uvicorn api_gateway:app --port 8000
start "GraphQL 4000"   cmd /k node graphql-gateway/graphql_gateway.js
start "gRPC 50051"     cmd /k python grpc_server_analytics.py