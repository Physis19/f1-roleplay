import { useState } from "react";
import { api } from "./api.js";
import Dialogo from "./Dialogo.jsx";
import { plural } from "./texto.js";

export default function Apagar({ carreira, total, antes, aoFechar, aoApagar }) {
  const [confirmacao, setConfirmacao] = useState("");
  const [erro, setErro] = useState("");

  async function apagar(e) {
    e.preventDefault();
    try {
      await antes();
      await api(`carreiras/${carreira.id}/apagar`, { confirmacao });
      aoApagar();
    } catch (falha) { setErro(falha.message); }
  }

  return (
    <Dialogo titulo="Apagar carreira" aoFechar={aoFechar}>
      <form onSubmit={apagar}>
        <p>Isso apaga "{carreira.nome}", o perfil, as notas, os textos e todas as corridas gravadas ou importadas
          dela, com{" "}{plural(total, "corrida", "corridas")}. Não dá para desfazer. Para só tirar da frente, use Arquivar.</p>
        <label className="campo">Digite o nome da carreira para confirmar
          <input autoComplete="off" value={confirmacao} onChange={(e) => setConfirmacao(e.target.value)} /></label>
        {erro && <p className="erro" role="alert">{erro}</p>}
        <div className="acoes fim">
          <button type="button" onClick={aoFechar}>Cancelar</button>
          <button className="principal destruir">Apagar para sempre</button>
        </div>
      </form>
    </Dialogo>
  );
}
