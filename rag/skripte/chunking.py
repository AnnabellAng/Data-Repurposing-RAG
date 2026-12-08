"""Zerlegt die vereinheitlichten Dokumente in Chunks von hoechstens 512 Tokens ohne Overlap.
Getrennt wird an Leerzeilen, sonst an Satzgrenzen, notfalls hart an der Token-Grenze.
Da vereinheitlichung.py den Leerraum zusammenfasst, wirken in der Praxis die Satzgrenzen."""

import json
import re

from transformers import AutoTokenizer

from konfiguration import load_config, resolve_output

CFG = load_config()
TOKENIZER_MODEL = CFG["chunking"]["tokenizer_model"]
MAX_TOKENS = CFG["chunking"]["max_tokens"]
OVERLAP_TOKENS = CFG["chunking"]["overlap_tokens"]

if OVERLAP_TOKENS != 0:
    raise NotImplementedError(
        "chunking.py unterstuetzt aktuell nur overlap_tokens: 0 (siehe "
        "Kapitel 3.6.2/3.6.3 -- bewusste Entscheidung fuer maximale "
        "Reproduzierbarkeit, keine zusaetzlichen Freiheitsgrade). Ein "
        "anderer Wert in konfiguration.yaml wuerde stillschweigend ignoriert "
        "werden; die Packing-Logik muesste dafuer erst erweitert werden."
    )

# Einfacher Satzsplitter: nach '.', '!', '?' gefolgt von Leerzeichen und Grossbuchstabe.
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")


def _count_tokens(tokenizer, text: str) -> int:
    return len(tokenizer.encode(text, add_special_tokens=False))


def split_into_paragraphs(text: str) -> list[str]:
    """Trennt an Leerzeilen."""
    paragraphs = re.split(r"\n\s*\n", text)
    return [p.strip() for p in paragraphs if p.strip()]


def split_oversized_paragraph(tokenizer, paragraph: str, max_tokens: int) -> list[str]:
    """Teilt zu lange Absaetze an Satzgrenzen, zu lange Saetze an der Token-Grenze."""
    sentences = _SENTENCE_SPLIT_RE.split(paragraph)
    pieces: list[str] = []
    current_sentences: list[str] = []

    def flush() -> None:
        if current_sentences:
            pieces.append(" ".join(current_sentences))

    for sentence in sentences:
        n_tokens = _count_tokens(tokenizer, sentence)
        if n_tokens > max_tokens:
            # Extremfall: einzelner Satz zu lang -> hart auf Token-Ebene schneiden
            flush()
            current_sentences = []
            token_ids = tokenizer.encode(sentence, add_special_tokens=False)
            for i in range(0, len(token_ids), max_tokens):
                pieces.append(tokenizer.decode(token_ids[i : i + max_tokens]))
            continue
        candidate = current_sentences + [sentence]
        if current_sentences and _count_tokens(tokenizer, " ".join(candidate)) > max_tokens:
            flush()
            current_sentences = [sentence]
        else:
            current_sentences = candidate
    flush()
    return pieces


def chunk_document_text(tokenizer, text: str, max_tokens: int = MAX_TOKENS) -> list[tuple[str, int]]:
    """Zerlegt einen Dokumenttext in (chunk_text, token_count)-Paare."""
    paragraphs: list[str] = []
    for p in split_into_paragraphs(text):
        n_tokens = _count_tokens(tokenizer, p)
        if n_tokens > max_tokens:
            for sub in split_oversized_paragraph(tokenizer, p, max_tokens):
                paragraphs.append(sub)
        else:
            paragraphs.append(p)

    chunks: list[tuple[str, int]] = []
    current_parts: list[str] = []

    def flush() -> None:
        if current_parts:
            chunk_text = "\n\n".join(current_parts)
            chunks.append((chunk_text, _count_tokens(tokenizer, chunk_text)))

    for paragraph in paragraphs:
        candidate = current_parts + [paragraph]
        if current_parts and _count_tokens(tokenizer, "\n\n".join(candidate)) > max_tokens:
            flush()
            current_parts = [paragraph]
        else:
            current_parts = candidate
    flush()
    return chunks


def process_source(tokenizer, documents: list[dict]) -> list[dict]:
    all_chunks: list[dict] = []
    for doc in documents:
        if "id" not in doc or "text" not in doc:
            raise ValueError(f"Dokument ohne 'id' oder 'text' gefunden: {doc}")
        doc_chunks = chunk_document_text(tokenizer, doc["text"])
        for idx, (chunk_text, token_count) in enumerate(doc_chunks):
            chunk = {k: v for k, v in doc.items() if k != "text"}
            chunk.update(
                {
                    "chunk_id": f"{doc['id']}_chunk_{idx}",
                    "parent_id": doc["id"],
                    "chunk_index": idx,
                    "text": chunk_text,
                    "token_count": token_count,
                }
            )
            all_chunks.append(chunk)
    return all_chunks


def validate_chunks(chunks: list[dict], max_tokens: int = MAX_TOKENS) -> None:
    ids = [c["chunk_id"] for c in chunks]
    assert len(ids) == len(set(ids)), "Doppelte chunk_id gefunden!"
    over_limit = [c["chunk_id"] for c in chunks if c["token_count"] > max_tokens]
    empty = [c["chunk_id"] for c in chunks if not c["text"].strip()]
    if over_limit:
        print(f"[WARNUNG] {len(over_limit)} Chunks ueber {max_tokens} Token: {over_limit[:10]} ...")
    if empty:
        print(f"[WARNUNG] {len(empty)} leere Chunks gefunden: {empty[:10]} ...")
    if not over_limit and not empty:
        print("[OK] Alle Chunks innerhalb der Token-Grenze, keine leeren Chunks.")


def chunk_one_source(tokenizer, input_path, output_path, quelle_label: str) -> None:
    documents = json.loads(input_path.read_text(encoding="utf-8"))
    if not isinstance(documents, list) or not documents:
        raise ValueError(f"Erwartet eine nicht-leere JSON-Liste in {input_path}.")

    print(f"Chunke {len(documents)} Dokumente aus {input_path} ...")
    chunks = process_source(tokenizer, documents)
    validate_chunks(chunks)

    output_path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    n_docs, n_chunks = len(documents), len(chunks)
    avg = n_chunks / n_docs if n_docs else 0
    print(f"Fertig ({quelle_label}): {n_docs} Dokumente -> {n_chunks} Chunks "
          f"(durchschnittlich {avg:.1f} Chunks/Dokument).")
    print(f"Gespeichert unter {output_path}\n")


def main() -> None:
    print(f"Lade Tokenizer fuer {TOKENIZER_MODEL} ...")
    tokenizer = AutoTokenizer.from_pretrained(TOKENIZER_MODEL)

    input_a = CFG["_data_dir"] / CFG["output"]["unified"]["quelle_a"]
    input_b = CFG["_data_dir"] / CFG["output"]["unified"]["quelle_b"]
    output_a = resolve_output(CFG, CFG["output"]["chunks"]["quelle_a"])
    output_b = resolve_output(CFG, CFG["output"]["chunks"]["quelle_b"])

    chunk_one_source(tokenizer, input_a, output_a, "Quelle A")
    chunk_one_source(tokenizer, input_b, output_b, "Quelle B")


if __name__ == "__main__":
    main()