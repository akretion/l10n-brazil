As opções de impressão da DANFE ficam em perfis, em *Fiscal > Configuração >
Outros > Perfis de DANFE*: margens, posição do canhoto, canhoto de coleta da
transportadora, fonte, casas decimais, dados exibidos na descrição do produto
e carimbo de rodapé, entre outras. Cada empresa usa o perfil escolhido no campo
*Perfil de DANFE*, na aba *Fiscal > NF-e* do cadastro da empresa.

A etiqueta (DANFE Simplificado - Etiqueta) também usa o perfil de DANFE,
seção *Simplified DANFE - Label*:

- o tamanho do papel, 100 x 150 mm por padrão (a NT 2020.004 exige pelo
  menos 55 mm de largura), e as margens;
- imprimir ou não o total da NF-e (opcional desde a NT 2020.004 v1.10),
  o endereço de entrega e a lista de itens.

A fonte é a mesma do perfil.

## Campos extras e grupos ocasionais

A aba *NF-e Extras* do documento fiscal e da linha do documento é gerada a
partir do leiaute: ela contém os campos da NF-e que as demais abas ainda não
exibem.

Os grupos ocasionais do leiaute (*Produto Específico* etc.) ficam ocultos por
padrão e aparecem nessa aba apenas para os usuários dos grupos correspondentes,
em *Configurações > Usuários e Empresas > Grupos*:

- *NFe - Combustível (comb)*: grupo `comb` da linha (`cProdANP`, `pGLP`, `vPart`, CIDE,
  encerrante...);
- *NFe - Veículos novos (veicProd)*: grupo `veicProd` da linha;
- *NFe - Medicamentos (med)*: grupo `med` da linha;
- *NFe - Cana-de-açúcar (cana)*: grupo `cana` do documento;
- *NFe - Agropecuário (agropecuario)*: grupo `agropecuario` do documento.

Nenhum desses grupos é atribuído automaticamente: conceda apenas o grupo
necessário ao usuário que preenche aquele tipo de operação. Os campos desses
grupos existem no modelo (e são importados/exportados no XML) mesmo para quem
não pertence ao grupo.
