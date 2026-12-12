// Regras de inferência (rodadas pela ETL após a carga; também podem ser
// coladas no Memgraph Lab). Idempotente: apaga só o que ela mesma gerou.

// 1. Remove sinergias inferidas anteriormente
MATCH ()-[s:TEM_SINERGIA_COM]->()
WHERE s.origem = "inferencia"
DELETE s;

// 2. Sinergia por mecânica exigida
//    Se uma habilidade do aliado exige uma mecânica (ex.: Último Suspiro do
//    Yasuo exige Knock-up) e outro campeão aplica essa mecânica, cria
//    (fonte)-[:TEM_SINERGIA_COM {motivo}]->(aliado).
//    Os dois precisam poder jogar em rotas diferentes (senão não estariam
//    no mesmo time, ex.: dois campeões só de Meio).
MATCH (fonte:Campeao)-[:TEM_HABILIDADE]->(hab_cc:Habilidade)-[:APLICA]->(mec:Mecanica),
      (aliado:Campeao)-[:TEM_HABILIDADE]->(hab_aliado:Habilidade)
WHERE hab_aliado.exige_mecanica = mec.nome AND fonte <> aliado
MATCH (fonte)-[:JOGA_EM]->(r1:Rota), (aliado)-[:JOGA_EM]->(r2:Rota)
WHERE r1 <> r2
WITH DISTINCT fonte, aliado, mec, hab_cc, hab_aliado
WITH fonte, aliado, mec, hab_aliado, collect(hab_cc.nome) AS habs
WITH fonte, aliado, mec, hab_aliado,
     reduce(txt = "", n IN habs | CASE WHEN txt = "" THEN n ELSE txt + " / " + n END) AS lista
MERGE (fonte)-[s:TEM_SINERGIA_COM]->(aliado)
SET s.motivo = fonte.nome + " aplica " + mec.nome + " com " + lista + ", habilitando " + hab_aliado.nome + " de " + aliado.nome,
    s.mecanica = mec.nome,
    s.origem = "inferencia";
