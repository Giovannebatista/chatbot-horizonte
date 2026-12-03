import os

# Variáveis de ambiente têm prioridade sobre o .env: os testes nunca usam chaves reais.
os.environ["XAI_API_KEY"] = "test-key"
os.environ["XAI_MODEL"] = "modelo-principal"
os.environ["XAI_FALLBACK_MODEL"] = "modelo-reserva"
os.environ["SUPABASE_URL"] = "https://example.supabase.co"
os.environ["SUPABASE_KEY"] = "test"
os.environ["DASHBOARD_USER"] = "gerente"
os.environ["DASHBOARD_PASSWORD"] = "senha-de-teste"
os.environ["AUTH_SECRET"] = "segredo-de-teste"
