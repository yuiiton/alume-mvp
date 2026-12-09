# Arquitetura do Alume

## 1. Visão geral

O Alume é uma aplicação web voltada para estudantes do Instituto Federal de Sergipe, com foco em facilitar o acompanhamento e a gestão de faltas acadêmicas. O sistema funciona como uma camada de consulta, processamento e apresentação de informações acadêmicas obtidas do SUAP.

A arquitetura proposta deve priorizar:

- simplicidade operacional;
- integração segura com a API do SUAP;
- baixo acoplamento entre autenticação, integração e apresentação;
- experiência responsiva em navegadores e dispositivos móveis;
- uso do Redis como banco de dados próprio em memória para:
  - sessões e tokens de acesso do SUAP (`alume:session:{sid}`), com TTL igual ao do token;
  - cache temporário de dados acadêmicos e cálculos por matrícula (TTL de 5 horas, renovável no login/logout e via resync no Dashboard);
  - armazenamento criptografado da chave de API do Gemini do usuário por matrícula (sem expiração, removível pelo usuário);
- autenticação por JWT próprio do Alume, guardado em cookie HttpOnly;
- organização em monólito, com separação entre frontend e backend.

---

## 2. Objetivo da arquitetura

A arquitetura do Alume deve permitir que o estudante:

- autentique-se utilizando as credenciais do SUAP;
- consulte as disciplinas do período letivo atual;
- visualize a grade semanal de aulas;
- consulte a frequência atual e os dados de cada disciplina;
- identifique o limite de faltas;
- consulte a quantidade de faltas restantes;
- identifique o risco de reprovação por falta;
- encerre sua sessão.

A solução deve tratar o SUAP como sistema externo de origem dos dados acadêmicos e o Alume como camada de autenticação, processamento e apresentação dessas informações.

---

## 3. Contexto do sistema

### 3.1. Sistema de origem

A API do SUAP fornece os dados acadêmicos reais do estudante, incluindo:

- autenticação via tokens JWT;
- disciplinas do período letivo, com dados de frequência e quantidade de faltas;
- diários do período letivo, com os dias da semana e os horários das aulas.

Os endpoints de interesse são:

| Endpoint | Finalidade |
|---|---|
| `POST /api/token/pair` | Autenticação inicial com `username` e `password` |
| `GET /api/ensino/periodos/` | Descoberta do período letivo vigente (primeiro elemento de `results`, percorrendo `next`) |
| `GET /api/ensino/disciplinas/{semestre}/` | Fonte principal dos dados de frequência: total de aulas, aulas cumpridas, faltas e percentual de frequência |
| `GET /api/ensino/diarios/{semestre}/` | Fonte dos dias da semana e horários das aulas, usados para montar a grade semanal |

O SUAP também oferece o endpoint `POST /api/token/refresh`, que **não é utilizado** pelo Alume (ver seção 6.3).

### 3.2. Papel do Alume

O Alume não deve atuar como repositório oficial dos dados do estudante. Sua função é:

1. autenticar o estudante no SUAP;
2. gerenciar a sessão de acesso ao Alume;
3. consultar os dados necessários no SUAP;
4. transformar os dados em indicadores úteis;
5. apresentar as informações de forma clara e acessível.

---

## 4. Requisitos arquiteturais

### 4.1. Requisitos funcionais relevantes

- autenticação do estudante com as credenciais do SUAP;
- consulta das disciplinas do período letivo atual;
- leitura dos dias da semana e horários das aulas para a grade semanal;
- cálculo do limite de faltas;
- cálculo das faltas restantes;
- apresentação da situação de frequência, incluindo o percentual de frequência;
- classificação do risco de reprovação por falta;
- encerramento de sessão;
- apresentação em interface responsiva.

### 4.2. Requisitos não funcionais relevantes

- segurança na autenticação e no tratamento de tokens;
- gerenciamento de sessão autenticada e expiração;
- compatibilidade com navegadores modernos;
- suporte a dispositivos móveis e uso como PWA;
- desempenho adequado para consultas em tempo real;
- manutenibilidade por meio da separação de responsabilidades;
- disponibilidade do armazenamento de sessões no Redis.

---

## 5. Arquitetura de alto nível

A arquitetura do projeto é um monólito organizado em duas grandes áreas: frontend e backend.

O backend será implementado com FastAPI, Pydantic e HTTPX para validação de dados e comunicação HTTP. O frontend será iniciado com HTML, Bootstrap e JavaScript, permitindo uma possível evolução para React no futuro.

O backend será responsável pela autenticação, gerenciamento das sessões, integração com o SUAP e processamento dos dados. O Redis será utilizado como armazenamento temporário compartilhado entre as instâncias do backend.

### 5.1. Organização arquitetural

#### Frontend

Responsável pela interface do usuário e pela apresentação dos dados.

Principais responsabilidades:

- tela de login;
- dashboard (tela inicial após o login), com resumo geral, botão de resync manual e cartões de frequência/risco por disciplina;
- tela de detalhamento da disciplina;
- minha agenda (grade semanal de aulas);
- simulador de faltas e assistente inteligente de frequência (com configuração de chave de API do Gemini);
- botão de encerrar sessão nas telas autenticadas;
- componentes responsivos;
- redirecionamento para a tela de login quando o backend indicar sessão inválida ou expirada;
- consumo do backend por requisições HTTP, com envio automático do cookie da sessão (`credentials: 'include'`).

O frontend **não tem acesso ao JWT do Alume**, que fica em um cookie HttpOnly gerenciado pelo navegador e pelo backend.

Tecnologias iniciais:

- HTML;
- Bootstrap;
- JavaScript.

Organização por feature:

- `features/auth/`;
- `features/dashboard/` (incluindo `detail`);
- `features/agenda/`;
- `features/simulator/`;
- `features/assistant/`;
- `shared/`.

#### Backend

