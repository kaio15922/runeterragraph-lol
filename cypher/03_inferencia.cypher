MATCH ()-[s:TEM_SINERGIA_COM]->()
WHERE s.origem = "inferencia"
DELETE s;

// Sinergia: um campeão aplica a mecânica que a habilidade do aliado exige (rotas diferentes)
MATCH (fonte:Campeao)-[:TEM_HABILIDADE]->(hab_cc:Habilidade)-[:APLICA]->(mec:Mecanica),
      (aliado:Campeao)-[:TEM_HABILIDADE]->(hab_aliado:Habilidade)
WHERE hab_aliado.exige_mecanica = mec.nome AND fonte <> aliado
MATCH (fonte)-[:JOGA_EM]->(r1:Rota), (aliado)-[:JOGA_EM]->(r2:Rota)
WHERE r1 <> r2
  AND NOT exists((fonte)-[:TEM_SINERGIA_COM]->(aliado))
WITH DISTINCT fonte, aliado, mec, hab_cc, hab_aliado
WITH fonte, aliado, mec, hab_aliado, collect(hab_cc.nome) AS habs
WITH fonte, aliado, mec, hab_aliado,
     reduce(txt = "", n IN habs | CASE WHEN txt = "" THEN n ELSE txt + " / " + n END) AS lista
MERGE (fonte)-[s:TEM_SINERGIA_COM]->(aliado)
SET s.motivo = fonte.nome + " aplica " + mec.nome + " com " + lista + ", habilitando " + hab_aliado.nome + " de " + aliado.nome,
    s.mecanica = mec.nome,
    s.origem = "inferencia";
