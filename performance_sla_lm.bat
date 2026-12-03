@echo off
cd /d "%~dp0"
echo Entregues: inbound dos ultimos 7 dias, ate 23:59 de hoje. Opera na porta 9223, aba do Express aberta.
python scripts\extract_express.py --kind entregues
if errorlevel 1 (
  echo Extracao dos entregues falhou. A performance nao foi gerada.
  exit /b 1
)
echo.
echo Performance SLA last mile.
if "%~1"=="" (
  python scripts\generate_performance_sla.py
) else (
  python scripts\generate_performance_sla.py --dia %~1
)
if errorlevel 1 (
  echo Falhou. O Excel de Pedido entregue precisa estar em data\entregues.
  exit /b 1
)
echo Saida em output\performance_sla_YYYY-MM-DD