Responsável por receber as requisições do cliente, validar a autenticação, orquestrar os fluxos e coordenar a integração com o SUAP.

Tecnologias:

- FastAPI;
- Pydantic;
- HTTPX.

Principais responsabilidades:

- autenticação e gerenciamento de sessão (ver Serviço de autenticação);
- determinação do período letivo atual;
- consulta de disciplinas e diários no SUAP;
- validação das respostas externas;
- composição das informações para a interface;
- cálculo de indicadores derivados;
- exposição de endpoints organizados por feature.

#### Serviço de autenticação

Responsável por receber e utilizar temporariamente as credenciais do usuário no processo de autenticação com o SUAP, sem armazená-las.

Principais responsabilidades:

- recebimento de `username` e `password` do cliente;
- chamada ao SUAP para autenticação inicial;
- obtenção do `access token` do SUAP (o `refresh token` retornado é descartado);
- geração do identificador da sessão (`sid`);
- armazenamento do `access token` do SUAP no Redis, com TTL;
- emissão do JWT próprio do Alume e envio em cookie HttpOnly;
- validação da sessão;
- encerramento da sessão (remoção no Redis e do cookie).

**Obs: Todo `username` de um estudante cadastrado no SUAP é o seu número de matrícula.**

#### Integrador SUAP

Responsável por encapsular a comunicação com a API externa.

Principais responsabilidades:

- abstração da URL e dos endpoints do SUAP;
- tratamento de erros HTTP;
- tratamento da paginação das rotas de disciplinas e de diários;
- serialização e desserialização dos payloads;
- normalização dos dados de resposta;
- isolamento do payload bruto do SUAP por meio de DTOs e mappers.

#### Serviço de cálculo de faltas

Responsável por transformar os dados do SUAP em indicadores úteis para o estudante.

Cálculos:

- limite de faltas = ⌊total de aulas × 0,25⌋, ou seja, 25% do total de aulas arredondado para baixo, em que o total de aulas é o campo `ch_total_aula` do SUAP;
- faltas restantes = $\max(\text{limite de faltas} - \text{faltas atuais}, 0)$;
- percentual do limite consumido = faltas atuais ÷ limite de faltas × 100;
- estado da disciplina (risco de reprovação por falta):
  - **estável**: $P_c < 50\%$
  - **em risco**: $50\% \le P_c < 80\%$
  - **crítico**: $P_c \ge 80\%$
- frequência projetada no simulador (para $k$ faltas futuras): $\frac{\text{ch\_cumprida\_aula} - F}{\text{ch\_cumprida\_aula} + k} \times 100$.

O percentual de frequência exibido no dashboard e detalhamento é o valor `frequencia` informado pelo SUAP, sem recálculo pelo Alume.

#### Infraestrutura transversal

Inclui as responsabilidades técnicas compartilhadas por toda a aplicação.

Exemplos:

- configuração de ambiente e variáveis;
- tratamento de exceções e erros globais;
- integração com o Redis;
- dependências de autenticação do FastAPI (obtenção da sessão atual a partir do cookie);
- configuração de CORS (origens autorizadas e envio de credenciais);
- padrões de timeout e retry para chamadas externas.

#### Testes

A estrutura de testes acompanha as features do backend, mantendo o mesmo padrão organizacional da aplicação.

- `auth/`;
- `disciplines/`;
- `integrations/`.

O objetivo é validar os fluxos principais, os cálculos de domínio e os adaptadores de integração com o SUAP.

---

## 6. Fluxos principais

### 6.1. Fluxo de autenticação

O Alume utilizará dois tipos de token, com responsabilidades distintas:

**JWT do Alume**

Emitido pelo backend após a autenticação bem-sucedida no SUAP. É utilizado para autenticar as requisições do navegador ao Alume.

O token conterá inicialmente os seguintes claims:

```json
{
  "sid": "abc123",
  "exp": 1794945600
}
```

- `sid`: identificador único da sessão;
- `exp`: instante de expiração do JWT, igual ao instante de expiração do `access token` do SUAP.

O `sid` será utilizado para localizar a sessão correspondente no Redis.

O JWT do Alume será entregue ao navegador **exclusivamente em um cookie HttpOnly**, com os atributos `HttpOnly`, `Secure`, `SameSite=Lax` e `Path=/`, e com expiração igual à do JWT. O JavaScript do frontend não consegue ler o cookie.

Como o cookie é mantido pelo navegador, recarregar a página ou fechar e reabrir a aplicação **não** encerra a sessão: o estudante permanece autenticado até a expiração do token ou até o encerramento da sessão (seção 6.4).

**Token do SUAP**

É obtido durante a autenticação e permanece exclusivamente sob responsabilidade do backend. O `access token` será utilizado nas consultas à API do SUAP. O `refresh token` retornado pelo SUAP não é utilizado nem armazenado.

Fluxo esperado:

1. o estudante envia `username` e `password` ao backend (`POST /auth/login`);
2. o backend encaminha as credenciais ao endpoint `/api/token/pair` do SUAP;
3. o SUAP valida as credenciais e retorna o `access token` e o `refresh token`;
4. o backend descarta o `refresh token`;
5. o backend gera um identificador aleatório para a sessão (`sid`);
6. o backend lê a data de expiração do `access token` do SUAP e armazena no Redis, associado ao `sid`, o `access_token` e a `matricula` (`username`), com TTL igual ao tempo restante até essa expiração;
7. o backend gera o JWT do Alume, contendo o `sid` e o `exp`;
8. o backend responde ao frontend enviando o JWT em um cookie HttpOnly;
9. o frontend redireciona o estudante para o **Dashboard** (tela inicial pós-login), e o navegador passa a enviar o cookie automaticamente nas requisições ao backend.

O backend somente deve emitir o JWT do Alume após confirmar que a sessão foi armazenada corretamente no Redis.

### 6.2. Fluxo de validação de sessão

