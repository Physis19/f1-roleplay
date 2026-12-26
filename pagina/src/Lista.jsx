import { useState } from "react";
import { chegada, dia, restantes } from "./texto.js";

function Item({ corrida: c, aberta, aoAbrir }) {
  const origem = (c.refeita ? "Refeita depois no jogo" : c.modo ? "Gravada" : "Do save")
    + (c.tem_notas ? ", com notas" : "");
  return (
    <li>
      <button className="item" aria-current={aberta} onClick={() => aoAbrir(c.id)}>
        <span className="etapa">{c.momento?.[1]}</span>
        <span className="nome">
          <strong>{c.pista}</strong>
          {(c.sessao === "Sprint" || !c.momento) &&
            <small>{c.sessao}{!c.momento && c.data ? `, ${dia(c.data)}` : ""}</small>}
          <small>{c.momento || !c.modo ? origem : c.modo + (c.tem_notas ? ", com notas" : "")}</small>
        </span>
        <span className="pos">{chegada(c)}</span>
      </button>
    </li>
  );
}

function Faltam({ temporada }) {
  const [abertas, setAbertas] = useState(false);
  const resto = restantes(temporada);
  if (!resto?.quantas) return null;
  // Carreira importada antes de a página conhecer o calendário só sabe quantas faltam.
  if (!resto.faltam.length)
    return <p className="faltam">{resto.quantas === 1 ? "Falta 1 etapa." : `Faltam ${resto.quantas} etapas.`}{" "}
      Importe do save de novo para ver o calendário.</p>;
  return (
    <div className="faltam">
      <p>Próxima: <strong>{resto.faltam[0]}</strong></p>
      {resto.quantas > 1 && <button className="link" aria-expanded={abertas} onClick={() => setAbertas(!abertas)}>
        {abertas ? "Esconder as que faltam" : `Ver as ${resto.quantas} que faltam`}</button>}
      {abertas && <ol start={resto.feitas + 1}>{resto.faltam.map((p, i) => <li key={i}>{p}</li>)}</ol>}
    </div>
  );
}

/** As corridas da carreira, da mais nova à mais antiga; também serve de calendário. */
export default function Lista({ corridas, aberta, temporadas, aoAbrir, aoCriar }) {
  const [mudadas, setMudadas] = useState({}); // temporadas que o jogador abriu ou fechou
  const grupos = [];
  for (const c of corridas) {
    const numero = c.momento?.[0] ?? null;
    if (grupos.at(-1)?.numero !== numero) grupos.push({ numero, corridas: [] });
    grupos.at(-1).corridas.push(c);
  }
  const doPainel = (numero) => numero && temporadas?.find((t) => t.numero === numero);
  return (
    <nav className="lista" aria-label="Corridas">
      <div className="rolagem">
        {grupos.map((g, i) => {
          const temporada = doPainel(g.numero);
          const mostra = g.numero === null || (mudadas[g.numero]
            ?? (i === 0 || g.corridas.some((c) => c.id === aberta)));
          return (
            <section key={i}>
              {g.numero !== null && <h2>
                <button className="grupo" aria-expanded={mostra}
                  onClick={() => setMudadas({ ...mudadas, [g.numero]: !mostra })}>
                  Temporada {g.numero}
                  <small>{temporada?.etapas ? `${restantes(temporada).feitas} de ${temporada.etapas}` : ""}</small>
                </button></h2>}
              {mostra && <ul>{g.corridas.map((c) =>
                <Item key={c.id} corrida={c} aberta={c.id === aberta} aoAbrir={aoAbrir} />)}</ul>}
              {i === 0 && temporada === temporadas?.at(-1) && <Faltam temporada={temporada} />}
            </section>
          );
        })}
      </div>
      <button onClick={aoCriar}>Nova carreira</button>
    </nav>
  );
}
