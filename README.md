# Radar Quant

Laboratório Web de pesquisa quantitativa para cotações diárias. A demonstração usa **ativos fictícios, séries sintéticas e uma carteira simulada**. Não são dados da B3 nem recomendações. A pergunta do painel é: **a estratégia do modelo superou comprar e manter, fora da amostra e após custos?** No cenário padrão de LUME-SIM (08/04/2024 a 30/12/2025), não: a estratégia retornou **−19,16%** e a referência, **−6,88%**. A diferença passou de **+84,75 p.p. sem custos** para **−12,28 p.p. líquidos**. O gerador introduz reversão de curto prazo; o resultado não estima desempenho em ativos reais. Os 33 pontos-base nominais por lado são uma hipótese ilustrativa de sensibilidade, não uma estimativa de tarifa.

## Executar no macOS

Use Docker Desktop com Compose v2. Alternativamente, use Python 3.13 e Node.js 24. Não é necessário contratar serviços nem obter chaves.

```sh
git clone https://github.com/tavysmikael/radar-quant.git
cd radar-quant
RADAR_REVISION="$(git rev-parse HEAD)" docker compose up -d --build
docker compose exec api python -m radar.cli demo
```

Abra <http://localhost:8080>. No ambiente **Demonstração sintética**, abra LUME-SIM: veja o resultado líquido e a diferença sem custos em **Comparação**; inspecione a curva, os custos e as operações simuladas. Em **Modelo**, compare Brier e AUC no teste final, veja a calibração e abra os resultados por trecho. Em **Cotações**, explore preço e volume com o seletor de pregão. A seção **Origem e reprodução** mostra revisão, impressões digitais e identificador do experimento. OpenAPI: <http://localhost:8080/api/openapi.json>.

Sem Docker, a API usa SQLite por padrão para desenvolvimento:

```sh
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
python -m radar.cli demo
uvicorn radar.api:app --host 127.0.0.1 --port 8000
```

Em outro terminal: `npm ci --prefix web` e `npm run dev --prefix web`. Abra <http://localhost:5173>.

## Arquitetura e reprodução

```text
CSV local / gerador → validação + catálogo → PostgreSQL
                              ↓
        CLI → features → treino → avaliação → simulação → resultados persistidos
                                                              ↓
                                          FastAPI (leitura) → React / Vite
```

- [Ingestão](radar/ingest.py): valida estrutura, calendário BVMF, tipos, duplicatas e OHLCV. Reimportação do mesmo CSV e metadados é idempotente; uma revisão do arquivo é outra série imutável.
- [Modelo](docs/modelo.md) e [simulador](docs/simulador.md): o experimento guarda parâmetros, semente, revisão, origem, período e métricas. A API consulta resultados prontos; nem treino nem simulação executam na requisição.
- [Migração](migrations/versions/0001_schema.py): ativos, cotações, experimentos e resultados. [CI](.github/workflows/ci.yml): lint, tipos, testes, migração reversível, build e Chromium com PostgreSQL.

Para reproduzir o resultado de um ID na revisão original e no mesmo banco:

```sh
docker compose exec api python -m radar.cli replay ID_DO_EXPERIMENTO
docker compose exec api python -m radar.cli run 'ID_DA_SERIE' \
  --capital 10000 --threshold 0.5 --fee-bps 25 --slip-bps 8 --seed 417
```

Em uma instalação nova, `demo` recria as mesmas séries a partir das sementes 417–419 e grava novos IDs de experimento. Para séries locais, guarde o CSV original fora do Git: importe os mesmos bytes e metadados e use os parâmetros da execução original. A revisão deve ser explícita no build para reprodução entre ambientes.

## Pesquisa local

Use apenas dados com autorização para o uso pretendido. Se ela não estiver clara, não importe: use o gerador e registre a pendência antes de prosseguir. Os arquivos não pertencem ao Git, ao CI nem à demonstração. Use SQLite separado para pesquisa local (ou uma instância Compose separada e limitada a loopback).

O cabeçalho é `date,open,high,low,close,volume`, com data ISO `AAAA-MM-DD` e ponto decimal. Todos os preços da linha usam a mesma base. O volume deve seguir uma unidade consistente na série.

```sh
export DATABASE_URL=sqlite:///pesquisa.sqlite
export RADAR_LOCAL=1
alembic upgrade head
python -m radar.cli import data/historico.csv --symbol EXEMPLO \
  --source 'Fornecedor ou arquivo autorizado' --source-date 2025-12-30 \
  --terms 'Identificador e versão dos termos aplicáveis' --redistribution forbidden \
  --price-basis raw
python -m radar.cli run 'ID_DA_SERIE'
uvicorn radar.api:app --host 127.0.0.1 --port 8000
```

O painel alterna para **Pesquisa local**. Sem `RADAR_LOCAL=1`, a API rejeita rotas de pesquisa local, mesmo se houver registros no banco. Isso é uma separação de modo, não autenticação. Para disponibilizar a demonstração, use um banco dedicado apenas a dados sintéticos e mantenha o modo local desativado. Não execute o modo local em uma interface de rede pública.

## Verificação

Em um checkout limpo no macOS, foram executados: build e inicialização via Compose, `alembic check`, downgrade/upgrade em PostgreSQL vazio, importação e treino da demonstração, consulta do OpenAPI, replay por ID com os mesmos retornos e um teste Chromium contra o painel via Nginx. Também passaram Ruff, mypy, cinco testes Python e lint/build Web. O runner da [CI](https://github.com/tavysmikael/radar-quant/actions/workflows/ci.yml) usa Ubuntu 24.04, suportado pela versão fixada do Playwright.

```sh
ruff check radar migrations tests
ruff format --check radar migrations tests
mypy radar migrations tests
pytest
alembic check
npm run lint --prefix web
npm run build --prefix web
(cd web && npx playwright install chromium)
# Com API de demo na porta 8000 e Vite ainda não iniciado:
npm run test:e2e --prefix web
```

## Escopo e evolução

Não há sinais públicos sobre ativos reais, recomendações personalizadas, integração com corretoras, execução de ordens ou promessa de retorno. Não há índice externo porque o conjunto sintético não fornece um índice autorizado e comparável. Antes de qualquer lançamento com recomendações reais, dados licenciados ou informações pessoais, é necessária revisão especializada das regras da CVM, dos termos dos fornecedores e das obrigações de privacidade, além de controles técnicos e operacionais adequados. Um aviso de interface não comprova conformidade.