As requisições autenticadas enviam o cookie com o JWT do Alume automaticamente, desde que o frontend use `credentials: 'include'`.

Fluxo esperado:

1. o frontend envia uma requisição ao backend, acompanhada do cookie com o JWT do Alume;
2. o backend valida a assinatura e a expiração do JWT;
3. o backend extrai o `sid` dos claims;
4. o backend consulta o Redis utilizando o identificador da sessão;
5. caso a sessão exista e esteja válida, o backend recupera o `access token` do SUAP;
6. o backend executa a operação solicitada;
7. o backend retorna a resposta ao frontend.

Caso o JWT seja inválido, esteja expirado ou a sessão não exista mais no Redis, a requisição deverá ser rejeitada com resposta de não autorizado, e o frontend redireciona o estudante para a tela de login.

A existência de um JWT válido, isoladamente, não garante que a sessão continue ativa. A consulta ao Redis permite invalidar sessões imediatamente, inclusive antes da expiração do JWT.

### 6.3. Fluxo de expiração da sessão

O Alume **não utiliza o refresh token do SUAP**. O JWT do Alume, o `access token` do SUAP e a sessão no Redis possuem o mesmo prazo de expiração: quando um deles expira, os demais também expiram.

Quando o prazo de expiração é atingido:

1. a sessão é removida automaticamente do Redis (TTL);
2. o navegador deixa de enviar o cookie expirado ou o backend rejeita o JWT expirado;
3. o próximo acesso a uma funcionalidade autenticada é rejeitado e o estudante é redirecionado para a tela de login;
4. o estudante deve se autenticar novamente.

Se o SUAP rejeitar o `access token` armazenado antes do prazo esperado, o backend remove a sessão do Redis e responde como sessão inválida, exigindo novo login.

### 6.4. Fluxo de encerramento da sessão

O encerramento da sessão é uma funcionalidade própria (F05), acionada por um botão na interface, que chama um endpoint de logout (`POST /auth/logout`).

Fluxo esperado:

1. o frontend envia uma requisição autenticada para encerrar a sessão;
2. o backend valida o JWT e extrai o `sid`;
3. o backend consulta a sessão para obter a matrícula e remove do Redis tanto a chave da sessão quanto o cache acadêmico temporário da matrícula (garantindo renovação limpa no próximo login), preservando a chave de API do Gemini se cadastrada;
4. o backend remove o cookie do JWT do navegador e confirma o encerramento da sessão;
5. o frontend redireciona o estudante para a tela de login.

Após a exclusão da sessão no Redis, novas requisições utilizando o JWT correspondente deverão ser rejeitadas, mesmo que o token ainda não tenha atingido sua expiração.

**Limitação:** o Alume não consegue invalidar o token criado pelo SUAP. Ao encerrar a sessão, o Alume apenas deixa de armazenar o `access token` do SUAP, que continua válido no SUAP até a sua própria expiração.

### 6.5. Determinação do período letivo

O período letivo vigente é determinado dinamicamente consultando o endpoint `GET /api/ensino/periodos/` do SUAP:

1. o backend inicia a consulta com `page=1` e percorre as páginas subsequentes (`page + 1`) sempre que `next` não for nulo;
2. o primeiro elemento de `results` representa o período vigente (por exemplo, `{"id": 267267, "semestre": "2026.2"}`);
3. o campo `semestre` (no formato `AAAA.P`, ex.: `2026.2`) é utilizado como parâmetro `{semestre}` tanto em `GET /api/ensino/disciplinas/{semestre}/` quanto em `GET /api/ensino/diarios/{semestre}/`.

### 6.6. Fluxo de consulta de disciplinas, horários, cache e resync

Cada rota do SUAP tem um papel específico:

- `GET /api/ensino/periodos/` fornece o código do período letivo vigente (`semestre`, ex.: `2026.2`).
- `GET /api/ensino/disciplinas/{semestre}/` é a fonte principal dos dados de frequência: `ch_total_aula`, `ch_cumprida_aula`, `qtd_faltas` e `frequencia`.
- `GET /api/ensino/diarios/{semestre}/` é utilizada para obter os dias da semana, horários, local e professores das disciplinas do período vigente.

Os dados acadêmicos obtidos e os indicadores calculados são armazenados em cache temporário no Redis usando a **matrícula** do estudante como chave (`alume:academic:{matricula}`), com **TTL de 5 horas**. Assim:

- consultas ao Dashboard, Detalhamento, Minha Agenda, Simulador e Assistente leem diretamente do Redis enquanto o cache estiver válido;
- em caso de *cache miss*, o backend consulta o SUAP, calcula os indicadores e grava o cache no Redis;
- no Dashboard, um botão de **ressincronização (resync)** aciona um endpoint dedicado para forçar nova consulta ao SUAP e atualizar o cache no Redis;
- o logout invalida o cache acadêmico da matrícula, fazendo com que o próximo login renove os dados.

---

## 7. Integração com o SUAP

### 7.1. Endpoints de integração

A integração com o SUAP deve ser encapsulada no módulo de integrador externo.

| Endpoint | Finalidade | Observações |
|---|---|---|
| `POST /api/token/pair` | Autenticação inicial | Recebe `username` e `password` |
| `GET /api/ensino/periodos/` | Descoberta do período vigente | Paginado (`page` padrão 1; verificar `next`); primeiro item de `results` é o período vigente |
| `GET /api/ensino/disciplinas/{semestre}/` | Dados de frequência das disciplinas | `{semestre}` no formato `AAAA.P` (ex.: `2026.2`); paginado |
| `GET /api/ensino/diarios/{semestre}/` | Dias da semana e horários das disciplinas | `{semestre}` no formato `AAAA.P` (ex.: `2026.2`); paginado |

O endpoint `POST /api/token/refresh` não é utilizado na V1.

### 7.2. Requests e responses das rotas

