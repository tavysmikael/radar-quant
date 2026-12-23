import { StrictMode, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Chart, day, money, number, percent } from "./charts";
import type {
  Asset,
  Experiment,
  Mode,
  Period,
  Portfolio,
  Quote,
} from "./types";
import "./style.css";

const teal = "#5ee5c0",
  blue = "#a4b6e7";
const tabs = ["Comparação", "Modelo", "Cotações"] as const;
const sign = (value: number) =>
  (value > 0 ? "+" : "") + number(value * 100) + " p.p.";

type Load<T> =
  | { state: "loading" }
  | { state: "ok"; data: T }
  | { state: "error"; message: string };
function useApi<T>(url: string): Load<T> {
  const [result, setResult] = useState<{ url: string; result: Load<T> }>();
  useEffect(() => {
    if (!url) return;
    const controller = new AbortController();
    fetch(url, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok)
          throw new Error(
            response.status === 404
              ? "Este ambiente ou série não está disponível."
              : "Não foi possível consultar a API.",
          );
        setResult({
          url,
          result: { state: "ok", data: (await response.json()) as T },
        });
      })
      .catch((error: Error) => {
        if (!controller.signal.aborted)
          setResult({
            url,
            result: { state: "error", message: error.message },
          });
      });
    return () => controller.abort();
  }, [url]);
  return result?.url === url ? result.result : { state: "loading" };
}

function Status({ load }: { load: Load<unknown> }) {
  if (load.state === "error")
    return (
      <p role="alert" className="notice">
        {load.message}
      </p>
    );
  return (
    <p role="status" className="notice">
      Carregando…
    </p>
  );
}

