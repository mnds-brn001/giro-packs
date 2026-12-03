@echo off
cd /d "%~dp0"
echo Livro aberto: inbound dos ultimos 30 dias. Opera na porta 9223, aba do Express aberta.
python scripts\extract_express.py --kind livro
if errorlevel 1 (
  echo Extracao do livro falhou. O pack nao foi gerado.
  exit /b 1
)
echo.
echo Pack de acompanhamento.
python scripts\generate_daily_pack.py %*
if errorlevel 1 (
  echo Falhou. Confira se o Excel do livro esta em data\monitoramento e o prazo em data\prazo.
  exit /b 1
)
echo Saida em output\lastmile_YYYY-MM-DD
