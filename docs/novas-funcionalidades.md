1. Simulador de Faltas

O Alume passará a oferecer um recurso de simulação de ausências, permitindo que o usuário avalie cenários hipotéticos de faltas e compreenda seus possíveis impactos sobre a frequência acadêmica.

A funcionalidade permitirá selecionar uma disciplina e informar a quantidade de ausências futuras ($k \ge 0$) que deseja simular. Com base nos dados atuais de frequência (`ch_total_aula`, `ch_cumprida_aula` e `qtd_faltas`) e nas regras de cálculo aplicáveis, o sistema deverá calcular a situação projetada da disciplina:
- faltas acumuladas projetadas ($F + k$);
- aulas cumpridas projetadas ($\text{ch\_cumprida\_aula} + k$);
- percentual de frequência projetado ($\frac{\text{ch\_cumprida\_aula} - F}{\text{ch\_cumprida\_aula} + k} \times 100$);
- margem de faltas restante ($\max(L - (F + k), 0)$) e classificação de risco ($<50\%$ Estável, $50\%\text{–}79\%$ Em risco, $\ge 80\%$ Crítico).

O simulador deverá operar de maneira independente dos registros oficiais de frequência, garantindo que as simulações não provoquem alterações nos dados acadêmicos reais do usuário. Dessa forma, os dados usados para simular serão obtidos do cache no Redis (indexado pela matrícula, com TTL de 5 horas), e não de consulta direta à API do SUAP.

Dessa forma, o recurso busca auxiliar o estudante na avaliação de diferentes cenários de ausência, proporcionando maior compreensão sobre as consequências de suas decisões relacionadas à frequência.

2. Assistente Inteligente de Frequência

O Alume passará a disponibilizar um assistente conversacional baseado em inteligência artificial (provedor **Google Gemini**), destinado a facilitar a consulta, interpretação e análise das informações de frequência acadêmica por meio de linguagem natural.

Para utilizar o assistente, o estudante cadastrará sua própria **chave de API do Gemini**, que será armazenada de forma criptografada no Redis vinculada à sua matrícula, **sem prazo de expiração**, podendo ser excluída pelo usuário a qualquer momento.

O assistente permitirá que o usuário realize perguntas sobre sua situação acadêmica, consulte informações de disciplinas, obtenha esclarecimentos sobre sua margem de faltas e solicite análises relacionadas à sua frequência.

Para fornecer respostas contextualizadas e fundamentadas nos dados reais do usuário, o assistente utilizará um mecanismo de tool calling, permitindo que o modelo de inteligência artificial identifique e acione ferramentas disponibilizadas pelo sistema conforme a necessidade de cada interação.

Essas ferramentas poderão executar operações como consultar a situação de frequência de uma disciplina, obter a quantidade de faltas restantes, verificar as próximas aulas, consultar alertas ativos e realizar simulações de ausências.

A partir dos resultados retornados pelas ferramentas, o assistente será responsável por interpretar as informações e apresentá-las ao usuário em respostas contextualizadas e compreensíveis.

O recurso terá como objetivo proporcionar uma interface alternativa de interação com o Alume, tornando as informações acadêmicas mais acessíveis e permitindo que o estudante obtenha respostas e insights sem precisar navegar manualmente por todas as funcionalidades do sistema.