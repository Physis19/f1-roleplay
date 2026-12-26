import { useState } from "react";
import { dia, plural } from "./texto.js";

/** O jogo não diz a que carreira uma temporada pertence: quem escolhe é o jogador. */
export default function TemporadaNova({ corridas, carreiras, aoCriar, aoLigar }) {
  const [escolhida, setEscolhida] = useState("");
  // A mais antiga vem primeiro, para a história ficar em ordem.
  const primeira = corridas.findLast((c) => c.temporada !== null && c.carreira === null);
  if (!primeira) return null;
  const total = corridas.filter((c) => c.temporada === primeira.temporada).length;
  const alvo = carreiras.some((c) => String(c.id) === escolhida) ? escolhida : String(carreiras[0]?.id);
  return (
    <section className="temporada-nova">
      <div>
        <h2>Temporada nova encontrada</h2>
        <p>Começa com {primeira.sessao} em {primeira.pista}, {dia(primeira.data)}, e tem{" "}
          {plural(total, "corrida gravada", "corridas gravadas")}. As próximas corridas dela entram sozinhas
          na carreira que você escolher.</p>
      </div>
      <div className="acoes">
        <button className="principal" onClick={() => aoCriar(primeira.temporada)}>É uma carreira nova</button>
        {carreiras.length > 0 && <>
          <select aria-label="Carreira existente" value={alvo} onChange={(e) => setEscolhida(e.target.value)}>
            {carreiras.map((c) => <option key={c.id} value={c.id}>{c.nome}</option>)}
          </select>
          <button onClick={() => aoLigar(alvo, primeira.temporada)}>É continuação desta</button>
        </>}
      </div>
    </section>
  );
}
