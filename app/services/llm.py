"""Cliente do LLM (API compatível com OpenAI) com retry e modelo reserva.

Estratégia por chamada:
  - 503/500/timeout/conexão: tenta de novo 1 vez no mesmo modelo, depois passa ao reserva.
  - 429 (limite) e 404 (modelo sem acesso): passa direto ao reserva (outra cota/outro modelo).
  - 401/403 (chave inválida): falha na hora, o reserva usaria a mesma chave.
  - JSON inválido: tenta de novo, depois passa ao reserva.
"""
import json
import logging
import re
import time
from functools import lru_cache

import openai
from openai import OpenAI

from app.config import get_settings

log = logging.getLogger(__name__)


class LLMError(Exception):
    pass


class _BadJSON(Exception):
    pass


RETRY_SAME_MODEL = {500, 502, 503, 504, 408, 409}
ATTEMPTS_PER_MODEL = 2
BACKOFF_SECONDS = 1.5


@lru_cache
def _client() -> OpenAI:
    s = get_settings()
    # max_retries=0: o controle de retry é feito aqui, para poder trocar de modelo
    return OpenAI(api_key=s.xai_api_key, base_url=s.xai_base_url, timeout=30, max_retries=0)


def _models() -> list[str]:
    s = get_settings()
    models = [s.xai_model]
    if s.xai_fallback_model and s.xai_fallback_model != s.xai_model:
        models.append(s.xai_fallback_model)
    return models


def _parse_json(raw: str) -> dict:
    raw = re.sub(r"^```(?:json)?|```$", "", raw.strip(), flags=re.MULTILINE).strip()
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise _BadJSON(raw[:200]) from exc
    if not isinstance(data, dict):
        raise _BadJSON(raw[:200])
    return data


def _call(model: str, system: str, messages: list[dict], temperature: float) -> dict:
    resp = _client().chat.completions.create(
        model=model,
        temperature=temperature,
        response_format={"type": "json_object"},
        messages=[{"role": "system", "content": system}, *messages],
    )
    return _parse_json(resp.choices[0].message.content or "")


def chat_json(system: str, messages: list[dict], temperature: float = 0.2) -> dict:
    """Chama o modelo e devolve um dict (o prompt deve exigir resposta em JSON)."""
    models = _models()
    last_error: Exception | None = None

    for model in models:
        for attempt in range(1, ATTEMPTS_PER_MODEL + 1):
            has_more_attempts = attempt < ATTEMPTS_PER_MODEL
            try:
                result = _call(model, system, messages, temperature)
                if model != models[0]:
                    log.warning("Resposta gerada pelo modelo reserva: %s", model)
                return result

            except openai.APIStatusError as exc:
                last_error = exc
                code = exc.status_code
                if code in (401, 403):
                    raise LLMError(f"Chave de API recusada ({code}). Verifique XAI_API_KEY.") from exc
                if code in RETRY_SAME_MODEL and has_more_attempts:
                    log.warning("Modelo %s retornou %s; tentando de novo.", model, code)
                    time.sleep(BACKOFF_SECONDS)
                    continue
                log.warning("Modelo %s indisponível (%s); passando ao próximo.", model, code)
                break

            except openai.APIConnectionError as exc:  # inclui timeout
                last_error = exc
                if has_more_attempts:
                    log.warning("Falha de conexão com %s; tentando de novo.", model)
                    time.sleep(BACKOFF_SECONDS)
                    continue
                break

            except _BadJSON as exc:
                last_error = exc
                log.warning("Modelo %s devolveu JSON inválido: %s", model, exc)
                if has_more_attempts:
                    continue
                break

    raise LLMError(f"Todos os modelos falharam. Último erro: {last_error}")
