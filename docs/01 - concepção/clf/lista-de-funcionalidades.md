
# Lista de funcionalidades do Alume

## 1. Usuários

- **F01 — Autenticar usuário:** permitir que o estudante acesse o Alume utilizando suas credenciais do SUAP.
- **F05 — Encerrar sessão:** permitir que o estudante encerre sua sessão no Alume por meio de um botão na interface, removendo a sessão armazenada e invalidando o JWT do Alume.

## 2. Disciplinas e Acompanhamento

- **F02 — Consultar disciplinas por dia da semana:** apresentar, na tela de agenda semanal ("Minha agenda"), as disciplinas do estudante organizadas pelos dias da semana, de acordo com os horários registrados no SUAP.
- **F03 — Consultar frequência por disciplina:** apresentar, no dashboard e na tela de detalhamento, as informações de frequência de cada disciplina, incluindo percentual de frequência, total de aulas, quantidade de faltas, limite de faltas e faltas restantes, além de permitir a ressincronização manual com o SUAP.
- **F04 — Consultar disciplinas por risco de reprovação por falta:** organizar e destacar, no dashboard, as disciplinas de acordo com o percentual do limite de faltas já consumido (`Estável`, `Em risco`, `Crítico`), permitindo identificar aquelas em que o estudante precisa ter maior atenção.

## 3. Simulação e Assistente Inteligente (MVP)

- **F06 — Simular faltas:** permitir que o estudante selecione uma disciplina e informe uma quantidade de ausências futuras hipotéticas, calculando a frequência projetada (com base em `ch_cumprida_aula`), faltas acumuladas, faltas restantes e situação de risco a partir dos dados em cache no Redis, sem alterar registros oficiais.
- **F07 — Gerenciar chave de API do Gemini:** permitir que o estudante cadastre, consulte o status e remova sua chave de API do Gemini, armazenada de forma criptografada no Redis por matrícula, sem prazo de expiração.
- **F08 — Assistente inteligente de frequência:** disponibilizar um chat com IA (Gemini) integrado via *tool calling* aos dados reais do estudante (frequência, risco, próximas aulas e simulação de faltas).

## 4. Distribuição por tela

| Tela | Funcionalidades |
| ---- | --------------- |
| Tela de login | F01 |
| Dashboard (tela inicial após o login) | F03, F04 |
| Detalhamento da disciplina | F03, F04 |
| Minha agenda (grade semanal de aulas) | F02 |
| Simulador de faltas (MVP) | F06 |
| Assistente de frequência e configuração de chave de API (MVP) | F07, F08 |
| Botão de encerrar sessão (disponível nas telas autenticadas) | F05 |
