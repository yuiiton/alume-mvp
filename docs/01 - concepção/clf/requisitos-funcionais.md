# Requisitos funcionais do Alume

## RF001 - Visualização da grade semanal de aulas

- Descrição: O sistema deve permitir visualizar a grade semanal de aulas com base nos dias da semana, na tela "Minha agenda".

## RF002 - Visualização do percentual de frequência da disciplina

- Descrição: O sistema deve exibir ao aluno o percentual de frequência da disciplina, conforme informado pelo SUAP.

## RF003 - Visualização do limite de faltas da disciplina

- Descrição: O sistema deve mostrar o número máximo de faltas permitido para a disciplina, calculado como 25% da quantidade total de aulas, com arredondamento para baixo.

## RF004 - Visualização da quantidade de faltas atuais

- Descrição: O sistema deve apresentar a quantidade de faltas já registradas na disciplina.

## RF005 - Visualização da quantidade de faltas restantes

- Descrição: O sistema deve indicar quantas faltas o aluno ainda pode ter antes de ultrapassar o limite da disciplina.

## RF006 - Login com as credenciais do SUAP

- Descrição: O sistema deve permitir que o usuário autentique-se com suas credenciais do SUAP (matrícula e senha), obtendo uma sessão autenticada por meio de um JWT próprio do Alume.

## RF007 - Consulta de disciplinas do período letivo atual

- Descrição: O sistema deve consultar o período letivo vigente por meio do endpoint `/api/ensino/periodos/` do SUAP (percorrendo a paginação quando `next` estiver presente e utilizando o primeiro item de `results` como período vigente), e utilizá-lo nas consultas de disciplinas e diários no formato `AAAA.P` (ex.: `2026.2`).

## RF008 - Visualização em interface responsiva

- Descrição: O sistema deve funcionar em navegador em desktop e em dispositivos móveis, com experiência apropriada para PWA.

## RF009 - Exibição de insights e classificação de risco de faltas

- Descrição: O sistema deve apresentar indicadores e avisos sobre a situação da disciplina, classificando o risco de reprovação por falta com base no percentual do limite de faltas já consumido ($P_c$): Estável ($P_c < 50\%$), Em risco ($50\% \le P_c < 80\%$) e Crítico ($P_c \ge 80\%$).

## RF010 - Encerramento de sessão

- Descrição: O sistema deve permitir que o usuário encerre sua sessão por meio de um botão na interface, removendo a sessão armazenada, invalidando o JWT do Alume e limpando o cache acadêmico temporário da matrícula no Redis.

## RF011 - Ressincronização manual e cache acadêmico

- Descrição: O sistema deve armazenar em cache temporário no Redis (indexado pela matrícula, com expiração de 5 horas) os dados acadêmicos e cálculos do estudante, evitando consultas repetidas ao SUAP a cada navegação, e disponibilizar um botão no Dashboard para ressincronizar manualmente esses dados com o SUAP.

## RF012 - Simulador de faltas (MVP)

- Descrição: O sistema deve permitir simular ausências futuras hipotéticas em uma disciplina utilizando os dados em cache no Redis (sem consultar o SUAP nem alterar dados oficiais), calculando a frequência projetada com base em `ch_cumprida_aula` ajustada pelas aulas simuladas, além das faltas acumuladas, faltas restantes e risco.

## RF013 - Gestão da chave de API do Gemini (MVP)

- Descrição: O sistema deve permitir que o estudante salve, verifique e exclua sua própria chave de API do Gemini, armazenada no Redis vinculada à matrícula, sem prazo de expiração e de forma criptografada.

## RF014 - Assistente inteligente de frequência (MVP)

- Descrição: O sistema deve disponibilizar um assistente conversacional baseado no Gemini com *tool calling* para consultar frequência, faltas restantes, alertas/risco, próximas aulas e simulações de ausências com base nos dados reais do estudante.
