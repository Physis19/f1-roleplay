import Dobra from "./Dobra.jsx";
import Escrever from "./Escrever.jsx";
import Rastros from "./Rastros.jsx";
import { chegada, dia, plural, posicao } from "./texto.js";

const SEMPRE_VISIVEIS = ["Resultado", "Campeonato"];
const VOLTAS = "Volta a volta"; // vira tabela

export function Secoes({ secoes }) {
  return secoes.map(([titulo, itens]) => (
    <div className="secao" key={titulo}>
      <h3>{titulo}</h3>
      {itens.map((texto, i) => <p key={i}>{texto}</p>)}
    </div>));
}

function Voltas({ voltas }) {
  const pneus = voltas.map((v) => v.pneu).filter((p, i, todos) => p !== todos[i - 1]);
  const paradas = voltas.filter((v) => v.pit).length;
  return (
    <Dobra titulo={VOLTAS} resumo={`${plural(voltas.length, "volta", "voltas")}, `
      + `${plural(paradas, "parada", "paradas")}, ${pneus.join(" e depois ")}`}>
      <div className="tabela" tabIndex="0" role="region" aria-label={VOLTAS}>
        <table>
          <thead><tr><th scope="col">Volta</th><th scope="col">Posição</th><th scope="col">Tempo</th>
            <th scope="col">Pneu</th></tr></thead>
          <tbody>{voltas.map((v) => (
            <tr key={v.volta}><td>{v.volta}</td><td><strong>{posicao(v.posicao)}</strong></td><td>{v.tempo}</td>
              <td>{v.pneu}{v.pit && ", entrou no pit"}</td></tr>))}</tbody>
        </table>
      </div>
    </Dobra>
  );
}

function Fatos({ corrida: c }) {
  const fixas = SEMPRE_VISIVEIS.flatMap((titulo) => c.secoes.filter(([t]) => t === titulo));
  const outras = c.secoes.filter(([t]) => !SEMPRE_VISIVEIS.includes(t) && t !== VOLTAS);
  const balanco = c.memoria.find(([titulo]) => titulo.startsWith("Balanço"));
  return (
    <div className="colunas fatos entra">
      <section aria-label="Resumo da corrida">
        <Secoes secoes={fixas} />
        {!c.gravada && <Secoes secoes={[["Só o resultado, do save",
          ["Disputas, toques e clima não foram gravados. Suas notas contam ainda mais aqui."]]]} />}
      </section>
      <section aria-label="Detalhes da corrida">
        {c.voltas.length > 0 && <Voltas voltas={c.voltas} />}
        {outras.map(([titulo, itens]) => (itens.length === 1
          ? <div className="dobra unica" key={titulo}><h2>{titulo}</h2><p>{itens[0]}</p></div>
          : <Dobra key={titulo} titulo={titulo} resumo={`${itens[0]} (mais ${itens.length - 1})`}>
              {itens.map((texto, i) => <p key={i}>{texto}</p>)}</Dobra>))}
        {c.memoria.length > 0 && <Dobra titulo="Memória da carreira"
          resumo={balanco ? balanco[1][0] : "O que veio antes desta corrida"}>
          <Secoes secoes={c.memoria} /></Dobra>}
      </section>
    </div>
  );
}

export default function Corrida({ corrida: c, notas, aba, aoMudarAba, carreira, avisar, aoMudarTextos }) {
  const detalhe = [
    `${c.piloto}, ${c.equipe}`, c.sessao,
    c.momento && `Temporada ${c.momento[0]}, etapa ${c.momento[1]}`, c.data && dia(c.data),
    !c.gravada && "Só o resultado, do save",
  ].filter(Boolean).join(". ");
  return (
    <>
      <header className="faixa">
        <Rastros />
        <div key={c.id} className="entra">
          <div><h1>{c.pista}</h1><p>{detalhe}.</p></div>
          <p className="placar"><span>{c.largada ? `Largou em P${c.largada}` : "Largada desconhecida"}</span>{" "}
            <strong>{chegada(c)}</strong></p>
        </div>
      </header>
      <div className="abas" role="group" aria-label="O que mostrar">
        {[["corrida", "A corrida"], ["escrever", "Escrever"]].map(([id, nome]) => (
          <button key={id} aria-pressed={aba === id} onClick={() => aoMudarAba(id)}>{nome}</button>))}
      </div>
      {aba === "corrida" ? <Fatos key={c.id} corrida={c} />
        : <Escrever corrida={c} notas={notas} carreira={carreira} avisar={avisar} aoMudarTextos={aoMudarTextos} />}
    </>
  );
}
