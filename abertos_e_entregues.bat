@echo off
cd /d "%~dp0"
echo Livro aberto (30 dias) e entregues (7 dias). Opera na porta 9223, aba do Express aberta.
python scripts\extract_express.py --kind both
if errorlevel 1 (
  echo Extracao dupla falhou.
  exit /b 1
)
echo.
echo Pack de acompanhamento.
python scripts\generate_daily_pack.py
if errorlevel 1 exit /b 1
echo.
echo Performance SLA last mile.
python scripts\generate_performance_sla.py
if errorlevel 1 exit /b 1
echo.
echo Pack em output\lastmile_YYYY-MM-DD e performance em output\performance_sla_YYYY-MM-DD