Os exemplos abaixo usam **dados fictícios**, mantendo a estrutura real das respostas do SUAP. A URL base é `https://suap.ifs.edu.br`. Os valores de tokens são representados por marcadores.

#### 7.2.1. `POST /api/token/pair`

Autentica o estudante e retorna os tokens do SUAP.

**Request:**

```json
{
  "username": "202700000001",
  "password": "senha-do-estudante"
}
```

**Response:**

```json
{
  "username": "202700000001",
  "refresh": "<refresh_token_ficticio>",
  "access": "<access_token_ficticio>"
}
```

Observações:

- `username` é o número de matrícula do estudante.
- `access` é um JWT cujo claim `exp` indica o instante de expiração. O Alume utiliza essa data para definir o `exp` do JWT do Alume e o TTL da sessão no Redis.
- `refresh` é descartado pelo Alume e não é armazenado.

#### 7.2.2. `GET /api/ensino/disciplinas/{semestre}/`

Retorna as disciplinas do período letivo com os dados de frequência. É a **fonte principal** de total de aulas, faltas e frequência.

**Request:**

```bash
curl -X 'GET' \
  'https://suap.ifs.edu.br/api/ensino/disciplinas/2027.1/?page=1' \
  -H 'accept: */*' \
  -H 'Authorization: Bearer <access_token_do_suap>'
```

O parâmetro `{semestre}` segue o formato `AAAA.P` (ano e número do período). O parâmetro de query `page` indica o número da página.

**Response:**

```json
{
  "results": [
    {
      "id": 100001,
      "descricao": "DISCIPLINA EXEMPLO A",
      "sigla": "GRAD.0001",
      "situacao": {
        "rotulo": "Aprovado",
        "status": "success"
      },
      "ch_total_aula": 72,
      "ch_total_relogio": 60,
      "ch_cumprida_aula": 36,
      "qtd_faltas": 4,
      "qtd_avaliacoes": 1,
      "frequencia": 89,
      "notas": [
        { "tipo": "N1", "nota": "7,0" }
      ],
      "medias": [
        { "tipo": "MD", "nota": null },
        { "tipo": "MFD", "nota": null },
        { "tipo": "NAF", "nota": null }
      ]
    },
    {
      "id": 100002,
      "descricao": "DISCIPLINA EXEMPLO B",
      "sigla": "GRAD.0002",
      "situacao": {
        "rotulo": "Aprovado",
        "status": "success"
      },
      "ch_total_aula": 54,
      "ch_total_relogio": 45,
      "ch_cumprida_aula": 30,
      "qtd_faltas": 5,
      "qtd_avaliacoes": 1,
      "frequencia": 83,
      "notas": [
        { "tipo": "N1", "nota": "8,5" }
      ],
      "medias": [
        { "tipo": "MD", "nota": null },
        { "tipo": "MFD", "nota": null },
        { "tipo": "NAF", "nota": null }
      ]
    }
  ],
  "count": 2,
  "next": null,
  "previous": null
}
```

Campos utilizados pelo Alume:

| Campo | Significado | Uso no Alume |
|---|---|---|
| `descricao` | Nome da disciplina | Exibição |
| `sigla` | Código da disciplina | Exibição e ligação com os dados da rota de diários |
| `ch_total_aula` | Quantidade total de aulas prevista para o período letivo | Valor de `Q` no cálculo do limite de faltas |
| `ch_cumprida_aula` | Quantidade de aulas já ministradas até o momento | Base de cálculo da frequência projetada no Simulador de Faltas |
| `qtd_faltas` | Quantidade atual de faltas do estudante | Valor de `F` nos cálculos |
| `frequencia` | Percentual de frequência atual do estudante | Exibição no dashboard/detalhamento, sem recálculo |

Os demais campos (`id`, `situacao`, `ch_total_relogio`, `qtd_avaliacoes`, `notas` e `medias`) não são utilizados no MVP.

Exemplo de cálculo com a disciplina B: `L = ⌊54 × 0,25⌋ = ⌊13,5⌋ = 13`; `F_r = 13 − 5 = 8`; `P_c = 5 ÷ 13 × 100 ≈ 38%`.

#### 7.2.3. `GET /api/ensino/diarios/{semestre}/`

Retorna os diários do período letivo. É utilizada **apenas** para obter os dias da semana e os horários das aulas.

**Request:**

```bash
curl -X 'GET' \
  'https://suap.ifs.edu.br/api/ensino/diarios/1/?page=1' \
  -H 'accept: */*' \
  -H 'Authorization: Bearer <access_token_do_suap>'
```

O parâmetro `{semestre}` é o código do período vigente no formato `AAAA.P` (ex.: `2026.2`). O parâmetro de query `page` indica o número da página.

**Response:**

```json
{
  "results": [
    {
      "id": 200001,
      "disciplina": {
        "id": 300001,
        "descricao": "DISCIPLINA EXEMPLO A",
        "sigla": "GRAD.0001",
        "situacao": null,
        "ch_total_aula": 0,
        "ch_total_relogio": 0,
        "ch_cumprida_aula": 0,
        "qtd_faltas": 0,
        "qtd_avaliacoes": 0,
        "frequencia": 0,
        "notas": [],
        "medias": []
      },
      "professores": [
        {
          "id": 1,
          "nome": "Professor Exemplo A",
          "matricula": "0000001",
          "email": "professor.a@exemplo.edu.br"
        }
      ],
      "horarios": [
        { "dia": "Terça", "horario": "18:40 - 19:30" },
        { "dia": "Terça", "horario": "19:30 - 20:20" }
      ],
      "local": {
        "id": 10,
        "sala": "Sala Exemplo 01 - Bloco X (AJU)"
      },
      "laboratorio": null,
      "ambiente_virtual": ""
    },
    {
      "id": 200002,
      "disciplina": {
        "id": 300002,
        "descricao": "DISCIPLINA EXEMPLO B",
        "sigla": "GRAD.0002",
        "situacao": null,
        "ch_total_aula": 0,
        "ch_total_relogio": 0,
        "ch_cumprida_aula": 0,
        "qtd_faltas": 0,
        "qtd_avaliacoes": 0,
        "frequencia": 0,
        "notas": [],
        "medias": []
      },
      "professores": [
        {
          "id": 2,
          "nome": "Professor Exemplo B",
          "matricula": "0000002",
          "email": "professor.b@exemplo.edu.br"
        }
      ],
      "horarios": [
        { "dia": "Terça", "horario": "15:50 - 16:40" },
        { "dia": "Quinta", "horario": "18:40 - 19:30" }
      ],
      "local": {
        "id": 11,
        "sala": "Sala Exemplo 02 - Bloco X (AJU)"
      },
      "laboratorio": null,
      "ambiente_virtual": ""
    }
  ],
  "count": 2,
  "next": null,
  "previous": null
}
```

