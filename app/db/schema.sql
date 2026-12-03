-- Rode no SQL Editor do Supabase

create extension if not exists "pgcrypto";

create table if not exists conversations (
  id uuid primary key default gen_random_uuid(),
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  assunto text,          -- matricula | financeiro | disciplinas | outro
  sentimento text,       -- positivo | neutro | negativo | muito_negativo
  escalated boolean not null default false
);

create table if not exists messages (
  id bigserial primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  role text not null check (role in ('user', 'assistant')),
  content text not null,
  agent text,            -- generalista | matricula | financeiro | disciplinas
  created_at timestamptz not null default now()
);
create index if not exists idx_messages_conv on messages(conversation_id, created_at);

create table if not exists knowledge_base (
  id bigserial primary key,
  especialista text not null check (especialista in ('matricula', 'financeiro', 'disciplinas')),
  categoria text,
  pergunta text not null,
  resposta text not null,
  ativo boolean not null default true,
  updated_at timestamptz not null default now()
);
create index if not exists idx_kb_esp on knowledge_base(especialista) where ativo;

create table if not exists escalations (
  id bigserial primary key,
  conversation_id uuid not null references conversations(id) on delete cascade,
  -- humano: aluno pediu/precisa de pessoa | sem_resposta: base não cobre a pergunta
  -- erro_tecnico: falha do LLM (não é atendimento; ignorar nas métricas de escalonamento)
  tipo text not null default 'humano' check (tipo in ('humano', 'sem_resposta', 'erro_tecnico')),
  motivo text not null,
  resolved boolean not null default false,
  created_at timestamptz not null default now()
);

-- Permissões para o backend (secret key / service_role)
grant usage on schema public to service_role;
grant all on all tables in schema public to service_role;
grant all on all sequences in schema public to service_role;
alter default privileges in schema public grant all on tables to service_role;
alter default privileges in schema public grant all on sequences to service_role;
