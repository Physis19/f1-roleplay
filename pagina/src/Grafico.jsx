import { useState } from "react";
import Dobra from "./Dobra.jsx";
import { sigla } from "./texto.js";

const [L, A] = [1100, 300]; // tamanho do desenho
const [ESQ, DIR, TOPO, BASE] = [40, 970, 12, 268];
const ESPACO = 17; // entre os nomes no fim das linhas

/** Pontos acumulados: o jogador em destaque e os primeiros do campeonato em cinza. */
export default function Grafico({ campeonato, corridas }) {
  const [em, setEm] = useState(null); // corrida sob o ponteiro
  const linhas = campeonato.filter((p, i) => p.eu || i < 5);
  const n = corridas.length;
  const teto = Math.max(...linhas.map((p) => p.pontos), 1);
  const passo = [5, 10, 25, 50, 100, 200].find((p) => teto / p <= 5) || 500;
  const x = (i) => ESQ + (i * (DIR - ESQ)) / (n - 1);
  const y = (v) => BASE - (v * (BASE - TOPO)) / teto;
  const marcas = Array.from({ length: Math.floor(teto / passo) + 1 }, (_, i) => i * passo);
  const cada = Math.ceil(n / 16); // temporada longa: nem toda corrida cabe no eixo
  const rotulo = (c) => sigla(c.pista) + (c.sprint ? " S" : "");

  // Afasta os nomes que cairiam um sobre o outro, sem sair do desenho.
  const nomes = linhas.map((p) => ({ ...p, y: y(p.pontos) })).sort((a, b) => a.y - b.y);
  nomes.forEach((p, i) => { if (i) p.y = Math.max(p.y, nomes[i - 1].y + ESPACO); });
  const sobra = Math.max(0, nomes.at(-1).y - BASE);
  nomes.forEach((p) => { p.y -= sobra; });

  function apontar(e) {
    const caixa = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - caixa.left) / caixa.width) * L;
    setEm(Math.min(n - 1, Math.max(0, Math.round(((px - ESQ) * (n - 1)) / (DIR - ESQ)))));
  }

  const tracado = (p) => p.evolucao.map((v, i) => `${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  return (
    <section className="pontos">
      <h2>Pontos, corrida por corrida</h2>
      <div className="grafico">
        <div className="desenho">
          <svg viewBox={`0 0 ${L} ${A}`} role="img" onPointerMove={apontar} onPointerLeave={() => setEm(null)}
            aria-label={`Pontos acumulados. No fim: ${linhas.map((p) => `${p.piloto} ${p.pontos}`).join(", ")}.`}>
            {marcas.map((v) => <g key={v}><line x1={ESQ} x2={DIR} y1={y(v)} y2={y(v)} />
              <text x={ESQ - 10} y={y(v) + 4} textAnchor="end">{v}</text></g>)}
            {corridas.map((c, i) => i % cada === 0 &&
              <text key={c.id} x={x(i)} y={A - 8} textAnchor="middle">{rotulo(c)}</text>)}
            {em !== null && <line className="mira" x1={x(em)} x2={x(em)} y1={TOPO} y2={BASE} />}
            {linhas.toSorted((a, b) => a.eu - b.eu).map((p) =>
              <polyline key={p.piloto} className={p.eu ? "eu" : ""} pathLength="1" points={tracado(p)} />)}
            {linhas.filter((p) => p.eu).map((p) =>
              <circle key={p.piloto} cx={x(em ?? n - 1)} cy={y(p.evolucao[em ?? n - 1])} r="5" />)}
            {nomes.map((p) => <text key={p.piloto} className={p.eu ? "eu" : ""} x={DIR + 12} y={p.y + 4}>{p.piloto}</text>)}
          </svg>
          {em !== null && <div className="balao" style={{ left: `${(x(em) / L) * 100}%`,
            transform: `translateX(${em > n / 2 ? "calc(-100% - 12px)" : "12px"})` }}>
            <strong>{corridas[em].pista}{corridas[em].sprint && ", sprint"}</strong>
            {linhas.toSorted((a, b) => b.evolucao[em] - a.evolucao[em]).map((p) =>
              <span key={p.piloto} className={p.eu ? "eu" : ""}>{p.piloto}<b>{p.evolucao[em]}</b></span>)}
          </div>}
        </div>
      </div>
      <Dobra titulo="Ver em tabela" resumo="Os mesmos pontos, em números">
        <div className="tabela" tabIndex="0" role="region" aria-label="Pontos em tabela">
          <table>
            <thead><tr><th scope="col">Corrida</th>{linhas.map((p) => <th scope="col" key={p.piloto}>{p.piloto}</th>)}</tr></thead>
            <tbody>{corridas.map((c, i) => <tr key={c.id}><th scope="row">{c.pista}{c.sprint && ", sprint"}</th>
              {linhas.map((p) => <td key={p.piloto}>{p.evolucao[i]}</td>)}</tr>)}</tbody>
          </table>
        </div>
      </Dobra>
    </section>
  );
}
