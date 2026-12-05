# Chatbot de Atendimento ao Aluno: Instituto Horizonte

Assistente conversacional com **1 agente generalista + 3 agentes especialistas**, chat web para o aluno e painel de acompanhamento para a gerência.

Projeto final da disciplina de Inteligência Artificial (Projeto de Extensão: IA Conversacional).
**Autor:** Giovanne Batista da Silva.
O Instituto Horizonte é um **case fictício**: os dados da base de conhecimento são sintéticos e não devem ser usados como informação real de nenhuma instituição.

## Demonstração online

- **Chat do aluno:** chatbot-horizonte.vercel.app

## O que o projeto entrega

- **Chat web** (`/`): o aluno conversa livremente, sem login, com histórico mantido entre mensagens.
- **Generalista + 3 especialistas**: o generalista cumprimenta, entende a intenção e roteia para o especialista certo.
  - Matrícula e documentos
  - Calendário acadêmico e financeiro
  - Disciplinas e vida acadêmica
- **Base de conhecimento no banco** (Supabase): atualizável sem mexer no código.
- **Tratamento do que o bot não sabe**: ele não inventa; registra a dúvida e encaminha.
- **Análise de cada conversa**: assunto e sentimento salvos no banco.
- **Dashboard da gerência** (`/dashboard.html`): conversas por dia, assuntos, sentimento ao longo do tempo, dúvidas sem resposta e conversas recentes. Exige login.
- **Resiliência**: retry e modelo reserva quando o provedor de IA falha.
- **Automação com n8n**: relatório diário da gerência enviado pelo Telegram (opcional).
- **Testes automatizados** (pytest), empacotamento com Docker e publicação na Vercel.

## Arquitetura

```mermaid
flowchart LR
    A[Aluno: chat web] --> B[FastAPI  POST /chat]
    B --> C{Generalista: classifica a intenção}
    C -->|matrícula| D[Especialista 1]
    C -->|calendário e financeiro| E[Especialista 2]
    C -->|disciplinas| F[Especialista 3]
    C -->|saudação, fora de escopo, humano| G[Resposta direta]
    D & E & F --> H[(Supabase: base de conhecimento)]
    D & E & F & C --> I[LLM Gemini via API compatível com OpenAI]
    B --> J[(Supabase: conversas, mensagens, encaminhamentos)]
    B -.segundo plano.-> K[Análise de assunto e sentimento]
    L[Gerência] --> M[Dashboard + login] --> J
```

Decisões principais:

- A orquestração é feita no próprio backend (FastAPI), sem N8N, e o canal é web, sem WAHA/WhatsApp.
- A base de conhecimento de cada especialista é enviada inteira no prompt. Com dezenas de itens por especialista isso é mais simples e mais preciso que busca vetorial. O ponto de troca está isolado em `app/services/knowledge.py`.
- Os especialistas respondem em JSON (`resposta`, `encontrou_na_base`, `precisa_humano`), o que permite distinguir "respondi" de "não sei" e de "preciso de uma pessoa".

## Estrutura de pastas

