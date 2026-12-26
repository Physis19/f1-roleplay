export async function api(caminho, corpo) {
  let resposta;
  try {
    resposta = await fetch("/api/" + caminho, corpo === undefined ? {} : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(corpo),
    });
  } catch {
    throw new Error("A página perdeu contato com o programa. Abra o pagina.bat de novo.");
  }
  const dados = await resposta.json();
  if (!resposta.ok) throw new Error(dados.erro);
  return dados;
}
