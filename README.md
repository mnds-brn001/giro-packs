# giro-packs

CLI para transformar o export de tracking (planilha mestra bilingue) em **pacotes de giro**:

| Rotina | O que sai |
|---|---|
| **Pack do dia** | Backlog + preventivo + malha por responsável + TikTok. Um comando. |
| **Backlog** | Fila +10 dias: piso por cidade, rota por entregador. Copy de tratativa + AJs para copiar. |
| **Preventivo** | Cobrança Fora do Prazo LM +9 dias (inbound + prazo D0/D+N). |
| **Malha** | Desvio pré-alocado × ponto físico: Devolver HUB / Não entregar / Encaminhar. |
| **TikTok** | Cobrança cirúrgica (inbound + D0/D+N) com bloco de AJs para copiar. |
| **Retorno ao hub** | Aging 1–3 / 4–6 / 7–9 / +10. Copy de cobrança física (manifesto vs piso). |
| **Perda de rastreio** | Controle de backlog (aba DD). Cobrança direta na base onde o bip parou, faixa 20/30/50. |
| **Performance SLA** | O que vencia no dia: dentro do prazo, em aberto ou fora. Uma DIN por responsável. |

Não envia WhatsApp. Gera Excel + `.txt` por base para revisão humana.

## Pack do dia (PC de viagem)

```powershell
git clone https://github.com/mnds-brn001/giro-packs.git
cd giro-packs
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

1. Planilha `prazo e responsabilidade last mile.xlsx` em `data\prazo\`
2. `abrir_opera.bat`. Ele sobe o Opera GX na porta 9223. Se o Opera já estiver aberto sem essa porta, fecha e reabre a última sessão. Depois entre no Manage Express nessa janela. O extrator lê a sessão do navegador e não guarda token.
3. Rodar um dos atalhos:

| Atalho | O que faz |
|---|---|
| `abrir_opera.bat` | Abre o Opera GX na porta 9223 |
| `acompanhamento_diario.bat` | Livro aberto (inbound dos últimos 30 dias) e o pack do dia |
| `performance_sla_lm.bat` | Entregues (inbound dos últimos 7 dias) e a performance SLA |
| `abertos_e_entregues.bat` | Os dois extratos, o pack e a performance |

`performance_sla_lm.bat 2026-12-03` muda só a DIN do relatório. A janela dos entregues continua nos últimos 7 dias. Para outra janela: `python scripts\extract_express.py --kind entregues --start YYYY-MM-DD --end YYYY-MM-DD`.

O pack também roda direto se o xlsx já estiver em `data\monitoramento\`:

```powershell
python scripts\generate_daily_pack.py --as-of 2026-09-16
```

Se `--as-of` for omitido, a data sai do stamp `20YYMMDD` do filename. Saída em `output\lastmile_YYYY-MM-DD\` (INDEX, pasta por responsável, `malha_acao\`, `tiktok_sla\`).

Não commitar xlsx/parquet/output. O repo é público.

## CLIs avulsos

```powershell
# Pack por responsável (sem TikTok)
python scripts\generate_lastmile_by_owner.py --as-of 2026-09-16 --out output\lastmile_2026-09-16

# TikTok (depois do ingest, usa o parquet)
python scripts\generate_tiktok_sla.py --as-of 2026-09-16 --out output\lastmile_2026-09-16\tiktok_sla --skip-ingest

# Só malha
python scripts\generate_mesh_action.py --as-of 2026-09-16 --out output\lastmile_2026-09-16

# Devolução ao hub superior
python scripts\generate_hub_return.py `
  --input "C:\path\to\hub-return.xlsx" `
  --as-of 2026-09-16 `
  --out output\hub_return_2026-09-16

# Perda de rastreio (xlsx em data\monitoramento da perda de rastreio)
python scripts\generate_perda_rastreio.py

# Corte D+1 (D0 com inbound depois das 08:00). Não entra no pack. Ver docs/CORTE_8H.md
python scripts\generate_corte_8h.py --as-of 2026-10-22

# Performance SLA. Larga o xlsx em data\entregues e roda sem caminho.
# DIN de quem vence no dia + auditoria da extração inteira, uma pasta por responsável.
python scripts\generate_performance_sla.py --dia 2026-10-31
```

`--responsavel` filtra a carteira quando o arquivo de prazo está em `data\prazo\` (ou via `--prazo`).

## Testes

```bash
python -m pytest -q
```

## Contrato

- Fonte: aba de dados da extração (colunas canônicas em `src/columns.py`).
- Aging e RESUMO são regras determinísticas no código — não Copilot.
- Preventivo, TikTok e a performance do dia usam inbound + `TIME DELIVERY DIAS` (D0/D+N), não só `due_at` do marketplace. D0 com inbound depois das 08:00 vence no dia seguinte. O HTML desse corte é `scripts/generate_corte_8h.py` e ainda não sai no pack.
- A performance do dia lê a coluna `TIPO DE OPERAÇÃO` da responsabilidade (DSP, franquia, hub). O arquivo `Responsabilidade *.xlsx` entra em `data\prazo\` mesmo sem a palavra prazo no nome.
- Sem evidência de manifesto, tratar retorno ao hub como não enviado.
- Malha é desvio operacional (reencaminhar / devolver), não correção de CEP.
- Perda de rastreio lê a exportação de pacotes parados. A carteira vem da planilha de prazo, no ponto de parada. Cobra a base de rua na faixa de 20 dias ou mais. Volume parado no hub fica no resumo de transbordo, fora da mensagem da base.
