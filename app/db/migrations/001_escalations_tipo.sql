-- Rode no SQL Editor do Supabase (projeto que já tem as tabelas criadas)

alter table escalations
  add column if not exists tipo text not null default 'humano'
  check (tipo in ('humano', 'sem_resposta', 'erro_tecnico'));

-- Reclassifica o que já existia pelo texto do motivo
update escalations set tipo = 'erro_tecnico' where motivo ilike 'Erro técnico%';
update escalations set tipo = 'sem_resposta' where motivo ilike 'Informação não encontrada%';

-- Erro técnico não conta como conversa escalada
update conversations c set escalated = false
where not exists (
  select 1 from escalations e
  where e.conversation_id = c.id and e.tipo <> 'erro_tecnico'
);
