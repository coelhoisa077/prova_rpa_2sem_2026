# PDD: Contas a Pagar da ContaFacil (rascunho)

## 1. Matriz de viabilidade
Avaliação inicial a partir do enunciado. Volumes reais: A CONFIRMAR.

| Etapa | Regras claras | Dados estruturados | Volume/repetição | Estabilidade | Decisão e justificativa |
|---|---|---|---|---|---|
| Triagem dos lotes | Alta | Média (CSV sujo) | Alta | Alta | Automatizar: regras determinísticas |
| Lançamento no ERP desktop | Alta | Alta | Alta | Média (depende da tela) | Automatizar, checando a janela antes de digitar |
| Leitura de faturas PDF | Média (3 leiautes) | Baixa | Alta | Média | Automatizar, com pendências para falhas |
| Lançamento via API | Alta | Alta | Alta | Baixa (503) | Automatizar com retry |
| Aprovação no portal | Alta até a alçada | Alta | Alta | Média | Automatizar só até a alçada |
| Catálogo de preços | Alta | Média (HTML) | Média | Média | Automatizar respeitando robots.txt |
| Aviso ao gestor | Alta | Alta | Alta | Alta | Automatizar |

## 2. AS-IS e TO-BE
AS-IS: a pessoa confere planilhas, digita no ERP, aprova no portal, copia dados de PDFs e
escreve e-mail ao gestor.

TO-BE: o robô valida os lotes, coleta o catálogo, extrai os PDFs, lança via API, aprova no portal,
envia o resumo e, com o ERP aberto, lança os aprovados no desktop. Exceções vão para um humano.

## 3. Regras e exceções
- Decide sozinho: APROVADO no lote; aprovação no portal com valor até LIMITE_ALCADA.
- Devolve ao humano: AUDITORIA, REJEITADO_CADASTRO, ERRO_CRITICO, NAO_PROCESSADO,
  AGUARDANDO_HUMANO e pendências e anomalias de fatura.

## 4. Sistemas, credenciais e entradas/saídas
| Etapa | Sistema | Credencial (variável) | Entrada | Saída |
|---|---|---|---|---|
| lote | arquivos | - | lotes e cadastro | lote_resultado.csv |
| desktop | ERP Tkinter | - | lote_resultado.csv | registro no ERP, evidências |
| catalogo | site | - | páginas do catálogo | catalogo.csv |
| faturas | API de cotação | - | PDFs e cadastro | relatorio_faturas.xlsx |
| erp | API do ERP | API_ERP_TOKEN | aba faturas | lancamentos_erp.csv |
| portal | portal web | PORTAL_USUARIO, PORTAL_SENHA | pendências | portal_*.csv |
| email | SMTP | SMTP_USUARIO, SMTP_SENHA | saídas | e-mail ao gestor |

## 5. Controles e riscos (desenho proposto)
- Alçada: LIMITE_ALCADA é configurável; recomenda-se que a gestão financeira do cliente a defina,
  não quem opera o robô.
- Segregação de funções: se o mesmo robô lança e aprova, um dado fraudulento ou um erro passa sem
  uma segunda checagem. Recomenda-se separar credenciais de lançamento e de aprovação e revisar
  uma amostra com um humano.
- Duplicidade: estado.json gravado a cada item; 409 da API conta como já lançado.
- Interrupção: ao reiniciar, pular os itens concluídos. Há uma janela entre o envio e a gravação
  do estado; a retomada precisa conferir o sistema.
- Divergência estado x sistema: o sistema é a fonte da verdade. Se o estado diz "lançado" e o ERP
  não tem o registro, marcar para conferência humana antes de reenviar.
