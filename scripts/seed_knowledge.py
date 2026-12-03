"""Carrega a base de conhecimento no Supabase a partir de um JSON.

Uso: python -m scripts.seed_knowledge [data/knowledge_sample.json]
Os itens do exemplo estão marcados com [EXEMPLO]: substitua pelo conteúdo real do case.
"""
import json
import sys
from app.db.supabase import get_client

path = sys.argv[1] if len(sys.argv) > 1 else "data/knowledge_sample.json"
with open(path, encoding="utf-8") as f:
    items = json.load(f)

get_client().table("knowledge_base").insert(items).execute()
print(f"{len(items)} itens inseridos de {path}")
