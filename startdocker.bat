@echo off
cd /d "%~dp0"
docker compose --env-file backend/.env up --build -d
docker compose --env-file backend/.env ps
pause
