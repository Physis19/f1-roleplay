import { useState } from "react";
import Grafico from "./Grafico.jsx";
import Rastros from "./Rastros.jsx";
import { chegada, plural, restantes, sigla } from "./texto.js";

const nomeDa = (t, i) => (t.numero ? `Temporada ${t.numero}` : `${i + 1}ª temporada gravada`);

function numeros(t) {
  const principais = t.corridas.filter((c) => !c.sprint); // vitórias e pódios não contam a sprint
  const ate = (limite) => principais.filter((c) => c.terminou && c.chegada <= limite).length;
  const largadas = principais.map((c) => c.largada).filter(Boolean);
  const media = largadas.reduce((soma, n) => soma + n, 0) / largadas.length;
  return {
    corridas: principais.length, vitorias: ate(1), podios: ate(3),
    nosPontos: principais.filter((c) => c.pontos > 0).length,
    abandonos: principais.filter((c) => !c.terminou).length,
    largada: largadas.length ? "P" + media.toFixed(1).replace(".", ",") : "–",
    posicao: t.campeonato.findIndex((p) => p.eu) + 1,
    pontos: t.campeonato.find((p) => p.eu)?.pontos ?? t.corridas.reduce((soma, c) => soma + c.pontos, 0),
  };
}

/** "um ponto à frente de Leclerc": a distância para quem está logo atrás ou, em último, à frente. */
function distancia({ campeonato }, posicao) {
  if (!posicao || campeonato.length < 2) return "";
  const eu = campeonato[posicao - 1];
  const outro = campeonato[posicao] || campeonato[posicao - 2];
  const pontos = Math.abs(eu.pontos - outro.pontos);
  if (!pontos) return `, empate em pontos com ${outro.piloto}`;
  return `, ${pontos === 1 ? "um ponto" : `${pontos} pontos`} ${campeonato[posicao] ? "à frente" : "atrás"} de ${outro.piloto}`;
}

function Classificacao({ campeonato, posicao }) {
  const [todos, setTodos] = useState(false);
  const lista = campeonato.map((p, i) => ({ ...p, lugar: i + 1 }))
    .filter((p) => todos || p.lugar <= (posicao > 6 ? 5 : 6) || p.eu);
  return (
    <div className="classificacao entra">
      <table>
        <thead><tr><th scope="col">Pos.</th><th scope="col">Piloto</th><th scope="col">Pontos</th><th scope="col">Líder</th></tr></thead>
        <tbody>{lista.map((p) => (
          <tr key={p.lugar} className={p.eu ? "eu" : ""}><td>{p.lugar}</td><th scope="row">{p.piloto}</th><td>{p.pontos}</td>
            <td>{p.lugar === 1 ? "líder" : `−${campeonato[0].pontos - p.pontos}`}</td></tr>))}</tbody>
      </table>
      {campeonato.length > 6 && <button className="link" aria-expanded={todos} onClick={() => setTodos(!todos)}>
        {todos ? "Ver só os primeiros" : `Ver os ${campeonato.length} pilotos`}</button>}
    </div>
  );
}

function Fita({ temporada, aoAbrir }) {
  const resto = restantes(temporada);
  return (
    <div>
      <ol className="fita" aria-label="Resultados da temporada">
        {temporada.corridas.map((c) => (
          <li key={c.id}><button className={!c.sprint && c.terminou && c.chegada <= 3 ? "podio" : ""} onClick={() => aoAbrir(c.id)}
            aria-label={`Abrir ${c.pista}${c.sprint ? ", sprint" : ""}: ${chegada(c)}`} title={c.pista}>
            <small>{sigla(c.pista)}{c.sprint && " S"}</small><strong>{chegada(c)}</strong></button></li>))}
        {resto?.faltam.map((pista, i) => (
          <li key={"falta" + i} className={i ? "falta" : "falta proxima"} title={pista}>
            <small aria-label={pista}>{sigla(pista)}</small>{!i && <strong>Próxima</strong>}</li>))}
      </ol>
      <p className="legenda">Em azul, os pódios. Clique em uma corrida para abrir.
        {temporada.corridas.some((c) => c.sprint) && " S marca as sprints."}</p>
    </div>
  );
}

function Duelo({ companheiro: c, piloto }) {
  const linhas = [["Chegada", c.corridas], ["Classificação", c.classificacoes]].filter(([, [a, b]]) => a + b);
  return (
    <section>
      <h2>Contra o companheiro de equipe</h2>
      {linhas.map(([nome, [meu, dele]]) => (
        <div className="duelo" key={nome}>
          <p><strong>{piloto} {meu}</strong><span>{nome}</span><strong>{c.piloto} {dele}</strong></p>
          <div><i style={{ flexGrow: meu }} /><i style={{ flexGrow: dele }} /></div>
        </div>))}
    </section>
  );
}