function MetricsTable({ periods }: { periods: Period[] }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Período</th>
            <th>Amostras</th>
            <th>AUC</th>
            <th>Brier</th>
            <th>Brier ingênuo</th>
            <th>Comparação</th>
          </tr>
        </thead>
        <tbody>
          {periods.map((period) => (
            <tr key={period.from}>
              <td>
                {day(period.from)} – {day(period.to)}
              </td>
              <td>{period.n}</td>
              <td>{period.auc == null ? "N/D" : number(period.auc, 3)}</td>
              <td>{number(period.brier, 4)}</td>
              <td>{number(period.naive_brier, 4)}</td>
              <td>
                {period.brier < period.naive_brier
                  ? "Melhor"
                  : period.brier > period.naive_brier
                    ? "Pior"
                    : "Igual"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function ModelPage({ experiment }: { experiment: Experiment }) {
  if (experiment.result.status !== "ok")
    return (
      <p className="notice">Dados insuficientes. {experiment.result.reason}</p>
    );
  const { model } = experiment.result;
  return (
    <>
      <section className="panel">
        <h2>Estimativa de alta em {model.horizon} pregões</h2>
        <div className="large">
          {model.forecast === null
            ? "Dados insuficientes"
            : percent(model.forecast)}
        </div>
        <p>
          Estimativa após o fechamento de {day(model.forecast_date)}. Não é
          resultado realizado nem recomendação.
        </p>
        <p>
          Uma estimativa de 60% significa que, entre casos semelhantes, o modelo
          espera observar cerca de seis altas em dez. Isso não garante esse
          resultado em um caso individual.
        </p>
        <p>
          Entradas disponíveis no fechamento: retornos de 1, 5 e 20 pregões,
          volatilidade de 20 pregões e volume em relação à média de 20 pregões.
        </p>
      </section>
      <section className="panel">
        <h2>Teste final fora da amostra</h2>
        <p>
          {model.train_n} observações de treino. A referência ingênua usa a
          frequência de alta no treino ({percent(model.naive)}). Brier menor é
          melhor; AUC mede a capacidade de ordenar altas e baixas.
        </p>
        <MetricsTable
          periods={[
            { ...model.test, from: model.test_from, to: model.test_to },
          ]}
        />
        <h3>Desempenho por trecho do teste</h3>
        <MetricsTable periods={model.periods} />
        <h3>Calibração no teste</h3>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Amostras</th>
                <th>Probabilidade média</th>
                <th>Frequência observada</th>
              </tr>
            </thead>
            <tbody>
              {model.test.calibration.map((group) => (
                <tr key={group.predicted}>
                  <td>{group.n}</td>
                  <td>{percent(group.predicted)}</td>
                  <td>{percent(group.observed)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Validação progressiva no desenvolvimento</h3>
        <MetricsTable periods={model.folds} />
      </section>
    </>
  );
}

function Trades({ portfolio }: { portfolio: Portfolio }) {
  return (
    <div className="scroll">
      <table>
        <thead>
          <tr>
            <th>Pregão</th>
            <th>Operação simulada</th>
            <th>Execução</th>
            <th>Preço</th>
            <th>Quantidade</th>
            <th>Custo</th>
            <th>Caixa</th>
          </tr>
        </thead>
        <tbody>
          {portfolio.trades.map((trade, index) => (
            <tr key={index}>
              <td>{day(trade.date)}</td>
              <td>{trade.side}</td>
              <td>{trade.timing}</td>
              <td>{money(trade.price)}</td>
              <td>{number(trade.units, 4)}</td>
              <td>{money(trade.cost)}</td>
              <td>{money(trade.cash)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {!portfolio.trades.length && <p>Nenhuma operação no período.</p>}
    </div>
  );
}

function Comparison({ experiment }: { experiment: Experiment }) {
  const [referenceTrades, setReferenceTrades] = useState(false);
  const { result, parameters } = experiment;
  if (result.status !== "ok")
    return <p className="notice">Dados insuficientes. {result.reason}</p>;
  const { strategy, reference } = result;
  const metrics = [
    ["Saldo final", money(strategy.balance), money(reference.balance)],
    [
      "Pior queda acumulada",
      percent(strategy.drawdown),
      percent(reference.drawdown),
    ],
    ["Custos simulados", money(strategy.cost), money(reference.cost)],
    ["Operações simuladas", strategy.trades.length, reference.trades.length],
    [
      "Tempo em posição",
      percent(strategy.exposure),
      percent(reference.exposure),
    ],
  ];
  return (
    <>
      <section className="verdict">
        <div className="eyebrow">
          Resultado realizado na simulação · fora da amostra
        </div>
        <h2>
          {result.net_delta > 0
            ? "A estratégia superou comprar e manter."
            : result.net_delta < 0
              ? "A estratégia não superou comprar e manter."
              : "A estratégia empatou com comprar e manter."}
        </h2>
        <p>
          {day(result.from)} – {day(result.to)} · {sign(result.net_delta)} após
          custos. Diferença sem custos: {sign(result.gross_delta)}.
        </p>
        {result.gross_delta > 0 && result.net_delta <= 0 && (
          <strong>Os custos eliminaram a vantagem aparente.</strong>
        )}
      </section>
      <div className="cards">
        {[
          [strategy.return, "Estratégia do modelo"],
          [reference.return, "Comprar e manter"],
        ].map(([value, label]) => (
          <section className="panel card" key={label}>
            <h3>{label}</h3>
            <div className="large">{percent(Number(value))}</div>
            <p>Retorno líquido</p>
          </section>
        ))}
        <section className="panel card">
          <h3>Diferença líquida</h3>
          <div className="large">{sign(result.net_delta)}</div>
          <p>Estratégia menos referência</p>
        </section>
      </div>
      <section className="panel">
        <h2>Evolução do patrimônio</h2>
        <Chart
          label="Patrimônio diário das carteiras fictícias"
          format={money}
          series={[
            { label: "Estratégia", points: strategy.equity, color: teal },
            {
              label: "Comprar e manter",
              points: reference.equity,
              color: blue,
              dashed: true,
            },
          ]}
        />
        <p>
          As duas carteiras começam com {money(parameters.capital)} e usam taxa
          de {number(parameters.fee_bps, 0)} pb e slippage de{" "}
          {number(parameters.slip_bps, 0)} pb por operação. O sinal usa limiar
          de {percent(parameters.threshold)} e só é executado na abertura
          seguinte.
        </p>
      </section>
      <section className="panel">
        <h2>Carteiras fictícias</h2>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Métrica</th>
                <th>Estratégia</th>
                <th>Comprar e manter</th>
              </tr>
            </thead>
            <tbody>
              {metrics.map(([label, active, passive]) => (
                <tr key={label}>
                  <td>{label}</td>
                  <td>{active}</td>
                  <td>{passive}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <h3>Histórico de operações simuladas</h3>
        <label>
          <input
            type="checkbox"
            checked={referenceTrades}
            onChange={(e) => setReferenceTrades(e.target.checked)}
          />{" "}
          Mostrar operações de comprar e manter
        </label>
        <Trades portfolio={referenceTrades ? reference : strategy} />
      </section>
    </>
  );
}

function Quotes({ url }: { url: string }) {
  const quotes = useApi<Quote[]>(url);
  const [full, setFull] = useState(false);
  if (quotes.state !== "ok") return <Status load={quotes} />;
  const rows = full ? quotes.data : quotes.data.slice(-120);
  if (!rows.length) return <p className="notice">Sem cotações.</p>;
  return (
    <section className="panel">
      <h2>Preço e volume diário</h2>
      <p>
        Cobertura do arquivo: {day(quotes.data[0].day)} a{" "}
        {day(quotes.data.at(-1)!.day)}.
      </p>
      <label>
        <input
          type="checkbox"
          checked={full}
          onChange={(event) => setFull(event.target.checked)}
        />{" "}
        Mostrar todo o histórico (em vez dos últimos 120 pregões)
      </label>
      <h3>Fechamento</h3>
      <Chart
        label="Fechamento diário"
        format={money}
        series={[
          {
            label: "Fechamento",
            color: teal,
            points: rows.map((row) => ({ date: row.day, value: row.close })),
          },
        ]}
      />
      <h3>Volume negociado</h3>
      <Chart
        label="Volume diário"
        bars
        format={(value) => number(value, 0)}
        series={[
          {
            label: "Volume",
            color: blue,
            points: rows.map((row) => ({ date: row.day, value: row.volume })),
          },
        ]}
      />
    </section>
  );
}

function Dashboard({ asset }: { asset: Asset }) {
  const [tab, setTab] = useState<(typeof tabs)[number]>("Comparação");
  const [chosen, setChosen] = useState("");
  const base = "/api/assets/" + encodeURIComponent(asset.id);
  const experiments = useApi<Experiment[]>(
    base + "/experiments?mode=" + asset.mode,
  );
  const list = experiments.state === "ok" ? experiments.data : [];
  const selected =
    list.find((experiment) => experiment.id === chosen) ?? list[0];
  const p = asset.provenance;
  return (
    <>
      <header className="heading">
        <div>
          <div className="eyebrow">
            {asset.mode === "demo"
              ? "Ativo fictício · dados sintéticos"
              : "Pesquisa local · dados históricos"}
          </div>
          <h1>{asset.symbol}</h1>
          <p>
            {p.source} · Atualizado em {day(p.imported_at)}
          </p>
        </div>
        {!!list.length && (
          <label>
            Experimento{" "}
            <select
              value={selected.id}
              onChange={(e) => setChosen(e.target.value)}
            >
              {list.map((exp) => (
                <option key={exp.id} value={exp.id}>
                  {day(exp.created_at)} · {exp.id.slice(0, 8)}
                </option>
              ))}
            </select>
          </label>
        )}
      </header>
      <nav className="tabs" aria-label="Seções do ativo">
        {tabs.map((name) => (
          <button
            key={name}
            aria-pressed={tab === name}
            onClick={() => setTab(name)}
          >
            {name}
          </button>
        ))}
      </nav>
      {tab === "Cotações" ? (
        <Quotes url={base + "/quotes?mode=" + asset.mode} />
      ) : experiments.state !== "ok" ? (
        <Status load={experiments} />
      ) : !selected ? (
        <p className="notice">Nenhum experimento registrado para esta série.</p>
      ) : tab === "Modelo" ? (
        <ModelPage experiment={selected} />
      ) : (
        <Comparison experiment={selected} />
      )}
      <details className="panel">
        <summary>Origem e reprodução</summary>
        <p>
          {p.source} · {day(p.source_date)} · {p.format}
        </p>
        <p>
          Base de preço:{" "}
          {{ raw: "bruta", adjusted: "ajustada", synthetic: "sintética" }[
            p.price_basis
          ] ?? p.price_basis}
          . Não é retorno total. Termos: {p.terms}. Redistribuição:{" "}
          {
            {
              allowed: "permitida",
              forbidden: "proibida",
              unknown: "não confirmada",
            }[p.redistribution]
          }
          .
        </p>
        <p>
          SHA-256: <code>{p.sha256}</code>
        </p>
        {selected && (
          <p>
            Experimento <code>{selected.id}</code> · revisão{" "}
            <code>{selected.parameters.revision}</code>
          </p>
        )}
      </details>
    </>
  );
}

function App() {
  const [mode, setMode] = useState<Mode>("demo");
  const [active, setActive] = useState("");
  const assets = useApi<Asset[]>("/api/assets?mode=" + mode);
  const list = assets.state === "ok" ? assets.data : [];
  const selected = list.find((asset) => asset.id === active) ?? list[0];
  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <span className="mark" aria-hidden="true">
            ◉
          </span>
          <div>
            Radar Quant<small>LABORATÓRIO QUANTITATIVO</small>
          </div>
        </div>
        <label htmlFor="mode">Ambiente</label>
        <select
          id="mode"
          value={mode}
          onChange={(event) => {
            setMode(event.target.value as Mode);
            setActive("");
          }}
        >
          <option value="demo">Demonstração sintética</option>
          <option value="local">Pesquisa local</option>
        </select>
        <nav className="assets" aria-label="Ativos">
          <h2>Ativos</h2>
          {list.map((asset) => (
            <button
              key={asset.id}
              onClick={() => setActive(asset.id)}
              aria-current={selected?.id === asset.id ? "true" : undefined}
            >
              {asset.symbol}
              {list.filter((other) => other.symbol === asset.symbol).length >
                1 && <small>{asset.provenance.sha256.slice(0, 8)}</small>}
            </button>
          ))}
        </nav>
        <p className="sidebar-note">
          {mode === "demo"
            ? "Ativos fictícios e carteira simulada. Nenhuma ordem real."
            : "Dados históricos importados. Uso local, sem sinais públicos."}
        </p>
      </aside>
      <main>
        {selected ? (
          <Dashboard key={selected.id} asset={selected} />
        ) : (
          <>
            <h1>
              {mode === "demo" ? "Demonstração sintética" : "Pesquisa local"}
            </h1>
            {assets.state !== "ok" ? (
              <Status load={assets} />
            ) : (
              <p className="notice">Nenhuma série neste ambiente.</p>
            )}
          </>
        )}
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