Campos utilizados pelo Alume:

| Campo | Significado | Uso no Alume |
|---|---|---|
| `disciplina.descricao` e `disciplina.sigla` | Nome e código da disciplina | Exibição na grade semanal e ligação com os dados da rota de disciplinas (pela `sigla`) |
| `horarios[].dia` | Dia da semana (nome em português, como `Segunda` ou `Terça`) | Organização da grade semanal |
| `horarios[].horario` | Faixa de horário da aula | Organização da grade semanal |
| `local.sala` | Sala da aula | Exibição, quando houver |
| `professores` | Docentes da disciplina | Exibição, quando houver |

Os campos de frequência dentro de `disciplina` (`ch_total_aula`, `qtd_faltas`, `frequencia` e demais) **não são utilizados**, pois essa rota não é a fonte confiável desses dados.

#### 7.2.4. Paginação

As rotas de disciplinas e de diários são paginadas. A resposta traz `count` (total de itens), `next` e `previous` (referências das páginas vizinhas). O integrador deve percorrer todas as páginas até que `next` seja nulo.

### 7.3. Modelo de uso dos tokens

O token retornado pela API do SUAP deve ser tratado com cuidado:

- o `access token` será utilizado nas requisições de consulta;
- o `refresh token` não será utilizado nem armazenado;
- o `access token` será armazenado temporariamente no Redis;
- o token permanecerá associado ao identificador da sessão;
- o frontend não receberá os tokens do SUAP;
- a expiração do `access token` do SUAP define a expiração da sessão no Alume (JWT e Redis).

### 7.4. Normalização dos dados

O SUAP devolve dados em formatos específicos, como listas de `results` e objetos aninhados, por exemplo:

- disciplina;
- professores;
- horários;
- local;
- frequência.

O Alume deverá normalizar esses dados em modelos internos, por exemplo:

- `Disciplina`;
- `HorarioAula`;
- `DiarioDisciplina`;
- `IndicadorFalta`;
- `SessaoUsuario`.

Esse processo reduz o acoplamento com o formato da API externa e facilita a evolução do sistema.

---

## 8. Modelo de dados

### 8.1. Dados externos e cache acadêmico no Redis

Os dados obtidos do SUAP são consultados no login/cache miss ou via botão de ressincronização no Dashboard, e armazenados em **cache temporário no Redis** por matrícula (`alume:academic:{matricula}`), com **TTL de 5 horas** (18.000 segundos).

O cache armazena:
- código do período letivo vigente;
- disciplinas normalizadas (`sigla`, `nome`, `total_aulas`, `aulas_cumpridas`, `faltas`, `frequencia`) e seus indicadores calculados;
- grade semanal / diários normalizados (`horarios`, `local`, `professores`);
- timestamp da última sincronização.

Esse cache é invalidado no logout para garantir renovação no próximo login, e é a fonte de dados utilizada pelo Simulador de Faltas e pelo Assistente de IA.

### 8.2. Dados de sessão e chave de API do Gemini no Redis

O Redis é o único banco de dados próprio do Alume. Além do cache acadêmico temporário, ele armazena:

1. **Sessão (`alume:session:{sid}`)** — TTL igual ao tempo restante até a expiração do `access token` do SUAP:

```json
{
  "matricula": "202700000001",
  "suap_access_token": "TOKEN_DO_SUAP"
}
```

2. **Chave de API do Gemini (`alume:apikey:{matricula}`)** — **sem prazo de expiração (sem TTL)**, armazenada **criptografada** pelo backend e removível pelo próprio usuário a qualquer momento:

```json
{
  "encrypted_key": "<ciphertext>"
}
```

---

## 9. Segurança

A segurança é um ponto central da arquitetura.

### 9.1. Regras

- não armazenar a senha do SUAP em nenhum banco de dados do Alume;
- não persistir a senha do estudante no Alume;
- armazenar o `access token` do SUAP somente no Redis, sob controle de expiração (TTL);
- não armazenar o `refresh token` do SUAP;
- não retornar os tokens do SUAP ao frontend;
- utilizar JWT assinado pelo backend para autenticar as requisições ao Alume;
- entregar o JWT do Alume somente em cookie com os atributos `HttpOnly`, `Secure` e `SameSite`;
- validar assinatura e expiração do JWT em todas as requisições protegidas;
- verificar a existência da sessão no Redis antes de permitir o acesso aos recursos autenticados;
- invalidar a sessão (remover do Redis e do cookie) no logout e quando o SUAP rejeitar o `access token` armazenado;
- validar o cabeçalho `Origin` nas requisições que alteram estado (login e logout), como proteção contra CSRF;
- utilizar HTTPS na comunicação entre o navegador e o backend;
- exigir autenticação e TLS na comunicação com o Redis;
- nunca registrar tokens, senhas ou credenciais nos logs da aplicação.

### 9.2. Autenticação por cookie HttpOnly