```
chatbot-horizonte/
├── app/
│   ├── main.py              # rotas da API e servidor das páginas (public/)
│   ├── auth.py              # login da gerência (token assinado)
│   ├── config.py            # configurações lidas do .env
│   ├── agents/              # generalista.py, base.py e os 3 especialistas
│   ├── services/            # llm.py (retry e reserva), knowledge.py, analysis.py, metrics.py
│   └── db/                  # supabase.py, repository.py, schema.sql, migrations/
├── public/                  # index.html (chat) e dashboard.html (gerência)
├── n8n/                     # fluxo do relatório diário (exportado do n8n)
├── scripts/seed_knowledge.py
├── data/knowledge_sample.json
├── tests/                   # testes automatizados
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Como rodar do zero

### 1. Supabase (banco de dados)

1. Crie um projeto em [supabase.com](https://supabase.com).
2. No **SQL Editor**, rode todo o conteúdo de `app/db/schema.sql`. Ele cria as tabelas (`conversations`, `messages`, `knowledge_base`, `escalations`) e as permissões do backend.
3. Anote a **URL do projeto** (botão *Connect*) e crie uma **secret key** (`sb_secret_...`) em *Project Settings > API Keys*.

### 2. Chave do LLM

Crie uma chave em [Google AI Studio](https://aistudio.google.com) e confira, em *Limite de taxa*, quais modelos de texto estão liberados na sua conta. Os nomes de modelos mudam com o tempo.

### 3. Variáveis de ambiente

```
cp .env.example .env
```

| Variável | Para que serve |
|---|---|
| `XAI_API_KEY` | chave do provedor de LLM |
| `XAI_BASE_URL` | endereço da API compatível com OpenAI (padrão do exemplo: Gemini) |
| `XAI_MODEL` | modelo principal (ex.: `gemini-3.5-flash-lite`) |
| `XAI_FALLBACK_MODEL` | modelo reserva, usado se o principal falhar (opcional) |
| `SUPABASE_URL`, `SUPABASE_KEY` | URL e secret key do Supabase |
| `DASHBOARD_USER`, `DASHBOARD_PASSWORD` | login da gerência |
| `AUTH_SECRET` | segredo que assina os tokens: `python -c "import secrets; print(secrets.token_hex(32))"` |
| `HISTORY_LIMIT` | mensagens anteriores enviadas ao modelo (padrão 10) |

> Os nomes `XAI_*` vêm do projeto original, que usava o Grok. Funcionam com qualquer provedor compatível com a API da OpenAI.

### 4. Instalar e carregar a base

```
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m scripts.seed_knowledge
```

O seed carrega `data/knowledge_sample.json`. Para carregar outro arquivo: `python -m scripts.seed_knowledge caminho/arquivo.json`.

### 5. Subir

```
uvicorn app.main:app --reload
```

- Chat do aluno: http://localhost:8000/
- Painel da gerência: http://localhost:8000/dashboard.html
- Documentação interativa da API: http://localhost:8000/docs

### Com Docker

```
docker compose up --build
```

Precisa do arquivo `.env` preenchido na mesma pasta. A aplicação sobe na porta 8000.

## Como atualizar a base de conhecimento

A base fica na tabela `knowledge_base` (`especialista`, `categoria`, `pergunta`, `resposta`, `ativo`).

- **Pelo Supabase**: edite ou insira linhas no *Table Editor*. A mudança vale na próxima pergunta, sem reiniciar.
- **Por arquivo**: monte um JSON no formato de `data/knowledge_sample.json` e rode o seed. Rodar o seed duas vezes duplica os itens.
- Para desativar um item sem apagar, troque `ativo` para `false`.
- Os itens de exemplo começam com `[EXEMPLO]`. Para removê-los: `delete from knowledge_base where resposta like '[EXEMPLO]%';`

## Tipos de encaminhamento

Registrados na tabela `escalations`, coluna `tipo`:

| Tipo | Quando acontece | Conta como escalonamento? |
|---|---|---|
| `humano` | o aluno pede uma pessoa, está muito insatisfeito ou o caso exige análise individual | sim |
| `sem_resposta` | a base de conhecimento não cobre a pergunta (o motivo guarda a pergunta) | sim; mostra o que falta na base |
| `erro_tecnico` | o provedor de IA falhou mesmo após retry e modelo reserva | não (é métrica de estabilidade) |

## Resiliência do provedor de IA

- Erro 500/503 ou timeout: uma nova tentativa no mesmo modelo e depois o modelo reserva.
- Erro 429 (limite) ou 404 (modelo indisponível): vai direto ao modelo reserva.
- Erro 401/403 (chave inválida): falha na hora, pois o reserva usaria a mesma chave.
- Resposta que não é JSON válido: nova tentativa e depois o reserva.
- Se tudo falhar, o aluno recebe uma mensagem de instabilidade e o caso fica registrado como `erro_tecnico`.

## API

| Rota | Descrição | Acesso |
|---|---|---|
| `POST /chat` | `{message, conversation_id?}` devolve `{conversation_id, reply, agent, escalated, handoff}` | público |
| `GET /conversations/{id}/messages` | histórico da conversa | público (exige conhecer o id) |
| `GET /health` | verificação de funcionamento | público |
| `POST /auth/login` | `{usuario, senha}` devolve um token | público |
| `GET /dashboard/metrics?days=30` | métricas agregadas (7 a 90 dias) | exige token da gerência |

## Testes

```
pip install -r requirements-dev.txt
python -m pytest
```

Os testes não usam rede nem chaves reais. Cobrem retry e modelo reserva, classificação dos encaminhamentos, regras da rota `/chat`, agregação das métricas e o login.

## Segurança e privacidade

- O `.env` não é versionado (está no `.gitignore`). A secret key do Supabase fica só no backend.
- O dashboard exige login: token assinado (HMAC-SHA256) com validade de 8 horas e bloqueio após 5 tentativas erradas por minuto.
- Nenhum dado real de aluno foi usado; o case é fictício.

## Publicação

### Vercel (versão online)

1. Suba o projeto para o GitHub. O `.env`, o `.venv` e o `venv` **não** podem ir junto.
2. Na [Vercel](https://vercel.com), use **Add New > Project** e importe o repositório. O framework é detectado (FastAPI); deixe os comandos de build em branco.
3. Cadastre em **Environment Variables** as mesmas variáveis do `.env`.
4. Clique em **Deploy**. Cada novo `git push` publica de novo.

Particularidades do ambiente serverless, já tratadas no código:

- As páginas ficam na pasta `public/`, que a Vercel serve pela própria rede de entrega. Localmente (e no Docker) a API continua servindo essa pasta.
- Com a variável `VERCEL` presente, a análise de assunto e sentimento roda **antes** de responder, porque trabalho feito depois da resposta pode ser interrompido. Cada resposta fica alguns segundos mais lenta.
- O bloqueio de tentativas de login fica na memória de cada instância e não vale entre instâncias.

### Túnel temporário (demonstração, sem conta)

Com a aplicação rodando na sua máquina, `cloudflared tunnel --url http://localhost:8000` gera um link público que dura enquanto o comando estiver aberto.

