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

## Campos extras

A aba *NF-e Extras* do documento fiscal e da linha do documento é gerada a
partir do leiaute: ela contém os campos da NF-e que as demais abas ainda não
exibem.

Os grupos ocasionais do leiaute que exigem regras próprias de validação,
valores padrão de produto ou integração com estoque não são empilhados por esta
aba; eles ficam a cargo de módulos dedicados.