O JWT do Alume será armazenado **somente em cookie HttpOnly**. Ele não deve ser guardado em `localStorage`, `sessionStorage` nem em variáveis acessíveis ao JavaScript do frontend.

Consequências dessa decisão:

- scripts executados na página não conseguem ler o JWT, o que reduz o risco de roubo do token em caso de vulnerabilidade XSS;
- o navegador envia o cookie automaticamente, então o frontend deve usar `credentials: 'include'` nas requisições ao backend;
- como o envio é automático, é necessário proteger as requisições que alteram estado contra CSRF (atributo `SameSite` e validação do cabeçalho `Origin`);
- recarregar a página não encerra a sessão, pois o cookie permanece no navegador até a expiração ou o logout;
- o frontend não sabe se há sessão ativa até receber a resposta do backend, e por isso trata respostas de não autorizado redirecionando para a tela de login;
- para que o cookie seja enviado de forma confiável, frontend e backend devem estar no mesmo site (ver seção 11.7).

Apesar dessa estratégia, o frontend ainda deverá ter medidas para reduzir vulnerabilidades XSS, como evitar a execução de scripts não confiáveis e utilizar políticas de segurança de conteúdo (CSP) adequadas, pois um script malicioso ainda conseguiria disparar requisições em nome do usuário enquanto a sessão estiver ativa.

### 9.3. Limitações

- O Alume não consegue invalidar o token emitido pelo SUAP. No logout, o token deixa de ser armazenado pelo Alume, mas continua válido no SUAP até a sua própria expiração.

---

## 10. Estrutura de módulos sugerida

A organização do projeto deve seguir o modelo monolítico com separação clara entre frontend e backend.

```text
alume/
│
├── backend/
│   ├── app/
│   │   ├── auth/                       # Autenticação e gerenciamento de sessão
│   │   │   ├── router.py               # Endpoints de login e logout
│   │   │   ├── schemas.py              # Contratos de entrada e saída
│   │   │   ├── service.py              # Orquestração dos fluxos de autenticação
│   │   │   ├── jwt.py                  # Emissão e validação do JWT do Alume
│   │   │   └── session.py              # Operações de gerenciamento de sessão
│   │   │
│   │   ├── disciplines/                # Disciplinas, frequência e cache acadêmico
│   │   │   ├── router.py               # Endpoints de consulta e resync (/disciplines, /disciplines/sync)
│   │   │   ├── schemas.py              # Modelos de saída do Alume
│   │   │   ├── service.py              # Orquestração das consultas e cache
│   │   │   ├── cache.py                # Cache acadêmico temporário no Redis (TTL 5h por matrícula)
│   │   │   ├── period.py               # Modelo e seleção do período letivo vigente
│   │   │   └── calculator.py           # Cálculo de limite, faltas restantes, risco e simulação
│   │   │
│   │   ├── schedule/                   # Grade semanal de aulas (F02)
│   │   │   ├── router.py               # Endpoints /schedule e /schedule/sync
│   │   │   ├── schemas.py              # Modelos de saída da grade
│   │   │   ├── organizer.py            # Normalização de dias da semana e ordenação por horário
│   │   │   └── service.py              # Orquestração de diários com cache compartilhado no Redis
│   │   │
│   │   ├── simulator/                  # Simulador de faltas (MVP)
│   │   │   ├── router.py               # Endpoint POST /simulator
│   │   │   ├── schemas.py              # Contratos de simulação
│   │   │   └── service.py              # Simulação lendo exclusivamente do cache Redis
│   │   │
│   │   ├── api_keys/                   # Gestão da chave de API do Gemini por matrícula (MVP)
│   │   │   ├── router.py               # Endpoints GET/PUT/DELETE /api-key
│   │   │   ├── schemas.py              # Contratos de status e cadastro
│   │   │   ├── crypto.py               # Criptografia Fernet e mascaramento
│   │   │   ├── store.py                # Persistência no Redis sem TTL (alume:apikey:{matricula})
│   │   │   └── service.py              # Orquestração de cadastro, status e remoção
│   │   │
│   │   ├── assistant/                  # Assistente IA com Google Gemini e tool calling (MVP)
│   │   │   ├── router.py               # Endpoint POST /assistant/chat
│   │   │   ├── schemas.py              # Contratos de chat e histórico
│   │   │   ├── tools.py                # Ferramentas de consulta e simulação no escopo da sessão
│   │   │   ├── gemini_client.py        # Cliente REST Gemini com loop de tool calling e fallback
│   │   │   └── service.py              # Orquestração do assistente
│   │   │
│   │   ├── integrations/               # Comunicação com sistemas externos
│   │   │   └── suap/
│   │   │       ├── client.py           # Cliente HTTP assíncrono com timeout, retry e paginação
│   │   │       ├── schemas.py          # DTOs dos payloads do SUAP
│   │   │       └── mapper.py           # Conversão dos DTOs para modelos internos
│   │   │
│   │   ├── core/                       # Infraestrutura transversal
│   │   │   ├── config.py               # Configurações e variáveis de ambiente
│   │   │   ├── redis.py                # Conexão e configuração do Redis
│   │   │   ├── security.py             # Dependências do FastAPI para autenticação (sessão atual via cookie)
│   │   │   └── exceptions.py           # Exceções e handlers globais
│   │   │
│   │   └── main.py                     # Inicialização do FastAPI, CORS e registro dos routers
│   │
│   ├── tests/
│   │   ├── conftest.py                 # Fixtures globais e mocks
│   │   ├── api_keys/
│   │   ├── assistant/
│   │   ├── auth/
│   │   ├── disciplines/
│   │   ├── integrations/
│   │   ├── schedule/
│   │   └── simulator/
│   │
│   ├── pyproject.toml
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── features/
│   │   │   ├── auth/                   # Tela de login
│   │   │   │   ├── login.html
│   │   │   │   ├── login.js
│   │   │   │   └── auth-api.js         # Chamadas de login e logout
│   │   │   │
│   │   │   ├── agenda/                 # Grade semanal de aulas (F02)
│   │   │   │   ├── agenda.html
│   │   │   │   ├── agenda.js
│   │   │   │   └── schedule-api.js
│   │   │   │
│   │   │   ├── dashboard/              # Dashboard (frequência, faltas, risco e detalhamento)
│   │   │   │   ├── dashboard.html
│   │   │   │   ├── dashboard.js
│   │   │   │   ├── detail.html
│   │   │   │   ├── detail.js
│   │   │   │   ├── discipline-card.js
│   │   │   │   └── disciplines-api.js
│   │   │   │
│   │   │   ├── simulator/              # Simulador de faltas (MVP)
│   │   │   └── assistant/              # Assistente IA Gemini + gestão da chave de API (MVP)
│   │   │
│   │   └── shared/
│   │       ├── config.js               # URL base da API
│   │       ├── http-client.js          # Cliente HTTP com credentials: 'include' e tratamento de 401
│   │       ├── auth-state.js           # Rotas e redirecionamento por estado de autenticação
│   │       ├── dom.js                  # Criação segura de DOM sem innerHTML
│   │       ├── format.js               # Formatação pt-BR e rótulos de risco
│   │       ├── markdown.js             # Renderizador seguro de Markdown via DOM
│   │       ├── pwa.js                  # Registro do Service Worker (PWA)
│   │       ├── navbar.js               # Navegação lateral/inferior e botão de encerrar sessão
│   │       └── styles.css
│   │
│   ├── public/
│   │   ├── icons/
│   │   └── manifest.json
│   │
│   ├── sw.js                           # Service Worker na raiz do frontend (escopo '/')
│   └── index.html
│
├── docs/
├── .gitignore
└── README.md
```

