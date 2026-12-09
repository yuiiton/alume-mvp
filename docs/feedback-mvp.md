# Funcionalidade Exclusiva de MVP — Feedback e Painel de Insights

> **Escopo:** Esta funcionalidade existe **exclusivamente no MVP** do Alume para apoiar a rodada de testes com estudantes reais e coletar métricas empíricas de uso e percepção. Não faz parte do produto final documentado na especificação formal de requisitos.

---

## 1. Objetivo

Permitir que qualquer estudante autenticado no MVP avalie sua experiência com o Alume respondendo a um questionário rápido de **10 perguntas**, com possibilidade de **atualizar suas respostas** posteriormente sem gerar duplicidades, enquanto disponibiliza um **painel resumido de insights** acessível exclusivamente pela matrícula administradora (`202610030024`).

---

## 2. Perguntas do Questionário (10 itens)

| Nº | ID | Tipo | Obrigatória | Descrição |
| :---: | :--- | :--- | :---: | :--- |
| 1 | `q1_nota_geral` | Escala (1 a 5) | Sim | Nota geral para a experiência usando o Alume |
| 2 | `q2_clareza_dados` | Escala (1 a 5) | Sim | Clareza de limite de faltas, saldo restante e risco |
| 3 | `q3_vs_suap` | Múltipla escolha | Sim | Facilidade comparada ao SUAP / app oficial do IFS |
| 4 | `q4_funcionalidade_util` | Múltipla escolha | Sim | Funcionalidade mais útil até o momento |
| 5 | `q5_frequencia_uso` | Múltipla escolha | Sim | Frequência pretendida de uso durante o período |
| 6 | `q6_precisao_suap` | Múltipla escolha | Sim | Correspondência dos dados exibidos com o SUAP |
| 7 | `q7_assistente_ia` | Múltipla escolha | Sim | Experiência com o Assistente Inteligente de Frequência |
| 8 | `q8_recomendacao` | Múltipla escolha | Sim | Probabilidade de recomendar o Alume a outros alunos |
| 9 | `q9_dificuldades` | Texto curto (≤ 1000) | Não | Relato de erros, lentidão ou dificuldades nas telas |
| 10 | `q10_sugestoes` | Texto curto (≤ 1000) | Não | Sugestões de melhoria ou novos recursos |

---

## 3. Persistência no Redis

- **Chave:** `alume:feedback:{matricula}`
- **Expiração (TTL):** Nenhuma (os registros permanecem salvos no Redis sem prazo de expiração para não serem perdidos após o término da sessão).
- **Idempotência / Atualização:** Como a chave é indexada diretamente pela matrícula do estudante, o primeiro envio cria o registro (`created_at` e `updated_at`), e envios posteriores do mesmo usuário **sobrescrevem apenas as respostas e `updated_at`**, preservando `created_at` e garantindo exatamente um registro por matrícula.
- **Formato armazenado:**
  ```json
  {
    "matricula": "202700000001",
    "answers": { "q1_nota_geral": 5, "..." : "..." },
    "created_at": "2026-12-09T17:40:00Z",
    "updated_at": "2026-12-09T17:45:00Z"
  }
  ```

---

## 4. Endpoints do Backend

- `GET /feedback/me`
  - Autenticado (`alume_session`).
  - Retorna a lista oficial das 10 perguntas, indicador `submitted`, as respostas já salvas pela matrícula (para edição) e `can_view_insights` (`true` apenas quando `matricula == 202610030024`).
- `PUT /feedback/me`
  - Autenticado + proteção `Origin`.
  - Valida todas as respostas e executa *upsert* em `alume:feedback:{matricula}`.
- `GET /feedback/insights`
  - Autenticado + **autorização estrita** (`session.matricula == 202610030024`; demais matrículas recebem `403 FEEDBACK_FORBIDDEN`).
  - Varre as chaves `alume:feedback:*` no Redis via `SCAN` e retorna indicadores consolidados:
    - Total de respondentes e data da última atualização;
    - Nota média geral (`q1`) e nota média de clareza (`q2`);
    - Taxa de recomendação (`q8`) e taxa de melhoria percebida frente ao SUAP (`q3`);
    - Funcionalidade mais votada (`q4`);
    - Distribuição percentual por opção/nota em todas as perguntas fechadas;
    - Lista de comentários qualitativos (`q9` e `q10`) com data de atualização.

---

## 5. Telas do Frontend

- **Feedback (`frontend/src/features/feedback/feedback.html`):** acessível pelo item **Feedback** no menu lateral (desktop) e na barra inferior (mobile). Pré-preenche respostas existentes quando o aluno já respondeu e permite atualizar quando quiser. Exibe o botão **"Ver insights"** apenas para a matrícula `202610030024`.
- **Insights de Feedback (`frontend/src/features/feedback/feedback-insights.html`):** tela dedicada exclusivamente à matrícula `202610030024` exibindo os cartões de resumo (KPIs), barras percentuais por pergunta e cartões com os relatos e sugestões recebidos.
