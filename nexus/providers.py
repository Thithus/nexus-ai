"""Provider adapters. No model is granted operating-system tools."""
import httpx

class ProviderError(Exception):
    pass

def available(s):
    return {
        "offline": {"configured": True, "model": "", "external": False},
        "groq": {"configured": bool(s.cloud and s.groq_key and s.groq_free_confirmed and s.groq_model), "model": s.groq_model, "external": True},
        "local": {"configured": True, "model": s.model, "external": False},
        "openai": {"configured": bool(s.cloud and s.openai_key and s.openai_model), "model": s.openai_model, "external": True},
        "anthropic": {"configured": bool(s.cloud and s.anthropic_key and s.anthropic_model), "model": s.anthropic_model, "external": True},
    }

def local_status():
    try:
        with httpx.Client(timeout=2, trust_env=False) as c:
            r=c.get("http://127.0.0.1:11434/api/tags")
            r.raise_for_status()
            return {"online":True,"models":[m["name"] for m in r.json().get("models",[])]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return {"online":False,"models":[]}

def complete(settings, provider, system, messages):
    if not available(settings).get(provider,{}).get("configured"):
        raise ProviderError("Provider is disabled or not configured.")
    try:
        with httpx.Client(timeout=httpx.Timeout(120,connect=5),trust_env=False) as c:
            if provider == "local":
                r=c.post("http://127.0.0.1:11434/api/chat",json={"model":settings.model,"messages":[{"role":"system","content":system},*messages],"stream":False,"keep_alive":"0s","options":{"num_ctx":2048,"num_predict":384}})
                r.raise_for_status()
                result=r.json()["message"]["content"]
            elif provider == "groq":
                payload={"model":settings.groq_model,"messages":[{"role":"system","content":system},*messages],"max_completion_tokens":1024}
                if settings.groq_model.startswith("openai/gpt-oss-"):
                    payload["reasoning_effort"]="low"
                r=c.post("https://api.groq.com/openai/v1/chat/completions",headers={"Authorization":"Bearer "+settings.groq_key},json=payload)
                r.raise_for_status()
                result=r.json()["choices"][0]["message"]["content"]
            elif provider == "openai":
                r=c.post("https://api.openai.com/v1/chat/completions",headers={"Authorization":"Bearer "+settings.openai_key},json={"model":settings.openai_model,"messages":[{"role":"system","content":system},*messages],"max_completion_tokens":512})
                r.raise_for_status()
                result=r.json()["choices"][0]["message"]["content"]
            elif provider == "anthropic":
                r=c.post("https://api.anthropic.com/v1/messages",headers={"x-api-key":settings.anthropic_key,"anthropic-version":"2023-06-01"},json={"model":settings.anthropic_model,"system":system,"messages":messages,"max_tokens":512})
                r.raise_for_status()
                result="\n".join(b["text"] for b in r.json()["content"] if b.get("type")=="text")
            else:
                raise ProviderError("Select a configured AI model.")
            if not isinstance(result,str) or not result.strip():
                raise ProviderError("Provider returned no text.")
            return result[:16000]
    except httpx.TimeoutException:
        raise ProviderError("AI request timed out. Try a smaller model or shorter prompt.") from None
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 429:
            raise ProviderError("Provider rate limit reached. Wait and try later. No automatic retry or paid fallback.") from None
        raise ProviderError(f"Provider returned HTTP {e.response.status_code}. Check the model, quota and configuration.") from None
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        raise ProviderError("Provider unavailable. For local AI, start Ollama and download the configured model.") from None