### 10.1. Justificativa

Essa organização separa claramente:

- regras de negócio por funcionalidade;
- comunicação com sistemas externos;
- apresentação do frontend;
- autenticação e gerenciamento de sessão;
- infraestrutura compartilhada;
- testes das funcionalidades e integrações.

O padrão *folder by feature* é adequado ao projeto porque o sistema é pequeno, mas já possui responsabilidades bem definidas: autenticação, disciplinas e frequência.

A separação entre `jwt.py`, `session.py` e `redis.py` também evita concentrar responsabilidades distintas em um único módulo:

- `jwt.py`: emissão e validação do JWT do Alume;
- `session.py`: criação, consulta e encerramento das sessões;
- `redis.py`: conexão e configuração do Redis.

O módulo `core/security.py` contém apenas as dependências do FastAPI que obtêm a sessão atual a partir do cookie, utilizando `jwt.py` e `session.py`, sem duplicar a lógica de emissão ou validação do JWT.

Essa organização facilita a manutenção e permite o crescimento incremental sem introduzir complexidade desnecessária.

---

## 11. Decisões de arquitetura

### 11.1. Autenticação com JWT próprio e sessões no Redis

O Alume utilizará um JWT próprio para autenticar as requisições do navegador ao backend.

Esse token será emitido após a autenticação bem-sucedida no SUAP e conterá inicialmente:

- `sid`: identificador único da sessão;
- `exp`: instante de expiração do token, igual ao do `access token` do SUAP.

O identificador `sid` será utilizado para relacionar o JWT à sessão armazenada no Redis.

A chave de armazenamento seguirá o padrão:

```text
alume:session:{sid}
```

O valor armazenará o `access token` retornado pelo SUAP. O `refresh token` é descartado: o Alume não renova tokens do SUAP.

O Redis também será responsável por controlar o TTL da sessão, igual ao tempo restante até a expiração do `access token` do SUAP. Dessa forma, o JWT do Alume, o token do SUAP e a sessão no Redis expiram no mesmo instante. Quando isso ocorre, a sessão é apagada do Redis e o estudante precisa fazer login novamente.

O navegador receberá somente o JWT do Alume. O token do SUAP permanecerá sob responsabilidade do backend, não sendo exposto ao cliente.

Essa abordagem separa duas responsabilidades:

- o JWT do Alume identifica e autentica a sessão nas requisições ao backend;
- o Redis mantém os dados necessários para validar a existência da sessão e acessar a API do SUAP.

A validação de uma requisição protegida dependerá tanto da validade do JWT quanto da existência da sessão correspondente no Redis. Isso permite revogar sessões imediatamente, sem aguardar a expiração do JWT.

O Redis será uma dependência necessária para as operações autenticadas. Caso esteja indisponível, o backend não conseguirá confirmar a existência das sessões e deverá rejeitar temporariamente as requisições protegidas.

Como o cookie do JWT permanece no navegador até a expiração, uma sessão só fica abandonada no Redis se o estudante apagar os cookies sem fazer logout. Nesse caso, o TTL funciona como mecanismo de limpeza.

### 11.2. JWT em cookie HttpOnly

O JWT do Alume será guardado em cookie HttpOnly, e não em memória do frontend nem em `localStorage` ou `sessionStorage`.

Motivos:

- o JWT fica inacessível ao JavaScript, o que reduz o impacto de uma vulnerabilidade XSS;
- recarregar a página ou reabrir o PWA não obriga o estudante a se autenticar de novo;
- o frontend com várias páginas HTML consegue navegar entre as telas sem perder a autenticação.

Implicações:

- o cookie deve ter os atributos `HttpOnly`, `Secure` e `SameSite=Lax`;
- o frontend deve enviar as requisições com `credentials: 'include'`;
- as requisições que alteram estado devem ser protegidas contra CSRF, com validação do cabeçalho `Origin`;

### 11.3. Frontend responsivo

O Alume deve ser implementado como uma aplicação web responsiva, com suporte a PWA.

