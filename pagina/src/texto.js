export const FORMATOS = [["materia", "Matéria"], ["entrevista", "Entrevista"], ["redes", "Redes"]];

export const dia = (data) => data.slice(0, 16).replace(/^(\d+)-(\d+)-(\d+) /, "$3/$2/$1, ");
export const posicao = (n) => (n ? "P" + n : "–");
export const chegada = (c) => (c.terminou ? posicao(c.chegada) : "Fora");
export const plural = (n, um, varios) => `${n} ${n === 1 ? um : varios}`;

const SIGLAS = {
  Catalunha: "CAT", Mônaco: "MON", Montreal: "MTL", Monza: "MZA", Áustria: "AUT", Austin: "AUS",
  "Las Vegas": "LVG", Losail: "LOS",
};
export const sigla = (pista) => SIGLAS[pista]
  || pista.normalize("NFD").replace(/[^a-z]/gi, "").slice(0, 3).toUpperCase();

/** O que falta na temporada: { proxima, faltam: [pistas], quantas }. Sem o save, nada. */
export function restantes(temporada) {
  if (!temporada?.etapas) return null;
  const feitas = Math.max(0, ...temporada.corridas.filter((c) => !c.sprint && c.etapa).map((c) => c.etapa));
  return { feitas, quantas: temporada.etapas - feitas, faltam: temporada.calendario.slice(feitas) };
}