function Rivais({ rivais }) {
  const partes = (r) => [r.disputas && `disputas em ${plural(r.disputas, "corrida", "corridas")}`,
    r.toques && `toques em ${plural(r.toques, "corrida", "corridas")}`].filter(Boolean).join(", ");
  return (
    <section>
      <h2>Rivais nas corridas gravadas</h2>
      {rivais.length ? <ul className="rivais">{rivais.slice(0, 5).map((r) =>
        <li key={r.piloto}><strong>{r.piloto}</strong><span>{partes(r)}</span></li>)}</ul>
        : <p className="suave">Nenhuma disputa ou toque gravado nesta temporada.</p>}
    </section>
  );
}

function Temporadas({ temporadas, escolhida, aoEscolher }) {
  return (
    <section>
      <h2>Todas as temporadas</h2>
      <div className="tabela"><table>
        <thead><tr><th scope="col">Temporada</th><th scope="col">Equipe</th><th scope="col">Campeonato</th>
          <th scope="col">Pontos</th><th scope="col">Vitórias</th><th scope="col">Pódios</th></tr></thead>
        <tbody>{temporadas.map((t, i) => {
          const n = numeros(t);
          return (
            <tr key={i}><th scope="row"><button className="link" aria-current={i === escolhida}
              onClick={() => aoEscolher(i)}>{nomeDa(t, i)}</button></th>
              <td>{t.equipes.join(" e ")}</td><td>{n.posicao ? "P" + n.posicao : "–"}</td><td>{n.pontos}</td>
              <td>{n.vitorias}</td><td>{n.podios}</td></tr>);
        })}</tbody>
      </table></div>
    </section>
  );
}

/** A carreira por inteiro, uma temporada de cada vez. */
export default function Carreira({ avulsas, temporadas, aoAbrir }) {
  const [escolhida, setEscolhida] = useState(null);
  if (!temporadas) return <main className="vazio"><p role="status">Lendo a carreira…</p></main>;
  if (!temporadas.length)
    return (
      <main className="vazio">
        <h1>{avulsas ? "Corridas avulsas não têm carreira" : "Nenhuma corrida nesta carreira"}</h1>
        <p>{avulsas ? "Escolha uma carreira no topo da página para ver a temporada dela."
          : "Grave uma corrida ou importe do save para ver a temporada aqui."}</p>
      </main>);

  const indice = escolhida ?? temporadas.length - 1;
  const t = temporadas[indice];
  const n = numeros(t);
  const doCampeonato = t.campeonato_corridas.map((id) => t.corridas.find((c) => c.id === id));
  const ultima = doCampeonato.at(-1);
  return (
    <main className="carreira">
      <header className="faixa alta">
        <Rastros alto />
        <div>
          <div>
            {temporadas.length > 1 && <select aria-label="Temporada" value={indice}
              onChange={(e) => setEscolhida(Number(e.target.value))}>
              {temporadas.map((x, i) => <option key={i} value={i}>{nomeDa(x, i)}</option>)}</select>}
            <div key={indice} className="entra">
              <div className="gigante">{n.posicao ? "P" + n.posicao : n.pontos}</div>
              <h1>{t.piloto}{distancia(t, n.posicao)}</h1>
              <p>{n.posicao ? plural(n.pontos, "ponto", "pontos") : "pontos somados"} {t.numero
                ? `na temporada ${t.numero}` : "nas corridas gravadas"}, com a {t.equipes.join(" e a ")}</p>
              {ultima && ultima !== t.corridas.at(-1) &&
                <p>Classificação até {ultima.pista}. Importe do save para atualizar.</p>}
              {!t.campeonato.length && <p>Importe do save para ver a classificação do campeonato.</p>}
            </div>
          </div>
          {t.campeonato.length > 0 && <Classificacao key={indice} campeonato={t.campeonato} posicao={n.posicao} />}
        </div>
      </header>
      <div className="blocos">
        <div key={indice} className="da-temporada">
          <Fita temporada={t} aoAbrir={aoAbrir} />
          <dl className="numeros">{[
            [n.corridas, n.corridas === 1 ? "corrida" : "corridas"], [n.vitorias, n.vitorias === 1 ? "vitória" : "vitórias"],
            [n.podios, n.podios === 1 ? "pódio" : "pódios"], [n.nosPontos, n.nosPontos === 1 ? "vez nos pontos" : "vezes nos pontos"],
            [n.abandonos, n.abandonos === 1 ? "abandono" : "abandonos"], [n.largada, "largada média"],
          ].map(([valor, nome]) => <div key={nome}><dt>{nome}</dt><dd>{valor}</dd></div>)}</dl>
          {doCampeonato.length > 1 && <Grafico campeonato={t.campeonato} corridas={doCampeonato} />}
          <div className="pares">
            {t.companheiro && <Duelo companheiro={t.companheiro} piloto={t.piloto} />}
            <Rivais rivais={t.rivais} />
          </div>
        </div>
        {temporadas.length > 1 && <Temporadas temporadas={temporadas} escolhida={indice}
          aoEscolher={(i) => { setEscolhida(i); scrollTo({ top: 0 }); }} />}
      </div>
    </main>
  );
}