O frontend inicial será desenvolvido em HTML, Bootstrap e JavaScript, com possibilidade de migração para React em versões futuras.

O frontend será organizado por feature (`auth`, `dashboard`, `agenda`, `simulator`, `assistant`), para facilitar a evolução modular sem perder a simplicidade do MVP.

### 11.4. Backend em FastAPI

O backend será implementado em FastAPI, com Pydantic para validação de dados e HTTPX para requisições HTTP assíncronas ao SUAP e à API REST do Google Gemini.

Essa escolha facilita o desenvolvimento, a validação de contratos e a integração com operações assíncronas.

Além disso, o backend utiliza o Redis para armazenar sessões (com TTL do token SUAP), cache acadêmico temporário por matrícula (TTL de 5 horas) e chaves de API do Gemini criptografadas (sem TTL).

### 11.5. Backend como camada de orquestração

Mesmo sendo um sistema simples, o backend deve existir para:

- esconder detalhes da API externa;
- controlar a autenticação e as sessões;
- emitir e validar os JWTs do Alume;
- acessar o Redis para recuperar o token do SUAP;
- centralizar a lógica de cálculo dos indicadores;
- disponibilizar endpoints claros para o frontend.

### 11.6. Cálculo derivado em serviço dedicado

A lógica de limite de faltas, faltas restantes e risco deve estar em um serviço independente, facilitando manutenção e testes.

O serviço deverá receber os dados necessários e retornar os indicadores calculados, sem depender diretamente do cliente HTTP ou do Redis.

### 11.7. Deploy inicial

A arquitetura de deploy inicial será:

- frontend: Vercel;
- backend: Vercel;
- Redis: serviço externo gerenciado, compatível com a execução serverless.

Essa estratégia contempla a simplicidade operacional e o baixo custo inicial.

O frontend estático será responsável pela interface do usuário, enquanto o backend atenderá às rotas de autenticação, consulta e cálculo.

O Redis será mantido como infraestrutura externa, permitindo que diferentes instâncias do backend acessem o mesmo armazenamento de sessões. Essa continuidade depende da disponibilidade e conectividade do serviço Redis.

---

## 12. Considerações de desempenho e disponibilidade

### 12.1. Desempenho

- dados de disciplinas e frequência devem ser carregados em lote sempre que possível;
- a paginação das rotas de disciplinas e de diários deve ser tratada corretamente;
- o backend deve utilizar operações assíncronas para comunicação HTTP;
- chamadas externas devem possuir timeout e política de retry controlada.

O Redis será utilizado como cache temporário de informações acadêmicas por matrícula (disciplinas, frequência, faltas, diários e indicadores calculados) com **TTL de 5 horas**, invalidado no logout e renovável via botão de ressincronização no Dashboard.

O objetivo é reduzir requisições repetidas à API do SUAP, melhorar o desempenho da aplicação e viabilizar o Simulador de Faltas e o Assistente de IA sem consultar o SUAP a cada interação.

### 12.2. Disponibilidade

O sistema depende da disponibilidade do SUAP e do Redis.

Portanto, a arquitetura precisa contar com:

- tratamento de falhas em chamadas externas;
- mensagens claras para o usuário;
- identificação de indisponibilidade do SUAP;
- timeouts e tentativas de repetição controladas;
- tratamento de falhas de conexão com o Redis.

Enquanto houver cache acadêmico válido no Redis (TTL de 5 horas), o Dashboard, Detalhamento, Agenda e Simulador continuam acessíveis mesmo diante de oscilações pontuais do SUAP; em caso de *cache miss* ou resync manual com o SUAP fora do ar, o sistema informa claramente a indisponibilidade.

A indisponibilidade do Redis também impede a validação das sessões, afetando temporariamente o acesso às funcionalidades autenticadas.

---

## 13. Riscos e pendências

### 13.1. Riscos técnicos

- instabilidade da API do SUAP;
- variação dos payloads da API;
- necessidade de controle de paginação e filtros;
- indisponibilidade ou falha de conexão com o Redis;
- ataques CSRF, por causa do envio automático do cookie;
- vulnerabilidades XSS, que permitiriam disparar requisições em nome do usuário enquanto a sessão estiver ativa;
- limitações ou incompatibilidades entre o ambiente serverless e o serviço Redis escolhido;
- o token do SUAP não pode ser invalidado pelo Alume e permanece válido até expirar, mesmo após o logout.

### 13.2. Pendências técnicas

- escolher o provedor do Redis e validar sua compatibilidade com o ambiente de deploy (incluindo persistência para chaves de API sem TTL e política `volatile-lru`);

### 13.3. Pendências de negócio

- Faixas de risco definidas: Estável ($P_c < 50\%$), Em risco ($50\% \le P_c < 80\%$) e Crítico ($P_c \ge 80\%$).

---

## 14. Conclusão

A arquitetura do Alume deve ser simples, orientada à integração com o SUAP e centrada na separação de responsabilidades.

O projeto utiliza um backend em FastAPI, responsável pela autenticação, gerenciamento das sessões, integração com o SUAP e com o Google Gemini, cache temporário e processamento dos indicadores. O Redis atua como banco de dados em memória para sessões (`alume:session:{sid}`), cache acadêmico por matrícula com TTL de 5 horas (`alume:academic:{matricula}`) e chave de API criptografada sem TTL (`alume:apikey:{matricula}`), enquanto o navegador usa um JWT próprio do Alume em cookie HttpOnly. A sessão expira junto com o token do SUAP, sem uso de refresh.

A solução prioriza:

- autenticação segura e controle de sessão;
- isolamento do token do SUAP e da chave de API do Gemini no backend;
- cache acadêmico de 5 horas com ressincronização manual no Dashboard;
- processamento dos indicadores de frequência, grade semanal, simulação e assistente com *tool calling*;
- apresentação intuitiva, responsiva e instalável como PWA.
