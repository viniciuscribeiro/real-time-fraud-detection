# Flux · Real-time Fraud Detection

![Banner](docs/portfolio-banner.svg)

[English](README.en.md) · [API](http://127.0.0.1:8104/docs) · [Benchmark real](docs/benchmark.json) · [Validação](docs/VALIDATION.md)

Laboratório demonstrativo de detecção de risco com eventos sintéticos, machine learning e explicações por regras. Projeto independente desenvolvido com assistência de IA. Não se destina a decisões financeiras reais, não usa dados de clientes e não representa um produto institucional.

## Funcionalidades implementadas

- Gerador sintético reproduzível (seed), volumes de 1 a 1.000 transações e pipeline assíncrono com fila limitada a 2.000 eventos e backpressure HTTP 429.
- Random Forest supervisionado e Isolation Forest treinados localmente, com 2.400 amostras sintéticas de treino e seed 42. Modelo treinado ao iniciar, sem download de artefatos ou serviços externos.
- Classificação de risco, alertas combinando threshold e regra de valor, indicadores de anomalia e explicações heurísticas por evento.
- WebSocket real, atualização da interface, histórico SQLite, regras persistentes, filtros, inspeção de eventos, gráfico interativo, temas claro/escuro e exportação JSON.
- Avaliação reproduzível em seed diferente do treino: precision, recall, F1, matriz de confusão, taxa de falsos positivos, latência e throughput medidos.
- Benchmark separado de inferência em batch e do pipeline ASGI/fila/modelo/persistência. Nenhum número é apresentado como produção real.

## Instalação local

Python 3.12, Node 24+ e npm. Nenhuma conta, dado externo ou serviço pago.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.lock
cd frontend
npm ci
npm run build
cd ..
.\.venv\Scripts\python -m uvicorn backend.main:app --host 127.0.0.1 --port 8104
```

Abra **http://127.0.0.1:8104**. O backend serve a interface compilada e o WebSocket na mesma origem. Linux: use `python3.12` e `.venv/bin/python`. Para desenvolvimento da UI, `npm run dev` em `frontend` usa porta 5104 e proxy da API.

Docker: `docker compose up --build`, porta 8104 em loopback, usuário sem privilégios e volume independente. Arquivos de container fornecidos, mas não executados neste host (Docker ausente).

`API_KEY` habilita chave compartilhada na API. Digite-a na interface e reconecte o stream; o WebSocket autentica no primeiro frame, sem colocar a chave na URL. Sem chave, use somente localhost. `.env.example` é referência: exporte as variáveis ou use Compose; não é carregado automaticamente.

## Uso e interpretação

Escolha volume/seed e clique **Iniciar simulação**. Inspecione uma linha ou barra para ver fatores de risco e o rótulo sintético real. Salve novas regras para aplicá-las aos próximos eventos. **Avaliar 1.000 amostras** calcula métricas do classificador usando threshold atual; não inclui a regra de valor. Os falsos positivos observados no stream são dos alertas combinados. Isso evita confundir a qualidade do modelo com regras de negócio.

```mermaid
flowchart LR
  UI[React / TypeScript] --> API[FastAPI / API key / validação]
  API --> GEN[Gerador sintético / seed]
  GEN --> Q[asyncio.Queue limitada]
  Q --> WORKER[Worker assíncrono único]
  WORKER --> ML[Random Forest + Isolation Forest]
  ML --> RULES[Threshold + regra de valor]
  RULES --> DB[(SQLite)]
  RULES --> WS[WebSocket autenticado]
  WS --> UI
```

## Verificação

```powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python scripts/benchmark.py
cd frontend
npm run build
npm audit
```

Resultados medidos em [benchmark.json](docs/benchmark.json) e [test-results.txt](docs/test-results.txt). O teste integrado confirma geração, fila, persistência, regras, autenticação e entrega WebSocket. CI executa testes e benchmark. A duração depende do hardware; compare apenas execuções equivalentes. Logs JSON incluem request ID/status/duração sem payload ou credenciais.

## Decisões arquiteturais e limites

SQLite e `asyncio.Queue` substituem PostgreSQL/Kafka/Redis na demo para instalação gratuita simples. A fila e o status de jobs vivem no processo: eventos pendentes se perdem em reinício. Use **um único worker Uvicorn**; múltiplos processos exigiriam broker/pubsub externo. Histórico de transações/regras persiste; API retorna as últimas 1.000 transações. Schema versão 1 é inicializado idempotentemente, sem migrations incrementais adicionais.

Não há rate limiting por usuário, RBAC, TLS integrado, deploy de produção, reprocessamento durável ou calibração com dados financeiros reais. Seeds distintos compartilham a mesma família de geração, portanto o teste não demonstra generalização externa. Explicações são regras descritivas, não SHAP nem causalidade. Throughput de batch não é throughput de rede. Alertas são demonstrativos e não bloqueiam transações reais. Não há custos de serviços contratados: R$ 0.

Código original MIT e dataset gerado sinteticamente; dependências mantêm licenças próprias. Veja [THIRD_PARTY.md](docs/THIRD_PARTY.md).

Status de jobs: processed contabiliza sucessos persistidos; failed_count contabiliza falhas; finished soma os dois. O estado terminal é completed, partial ou failed. Uma falha de evento não bloqueia os próximos itens nem deixa a interface aguardando indefinidamente. Falhas não são repetidas automaticamente.


## Demonstração visual / Visual demonstration

![Recorded local API results, rendered offline](docs/site/demo.gif)

Visualização offline de chamadas reais à API local, não captura de tela nem backend público. / Offline rendering of recorded local API calls, not a frontend screenshot or hosted backend. See [coordinator review](docs/coordinator-review.md).
