# Alume

Plataforma web (PWA) para acompanhamento e gerenciamento de frequência acadêmica de estudantes do **Instituto Federal de Sergipe (IFS — Campus Aracaju)**, integrada à API do **SUAP** e ao **Google Gemini**.

## Funcionalidades

- **Autenticação integrada ao SUAP (`POST /auth/login`, `POST /auth/logout`):** JWT próprio em cookie `HttpOnly`, token do SUAP isolado no Redis, sem persistência de senha.
- **Dashboard e Detalhamento (`GET /disciplines`, `GET /disciplines/{sigla}`, `POST /disciplines/sync`):** consulta o período letivo vigente dinamicamente via `/api/ensino/periodos/`, calcula limite de faltas ($\lfloor Q \times 0{,}25 \rfloor$), faltas restantes ($\max(L - F, 0)$) e risco (`estavel` < 50%, `em_risco` 50%–79%, `critico` ≥ 80%), com cache no Redis de 5 horas por matrícula e botão de ressincronização manual.
- **Minha Agenda (`GET /schedule`, `POST /schedule/sync`):** grade semanal de aulas da semana vigente a partir de `/api/ensino/diarios/{semestre}/`, compartilhando o cache de 5 horas no Redis.
- **Simulador de Faltas (`POST /simulator`):** simula ausências futuras diretamente sobre o cache no Redis (sem consultar o SUAP nem alterar registros oficiais), projetando frequência com base em `ch_cumprida_aula`.
- **Chave de API do Gemini (`GET/PUT/DELETE /api-key`):** armazenamento criptografado (Fernet) no Redis por matrícula, sem prazo de expiração e removível pelo usuário.
- **Assistente Inteligente de Frequência (`POST /assistant/chat`):** conversa em linguagem natural com Google Gemini e *tool calling* (situação geral, disciplina específica, alertas, próximas aulas e simulação).
- **Feedback e Insights (`GET/PUT /feedback/me`, `GET /feedback/insights`):** questionário de avaliação do MVP armazenado no Redis por matrícula, com painel resumido de insights restrito à conta administradora.
- **PWA e Mobile:** instalável via `manifest.json` + Service Worker (`sw.js`, nunca cacheando rotas de API) e barra de navegação inferior fixa em dispositivos móveis.

## Estrutura do projeto

```text
alume-mvp/
├── backend/          # API FastAPI, Redis, integração SUAP e Google Gemini
├── frontend/         # Interface HTML/CSS/JS modular + PWA (manifest.json, sw.js)
├── docs/             # Concepção, domínio, requisitos, arquitetura, DDFs e protótipos
└── start.bat         # Script de inicialização local (Windows)
```

## Como executar localmente

### Pré-requisitos
- Python 3.11+
- Redis em execução (padrão: `redis://localhost:6379/0`)

### 1. Configurar o backend
```bash
cd backend
cp .env.example .env
# Edite .env definindo um JWT_SECRET forte (mínimo 32 caracteres)
```

Instalar dependências (em ambiente virtual `.venv`):
```bash
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### 2. Iniciar backend e frontend
No Windows, execute `start.bat` na raiz do projeto, ou rode manualmente:
```bash
# Terminal 1 (Backend - porta 8000)
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000 --reload

# Terminal 2 (Frontend - porta 5500)
cd frontend
python -m http.server 5500
```

Acesse **`http://localhost:5500`** (use `localhost`, e não `127.0.0.1`, para preservar o envio do cookie `SameSite=Lax`).

## Testes automatizados

```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```

## Deploy gratuito (Upstash + Render + Vercel)

1. **Redis (Upstash):** crie um banco Redis no [Upstash](https://upstash.com/) e copie a URL `rediss://...`.
2. **Backend (Render):** conecte o repositório no [Render](https://render.com/) (ele detecta automaticamente o `render.yaml` na raiz, ou configure *Root Directory*: `backend`, *Build*: `pip install -r requirements.txt`, *Start*: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`). Preencha as variáveis:
   - `REDIS_URL`: URL `rediss://...` do Upstash
   - `JWT_SECRET` e `API_KEY_ENCRYPTION_SECRET`: segredos aleatórios (32+ caracteres)
   - `COOKIE_SECURE=true`
   - `ALLOWED_ORIGINS`: `["https://SEU-PROJETO.vercel.app"]`
3. **Frontend (Vercel):** antes de publicar a pasta `frontend/` na [Vercel](https://vercel.com/), substitua `https://SEU-BACKEND.onrender.com` pela URL real do seu serviço no Render dentro de `frontend/vercel.json` (isso mantém frontend e `/api` no mesmo domínio para preservar cookies `SameSite=Lax` e o PWA).

