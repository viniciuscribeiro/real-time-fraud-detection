import { useEffect, useRef, useState } from "react";
import {
  Activity,
  ArrowUpRight,
  Play,
  Download,
  SlidersHorizontal,
  Radio,
  Telescope,
  Sun,
  Moon,
  ShieldAlert,
} from "lucide-react";
type Tx = {
  id: string;
  amount: number;
  probability: number;
  risk: string;
  alert: boolean;
  actual_fraud: boolean;
  reasons: string[];
  inference_ms: number;
  queue_latency_ms: number;
  created: string;
};
type Metrics = {
  precision: number;
  recall: number;
  f1: number;
  false_positive_rate: number;
  throughput_per_second: number;
  mean_inference_ms: number;
  confusion: { tn: number; fp: number; fn: number; tp: number };
  samples: number;
};
export default function App() {
  const [rows, setRows] = useState<Tx[]>([]),
    [key, setKey] = useState(""),
    [count, setCount] = useState(100),
    [seed, setSeed] = useState(2026),
    [threshold, setThreshold] = useState(0.65),
    [limit, setLimit] = useState(1000),
    [busy, setBusy] = useState(""),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [connected, setConnected] = useState(false),
    [metrics, setMetrics] = useState<Metrics | null>(null),
    [selected, setSelected] = useState<Tx | null>(null),
    [filter, setFilter] = useState("all"),
    [light, setLight] = useState(false);
  const ws = useRef<WebSocket | null>(null);
  async function api(path: string, method = "GET", body?: unknown) {
    const r = await fetch("/api" + path, {
      method,
      headers: { "Content-Type": "application/json", "X-API-Key": key },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!r.ok) throw new Error(JSON.stringify((await r.json()).detail));
    return r.json();
  }
  async function refresh() {
    try {
      setRows(await api("/transactions"));
      const r = await api("/rules");
      setThreshold(r.threshold);
      setLimit(r.amount_limit);
      setError("");
    } catch (e) {
      setError(String(e));
    }
  }
  function connect() {
    ws.current?.close();
    const socket = new WebSocket(
      `${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/stream`,
    );
    ws.current = socket;
    socket.onopen = () => {
      socket.send(key);
      setConnected(true);
    };
    socket.onclose = () => setConnected(false);
    socket.onerror = () => setConnected(false);
    socket.onmessage = (e) => {
      const tx = JSON.parse(e.data);
      setRows((old) =>
        [tx, ...old.filter((t) => t.id !== tx.id)].slice(0, 1000),
      );
    };
  }
  useEffect(() => {
    void refresh();
    connect();
    return () => ws.current?.close();
  }, []);
  async function run() {
    setBusy("run");
    setError("");
    try {
      const j = await api("/simulate", "POST", { count, seed });
      setNotice(`Simulação ${j.id}: ${j.count} eventos enfileirados.`);
      if (!connected) connect();
      let done = false;
      while (!done) {
        await new Promise((r) => setTimeout(r, 500));
        const s = await api("/jobs/" + j.id);
        setNotice(
          `${s.finished}/${s.count} eventos finalizados · ${s.processed} sucessos · ${s.failed_count} falhas · ${s.status}`,
        );
        done = ["completed", "partial", "failed"].includes(s.status);
      }
      await refresh();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy("");
    }
  }
  async function evaluate() {
    setBusy("evaluate");
    try {
      setMetrics(await api("/evaluate", "POST", { count: 1000, seed }));
      setNotice(
        "Avaliação concluída: 1.000 amostras sintéticas independentes.",
      );
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy("");
    }
  }
  function exportData() {
    const u = URL.createObjectURL(
      new Blob(
        [
          JSON.stringify(
            { transactions: rows, model_evaluation: metrics },
            null,
            2,
          ),
        ],
        { type: "application/json" },
      ),
    );
    const a = document.createElement("a");
    a.href = u;
    a.download = "synthetic-risk-report.json";
    a.click();
    URL.revokeObjectURL(u);
  }
  const alerts = rows.filter((x) => x.alert),
    fp = alerts.filter((x) => !x.actual_fraud).length,
    shown = rows.filter((x) => filter === "all" || x.risk === filter),
    avg = rows.length
      ? rows.reduce((a, b) => a + b.inference_ms, 0) / rows.length
      : 0;
  return (
    <div className={light ? "app light" : "app"}>
      <header>
        <div className="brand">
          <Activity /> FLUX<span>RISK INTELLIGENCE</span>
        </div>
        <nav>
          <a href="#monitor">Live monitor</a>
          <a href="#model">Model lab</a>
          <a href="#controls">Rules & simulation</a>
        </nav>
        <button onClick={() => setLight(!light)} aria-label="Alternar tema">
          {light ? <Moon size={19} /> : <Sun size={19} />}
        </button>
      </header>
      <main>
        <section className="hero" id="monitor">
          <div>
            <div className="eyebrow">
              <span className="dot" /> SYNTHETIC TRANSACTION LAB
            </div>
            <h1>
              See the signal.
              <br />
              <em>Understand the risk.</em>
            </h1>
            <p>
              Eventos em tempo real. Decisões explicáveis.
              <br />
              Um laboratório aberto para engenharia de detecção.
            </p>
          </div>
          <div className="orbit">
            <Activity size={72} />
            <span>RF + ISOLATION FOREST</span>
          </div>
        </section>
        <div className="disclaimer">
          DADOS 100% SINTÉTICOS · Projeto independente desenvolvido com
          assistência de IA. Não destinado a decisões financeiras reais.
        </div>
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        {notice && (
          <div className="notice" role="status">
            {notice}
          </div>
        )}
        <section className="stats">
          <article>
            <small>TRANSACTIONS</small>
            <strong>{rows.length.toLocaleString()}</strong>
            <span>Últimos 1.000 eventos persistidos</span>
          </article>
          <article className="alert-stat">
            <small>REVIEW ALERTS</small>
            <strong>{alerts.length}</strong>
            <span>{fp} falsos positivos observados</span>
          </article>
          <article>
            <small>MEAN INFERENCE</small>
            <strong>
              {rows.length ? avg.toFixed(1) : "—"}
              <i> ms</i>
            </strong>
            <span>Modelo + leitura das regras</span>
          </article>
          <article>
            <small>EVENT STREAM</small>
            <strong className="stream-state">
              {connected ? "Live" : "Offline"}
            </strong>
            <button
              onClick={() => {
                connect();
                void refresh();
              }}
            >
              <Radio size={14} /> Reconectar
            </button>
          </article>
        </section>
        <div className="layout">
          <section className="panel feed">
            <div className="panel-head">
              <h2>
                <Radio size={18} /> Transaction stream
              </h2>
              <button
                onClick={exportData}
                disabled={!rows.length}
                aria-label="Exportar dados"
              >
                <Download size={18} />
              </button>
            </div>
            <div className="filters">
              {["all", "high", "medium", "low"].map((f) => (
                <button
                  className={filter === f ? "selected" : ""}
                  onClick={() => setFilter(f)}
                  key={f}
                >
                  {f}
                </button>
              ))}
            </div>
            <div
              className="spark"
              aria-label="Probabilidade de risco nos últimos 60 eventos"
            >
              {rows
                .slice(0, 60)
                .reverse()
                .map((t) => (
                  <button
                    key={t.id}
                    title={`${t.id}: ${(t.probability * 100).toFixed(1)}%`}
                    style={{
                      height: Math.max(4, t.probability * 100) + "%",
                      background: t.alert ? "var(--orange)" : "var(--accent)",
                    }}
                    onClick={() => setSelected(t)}
                  />
                ))}
              {!rows.length && (
                <span>
                  Execute uma simulação para visualizar sinais reais do modelo.
                </span>
              )}
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>EVENT ID</th>
                    <th>AMOUNT</th>
                    <th>MODEL RISK</th>
                    <th>DECISION</th>
                  </tr>
                </thead>
                <tbody>
                  {shown.slice(0, 80).map((t) => (
                    <tr
                      key={t.id}
                      onClick={() => setSelected(t)}
                      tabIndex={0}
                      onKeyDown={(e) => e.key === "Enter" && setSelected(t)}
                      aria-label={"Detalhes de " + t.id}
                    >
                      <td>
                        <span className={"tx-dot " + t.risk} />
                        {t.id.slice(0, 8)}
                      </td>
                      <td>
                        {t.amount.toLocaleString("pt-BR", {
                          style: "currency",
                          currency: "BRL",
                        })}
                      </td>
                      <td>
                        <div className="risk-meter">
                          <i style={{ width: t.probability * 100 + "%" }} />
                        </div>
                        {(t.probability * 100).toFixed(1)}%
                      </td>
                      <td>
                        <span className={"badge " + t.risk}>{t.risk}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {!rows.length && (
                <div className="empty">
                  <Telescope size={34} />
                  <h3>Aguardando o primeiro evento</h3>
                  <p>Escolha o volume ao lado e inicie a simulação.</p>
                </div>
              )}
            </div>
          </section>
          <aside id="controls">
            <section className="panel controls">
              <div className="panel-head">
                <h2>
                  <SlidersHorizontal size={18} /> Simulation desk
                </h2>
              </div>
              <label>
                API key
                <input
                  type="password"
                  value={key}
                  onChange={(e) => setKey(e.target.value)}
                  placeholder="Opcional em localhost"
                />
              </label>
              <div className="two">
                <label>
                  Eventos
                  <input
                    type="number"
                    min="1"
                    max="1000"
                    value={count}
                    onChange={(e) => setCount(Number(e.target.value))}
                  />
                </label>
                <label>
                  Seed de teste
                  <input
                    type="number"
                    min="0"
                    value={seed}
                    onChange={(e) => setSeed(Number(e.target.value))}
                  />
                </label>
              </div>
              <button
                className="primary"
                disabled={!!busy}
                onClick={() => void run()}
              >
                <Play size={16} />
                {busy === "run" ? "Processando…" : "Iniciar simulação"}
                <ArrowUpRight size={16} />
              </button>
              <div className="divider" />
              <label>
                Threshold do modelo <b>{Math.round(threshold * 100)}%</b>
                <input
                  type="range"
                  min=".05"
                  max=".99"
                  step=".01"
                  value={threshold}
                  onChange={(e) => setThreshold(Number(e.target.value))}
                />
              </label>
              <label>
                Regra de valor para revisão (R$)
                <input
                  type="number"
                  min="1"
                  max="1000000"
                  value={limit}
                  onChange={(e) => setLimit(Number(e.target.value))}
                />
              </label>
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    await api("/rules", "PUT", {
                      threshold,
                      amount_limit: limit,
                    });
                    setNotice(
                      "Regras persistidas. Aplicadas aos próximos eventos.",
                    );
                  } catch (e) {
                    setError(String(e));
                  }
                }}
              >
                Salvar regras
              </button>
              <p className="muted">
                Alertas combinam threshold e regra de valor. A avaliação abaixo
                mede apenas o classificador.
              </p>
            </section>
            <section className="panel explain">
              <h2>
                <ShieldAlert size={18} /> Decision context
              </h2>
              {selected ? (
                <>
                  <span className={"badge " + selected.risk}>
                    {selected.id}
                  </span>
                  <ul>
                    {selected.reasons.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                  <p>
                    Rótulo sintético:{" "}
                    <b>{selected.actual_fraud ? "fraude" : "legítimo"}</b>
                  </p>
                  <p>
                    Espera na fila: {selected.queue_latency_ms.toFixed(1)} ms
                  </p>
                  <small>
                    Explicação por regras; não atribuição causal do modelo.
                  </small>
                </>
              ) : (
                <p className="muted">
                  Selecione um evento ou uma barra para explorar os fatores de
                  risco.
                </p>
              )}
            </section>
          </aside>
        </div>
        <section className="panel model" id="model">
          <div className="panel-head">
            <div>
              <div className="eyebrow">REPRODUCIBLE EVALUATION</div>
              <h2>Model performance lab</h2>
            </div>
            <button
              className="secondary"
              disabled={!!busy}
              onClick={() => void evaluate()}
            >
              {busy === "evaluate" ? "Avaliando…" : "Avaliar 1.000 amostras"}
              <ArrowUpRight size={16} />
            </button>
          </div>
          {metrics ? (
            <>
              <div className="metrics">
                {(
                  ["precision", "recall", "f1", "false_positive_rate"] as const
                ).map((k) => (
                  <article key={k}>
                    <small>{k.replaceAll("_", " ").toUpperCase()}</small>
                    <strong>{(metrics[k] * 100).toFixed(2)}%</strong>
                  </article>
                ))}
              </div>
              <p>
                TP {metrics.confusion.tp} · FP {metrics.confusion.fp} · FN{" "}
                {metrics.confusion.fn} · TN {metrics.confusion.tn} ·{" "}
                {metrics.throughput_per_second.toLocaleString()} amostras/s em
                batch · {metrics.mean_inference_ms} ms/amostra.
              </p>
            </>
          ) : (
            <p className="muted">
              Nenhuma métrica é exibida antes da execução. Dataset de teste
              gerado com seed diferente do treino (42).
            </p>
          )}
          <small>
            Mesmo gerador sintético no treino e teste. Throughput mede apenas
            inferência em lote; não inclui rede, fila ou persistência.
          </small>
        </section>
        <footer>
          FLUX / REAL-TIME FRAUD DETECTION
          <span>Built for exploration. Measured, never invented.</span>
        </footer>
      </main>
    </div>
  );
}
