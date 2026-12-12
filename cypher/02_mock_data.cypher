// 1. Domínios fixos (Rotas, Classes, Tipos de Dano e Mecânicas)
UNWIND ["Selva", "Meio"] AS rota_nome
MERGE (:Rota {nome: rota_nome});

UNWIND ["Lutador", "Assassino", "Tanque", "Mago"] AS classe_nome
MERGE (:Classe {nome: classe_nome});

UNWIND ["Físico", "Mágico"] AS dano_nome
MERGE (:TipoDano {nome: dano_nome});

UNWIND ["Knock-up", "Atordoamento", "Escudo"] AS mec_nome
MERGE (:Mecanica {nome: mec_nome});

// 2. Campeões do Mock
MERGE (yasuo:Campeao {nome: "Yasuo"})
SET yasuo.id = "Yasuo", yasuo.titulo = "o Imperdoável", yasuo.recurso = "Fluxo", yasuo.patch = "14.24";

MERGE (leesin:Campeao {nome: "Lee Sin"})
SET leesin.id = "Lee Sin", leesin.titulo = "o Monge Cego", leesin.recurso = "Energia", leesin.patch = "14.24";

MERGE (malphite:Campeao {nome: "Malphite"})
SET malphite.id = "Malphite", malphite.titulo = "o Fragmento do Monolito", malphite.recurso = "Mana", malphite.patch = "14.24";

MERGE (syndra:Campeao {nome: "Syndra"})
SET syndra.id = "Syndra", syndra.titulo = "a Soberana Sombria", syndra.recurso = "Mana", syndra.patch = "14.24";

// 3. Vínculos de Rota, Classe e Tipo de Dano
MATCH (yasuo:Campeao {nome: "Yasuo"}), (r:Rota {nome: "Meio"}), (c1:Classe {nome: "Lutador"}), (c2:Classe {nome: "Assassino"}), (d:TipoDano {nome: "Físico"})
MERGE (yasuo)-[:JOGA_EM]->(r)
MERGE (yasuo)-[:EXERCE]->(c1)
MERGE (yasuo)-[:EXERCE]->(c2)
MERGE (yasuo)-[:CAUSA]->(d);

MATCH (leesin:Campeao {nome: "Lee Sin"}), (r:Rota {nome: "Selva"}), (c1:Classe {nome: "Lutador"}), (c2:Classe {nome: "Assassino"}), (d:TipoDano {nome: "Físico"})
MERGE (leesin)-[:JOGA_EM]->(r)
MERGE (leesin)-[:EXERCE]->(c1)
MERGE (leesin)-[:EXERCE]->(c2)
MERGE (leesin)-[:CAUSA]->(d);

MATCH (malphite:Campeao {nome: "Malphite"}), (r1:Rota {nome: "Selva"}), (r2:Rota {nome: "Meio"}), (c:Classe {nome: "Tanque"}), (d:TipoDano {nome: "Mágico"})
MERGE (malphite)-[:JOGA_EM]->(r1)
MERGE (malphite)-[:JOGA_EM]->(r2)
MERGE (malphite)-[:EXERCE]->(c)
MERGE (malphite)-[:CAUSA]->(d);

MATCH (syndra:Campeao {nome: "Syndra"}), (r:Rota {nome: "Meio"}), (c:Classe {nome: "Mago"}), (d:TipoDano {nome: "Mágico"})
MERGE (syndra)-[:JOGA_EM]->(r)
MERGE (syndra)-[:EXERCE]->(c)
MERGE (syndra)-[:CAUSA]->(d);

// 4. Habilidades e Mecânicas Aplicadas/Exigidas
MATCH (yasuo:Campeao {nome: "Yasuo"}), (ku:Mecanica {nome: "Knock-up"}), (esc:Mecanica {nome: "Escudo"})
MERGE (h1:Habilidade {id: "Yasuo_Q3"})
SET h1.nome = "Tempestade de Aço (3º acúmulo)", h1.tecla = "Q", h1.exige_mecanica = null
MERGE (h2:Habilidade {id: "Yasuo_W"})
SET h2.nome = "Parede de Vento", h2.tecla = "W", h2.exige_mecanica = null
MERGE (h3:Habilidade {id: "Yasuo_R"})
SET h3.nome = "Último Suspiro", h3.tecla = "R", h3.exige_mecanica = "Knock-up"
MERGE (yasuo)-[:TEM_HABILIDADE]->(h1)-[:APLICA]->(ku)
MERGE (yasuo)-[:TEM_HABILIDADE]->(h2)-[:APLICA]->(esc)
MERGE (yasuo)-[:TEM_HABILIDADE]->(h3);

MATCH (leesin:Campeao {nome: "Lee Sin"}), (ku:Mecanica {nome: "Knock-up"}), (esc:Mecanica {nome: "Escudo"})
MERGE (h1:Habilidade {id: "LeeSin_W"})
SET h1.nome = "Proteger", h1.tecla = "W", h1.exige_mecanica = null
MERGE (h2:Habilidade {id: "LeeSin_R"})
SET h2.nome = "Fúria do Dragão", h2.tecla = "R", h2.exige_mecanica = null
MERGE (leesin)-[:TEM_HABILIDADE]->(h1)-[:APLICA]->(esc)
MERGE (leesin)-[:TEM_HABILIDADE]->(h2)-[:APLICA]->(ku);

MATCH (malphite:Campeao {nome: "Malphite"}), (ku:Mecanica {nome: "Knock-up"})
MERGE (h1:Habilidade {id: "Malphite_R"})
SET h1.nome = "Força Incontrolável", h1.tecla = "R", h1.exige_mecanica = null
MERGE (malphite)-[:TEM_HABILIDADE]->(h1)-[:APLICA]->(ku);

MATCH (syndra:Campeao {nome: "Syndra"}), (stun:Mecanica {nome: "Atordoamento"})
MERGE (h1:Habilidade {id: "Syndra_E"})
SET h1.nome = "Dispersar os Fracos", h1.tecla = "E", h1.exige_mecanica = null
MERGE (syndra)-[:TEM_HABILIDADE]->(h1)-[:APLICA]->(stun);

// 5. Matchup curado manualmente (Exemplo de vantagem)
MATCH (yasuo:Campeao {nome: "Yasuo"}), (syndra:Campeao {nome: "Syndra"})
MERGE (yasuo)-[v:TEM_VANTAGEM_SOBRE]->(syndra)
SET v.motivo = "Parede de Vento (W) bloqueia os projéteis e a ultimate de Syndra.";

// 6. Regra de Inferência Automática (Knock-up -> Ultimate do Yasuo)
MATCH (cacador:Campeao)-[:JOGA_EM]->(:Rota {nome: "Selva"}),
      (cacador)-[:TEM_HABILIDADE]->(hab_cc:Habilidade)-[:APLICA]->(mec:Mecanica {nome: "Knock-up"}),
      (aliado:Campeao)-[:TEM_HABILIDADE]->(hab_aliado:Habilidade)
WHERE hab_aliado.exige_mecanica = mec.nome AND cacador <> aliado
MERGE (cacador)-[s:TEM_SINERGIA_COM]->(aliado)
SET s.motivo = cacador.nome + " aplica " + mec.nome + " com " + hab_cc.nome + ", habilitando " + hab_aliado.nome + " de " + aliado.nome;