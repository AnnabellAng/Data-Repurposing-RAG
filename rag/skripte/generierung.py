"""Generierungsschritt: baut den Prompt aus Frage und Chunks und ruft qwen3.5 ueber Ollama auf.
Bedingung C (ohne Kontext): chunks=None. Sampling und Prompts aus konfiguration.yaml, Seeds 42 bis 46."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import requests

from konfiguration import load_config


def _format_context(chunks: list[dict]) -> str:
    """Kontextblock aus den Top-k-Chunks, nummeriert [1] bis [k]."""
    sortiert = sorted(chunks, key=lambda c: c.get("score", 0.0), reverse=True)
    return "\n\n".join(f"[{i}] {c['text']}" for i, c in enumerate(sortiert, start=1))


def build_prompt(frage: str, chunks: list[dict] | None, gen_cfg: dict) -> tuple[list[dict], str]:
    """Nachrichtenliste im Ollama-Chat-Format (mit oder ohne Kontext)."""
    if chunks:
        context = _format_context(chunks)
        system_prompt = gen_cfg["system_prompt"]
        user_msg = f"Context:\n{context}\n\nQuestion: {frage}"
    else:
        context = ""
        system_prompt = gen_cfg["system_prompt_no_context"]
        user_msg = f"Question: {frage}"
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_msg},
    ]
    return messages, context


@dataclass
class GenerationResult:
    run_idx: int
    seed: int
    antwort: str
    # "stop" = regulaer beendet, "length" = bei max_tokens abgeschnitten (4.5.2)
    done_reason: str | None
    # Tokens der generierten Antwort (Antwortlaenge, deskriptiv 3.5.2)
    eval_count: int | None
    prompt_eval_count: int | None
    # Zeichenzahl des uebergebenen Kontexts (0 in Bedingung C)
    kontext_zeichen: int
    # SHA-256 des gesendeten Kontexts (Identitaetspruefung ueber die Laeufe)
    kontext_hash: str
    # Warnflags fuer den Testlauf (Checkliste 13.6)
    think_tag_gefunden: bool
    num_ctx_ueberschritten: bool


def generate_answer(
    frage: str,
    chunks: list[dict] | None,
    cfg: dict,
    run_idx: int,
) -> GenerationResult:
    """Ein Generierungsdurchlauf gegen den Ollama-Chat-Endpunkt."""
    gen_cfg = cfg["generation"]
    seed = gen_cfg["seed"] + run_idx
    messages, context = build_prompt(frage, chunks, gen_cfg)

    response = requests.post(
        f"{gen_cfg['ollama_host']}/api/chat",
        json={
            "model": gen_cfg["ollama_model"],
            "messages": messages,
            "stream": False,
            # Modell zwischen den Anfragen im Speicher halten (siehe warmup_ollama)
            "keep_alive": gen_cfg.get("keep_alive", "30m"),
            # think ist ein Top-Level-Parameter, nicht Teil von options.
            "think": gen_cfg["think"],
            "options": {
                "temperature": gen_cfg["temperature"],
                "top_p": gen_cfg["top_p"],
                "top_k": gen_cfg["top_k"],
                "min_p": gen_cfg["min_p"],
                "presence_penalty": gen_cfg["presence_penalty"],
                "repeat_penalty": gen_cfg["repeat_penalty"],
                "seed": seed,
                "num_predict": gen_cfg["max_tokens"],
                # Ohne num_ctx kuerzt Ollama zu langen Kontext still.
                "num_ctx": gen_cfg["num_ctx"],
            },
        },
        timeout=300,
    )
    _raise_with_ollama_message(response)
    data = response.json()
    antwort = data["message"]["content"].strip()

    prompt_eval_count = data.get("prompt_eval_count")
    eval_count = data.get("eval_count")
    num_ctx_ueberschritten = (
        prompt_eval_count is not None
        and eval_count is not None
        and prompt_eval_count + eval_count >= gen_cfg["num_ctx"]
    )

    return GenerationResult(
        run_idx=run_idx,
        seed=seed,
        antwort=antwort,
        done_reason=data.get("done_reason"),
        eval_count=eval_count,
        prompt_eval_count=prompt_eval_count,
        kontext_zeichen=len(context),
        kontext_hash=hashlib.sha256(context.encode("utf-8")).hexdigest(),
        think_tag_gefunden="<think>" in antwort or bool(data["message"].get("thinking")),
        num_ctx_ueberschritten=num_ctx_ueberschritten,
    )


def _raise_with_ollama_message(response: requests.Response) -> None:
    """Wie raise_for_status, aber mit der Fehlermeldung von Ollama."""
    if response.ok:
        return
    try:
        detail = response.json().get("error", response.text)
    except ValueError:
        detail = response.text
    raise RuntimeError(f"Ollama-Fehler {response.status_code}: {detail}")


def warmup_ollama(cfg: dict) -> None:
    """Laedt das Generierungsmodell vor dem Embedding-Modell in den GPU-Speicher."""
    gen_cfg = cfg["generation"]
    print(f"[generierung] Lade {gen_cfg['ollama_model']} in Ollama (num_ctx={gen_cfg['num_ctx']}) ...")
    r = requests.post(
        f"{gen_cfg['ollama_host']}/api/chat",
        json={
            "model": gen_cfg["ollama_model"],
            "messages": [{"role": "user", "content": "Hi"}],
            "stream": False,
            "think": gen_cfg["think"],
            "keep_alive": gen_cfg.get("keep_alive", "30m"),
            "options": {"num_ctx": gen_cfg["num_ctx"], "num_predict": 1},
        },
        timeout=600,
    )
    _raise_with_ollama_message(r)
    print("[generierung] Modell geladen.")


def generate_all_runs(frage: str, chunks: list[dict] | None, cfg: dict) -> list[GenerationResult]:
    """n_runs Durchlaeufe fuer dieselbe Frage und denselben Kontext."""
    n_runs = cfg["generation"]["n_runs"]
    return [generate_answer(frage, chunks, cfg, run_idx) for run_idx in range(n_runs)]


def _check_ollama_reachable(cfg: dict) -> None:
    """Prueft vorab, ob Ollama erreichbar ist."""
    gen_cfg = cfg["generation"]
    try:
        r = requests.get(f"{gen_cfg['ollama_host']}/api/tags", timeout=5)
        r.raise_for_status()
        models = [m["name"] for m in r.json().get("models", [])]
    except requests.RequestException as e:
        raise RuntimeError(
            f"Ollama nicht erreichbar unter {gen_cfg['ollama_host']}. "
            "Laeuft 'ollama serve'?"
        ) from e
    if not any(gen_cfg["ollama_model"] in m for m in models):
        raise RuntimeError(
            f"Modell '{gen_cfg['ollama_model']}' ist in Ollama nicht vorhanden. "
            f"Verfuegbar: {models}. Erst 'ollama pull {gen_cfg['ollama_model']}' ausfuehren."
        )


if __name__ == "__main__":
    # Testlauf: mit und ohne Kontext, Antwort englisch, kein <think>-Block, done_reason == "stop".
    cfg = load_config()
    _check_ollama_reachable(cfg)
    dummy_chunks = [
        {"rank": 1, "score": 0.9, "titel": "Test", "chunk_id": "test_1",
         "text": "PostgreSQL is an object-relational database management system."}
    ]
    for label, ch in [("mit Kontext (A/B)", dummy_chunks), ("ohne Kontext (C)", None)]:
        print(f"\n===== {label} =====")
        for result in generate_all_runs("What is PostgreSQL?", ch, cfg):
            print(f"\n--- Run {result.run_idx} (seed={result.seed}, done_reason={result.done_reason}, "
                  f"tokens={result.eval_count}, think={result.think_tag_gefunden}) ---")
            print(result.antwort)