// Constraints de unicidade (evitam duplicação no MERGE)
CREATE CONSTRAINT ON (c:Campeao) ASSERT c.nome IS UNIQUE;
CREATE CONSTRAINT ON (h:Habilidade) ASSERT h.id IS UNIQUE;
CREATE CONSTRAINT ON (cl:Classe) ASSERT cl.nome IS UNIQUE;
CREATE CONSTRAINT ON (r:Rota) ASSERT r.nome IS UNIQUE;
CREATE CONSTRAINT ON (td:TipoDano) ASSERT td.nome IS UNIQUE;
CREATE CONSTRAINT ON (m:Mecanica) ASSERT m.nome IS UNIQUE;

// Índices para acelerar buscas por nome no GraphRAG
CREATE INDEX ON :Campeao(nome);
CREATE INDEX ON :Rota(nome);
CREATE INDEX ON :Mecanica(nome);