### Outras hospedagens

O `Dockerfile` permite publicar em serviços como o Render. Nesse caso, a porta deve vir da variável `PORT` do serviço, e as variáveis do `.env` são cadastradas no painel dele.

## Automação com n8n (opcional)

O atendimento ao aluno roda inteiro no backend. O n8n é usado só como camada de automação em volta da API: o fluxo `n8n/relatorio-diario.json` envia à gerência, todo dia às 8h, um resumo das métricas.

**Nós do fluxo:** agendamento diário, login (`POST /auth/login`), métricas (`GET /dashboard/metrics?days=7`), montagem do texto (Code) e envio pelo Telegram.

Como usar:

1. Suba o n8n com Docker:
   ```
   docker volume create n8n_data
   docker run -it --rm --name n8n -p 5678:5678 \
     -e GENERIC_TIMEZONE=America/Fortaleza -e TZ=America/Fortaleza \
     -v n8n_data:/home/node/.n8n docker.n8n.io/n8nio/n8n
   ```
2. Abra http://localhost:5678, crie a conta e importe o arquivo (menu do fluxo > **Import from file**).
3. Recrie as credenciais, que não vão no arquivo: o usuário e a senha da gerência (Custom Auth, no nó de login) e o token de um bot do Telegram (criado pelo @BotFather), mais o Chat ID de destino.
4. Troque a URL dos nós pelo endereço da sua API e ative o fluxo.

O n8n roda localmente, então o relatório só é enviado enquanto ele estiver ligado no horário agendado.

## Limitações conhecidas

- A pesquisa de campo teve apenas 3 respostas, abaixo do mínimo de 30 pedido na atividade.
- A base de conhecimento é fictícia e de tamanho reduzido.
- O canal é apenas web; não há integração com WhatsApp.
- O encaminhamento a humano é apenas registrado no banco: não há fila de atendimento nem notificação.
- Existe um único usuário de gerência, definido no `.env`.
- Na Vercel, o bloqueio de tentativas de login não vale entre instâncias.
- O fluxo do n8n roda localmente e só dispara com o n8n ligado.
- A análise de sentimento é feita por LLM e não foi validada contra avaliação humana.
- O dashboard lê até 1000 registros por consulta.

Detalhes, testes realizados e próximos passos estão no relatório técnico.
