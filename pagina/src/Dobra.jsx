import { useState } from "react";

const abertas = {}; // continua aberta ao trocar de corrida, para comparar

/** Seção que abre e fecha, com um resumo do que tem dentro. */
export default function Dobra({ titulo, resumo, children }) {
  const [aberta, setAberta] = useState(Boolean(abertas[titulo]));
  return (
    <div className="dobra">
      <h2><button aria-expanded={aberta} onClick={() => setAberta(abertas[titulo] = !aberta)}>
        <span><strong>{titulo}</strong><small>{resumo}</small></span>
        <svg aria-hidden="true" width="16" height="16" viewBox="0 0 16 16"><path d="M2 5l6 6 6-6" /></svg>
      </button></h2>
      {/* Fechado, o conteúdo continua montado, para a altura poder animar nos dois sentidos. */}
      <div className="gaveta" inert={!aberta}><div><div className="dentro">{children}</div></div></div>
    </div>
  );
}
