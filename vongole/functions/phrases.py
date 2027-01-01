"""Dialogue phrase extraction and segment façade (CIP-0006 Wave 2).

Free functions only. ``llm_extract_phrases`` takes prompt + kinds as args and
uses an injectable ``complete`` / ``client`` (recorded stubs in L1).
``segment_dialogue_units`` is a thin B façade over lynguine
``document_segment`` plus chatbot/workshop ``doc_id`` packing — admitted as B
because that packing is assessment-adjacent, not a pure access stamp.
"""

from __future__ import annotations

import contextvars
import difflib
import json
import re
import threading
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import numpy as np

from .llm import CompleteFn, EmbedFn, _default_complete, llm_embed

__all__ = [
    "word_count_phrase",
    "quote_support",
    "dialogue_doc_id",
    "stamp_dialogue_doc_ids",
    "segment_dialogue_units",
    "parse_extraction_payload",
    "check_extract_kwargs",
    "llm_extract_phrases",
    "as_kinds",
    "merge_phrase_lists",
    "llm_embed_extraction_phrases",
    "clear_embed_cache",
]


def word_count_phrase(text: str) -> int:
    """Count whitespace-separated tokens in a phrase."""
    return len(str(text).split())


def _blank(value: Any) -> bool:
    if value is None:
        return True
    try:
        if value != value:  # NaN
            return True
    except Exception:
        pass
    return str(value).strip() in ("", "nan", "None")


def _qnorm(value: Any) -> str:
    return re.sub(
        r"\s+",
        " ",
        re.sub(r"[^a-z0-9' ]+", " ", str(value).lower().replace("’", "'")),
    ).strip()


def quote_support(quote: Any, source: Any) -> float:
    """1.0 = verbatim. Otherwise share of quote words found, in order, in source."""
    parts = [p for p in re.split(r"\s*(?:…|\.\.\.)\s*", str(quote or "")) if _qnorm(p)]
    if not parts:
        return 0.0
    src = _qnorm(source)
    src_t = src.split()
    total = matched = 0
    for part in parts:
        q = _qnorm(part)
        qt = q.split()
        total += len(qt)
        if f" {q} " in f" {src} ":
            matched += len(qt)
        else:
            matched += sum(
                block.size
                for block in difflib.SequenceMatcher(
                    None, qt, src_t, autojunk=False
                ).get_matching_blocks()
            )
    return round(matched / total, 3) if total else 0.0


def dialogue_doc_id(
    *,
    doc_id: Any = None,
    participant_id: Any = None,
    round: Any = None,
    filename: Any = None,
    format: Any = None,
    **_: Any,
) -> Any:
    """Paper document grain: ``{round}::{participant_id}`` for chatbot, else filename."""
    if not _blank(participant_id):
        pid = str(participant_id).strip()
        rnd = str(round).strip() if not _blank(round) else ""
        return f"{rnd}::{pid}" if rnd else pid
    if not _blank(doc_id):
        return doc_id
    return None if _blank(filename) else filename


def stamp_dialogue_doc_ids(
    units: Sequence[Mapping[str, Any]] | None,
    *,
    round: Any = None,
    filename: Any = None,
    format: Any = None,
    min_unit_words: int | None = None,
    **_: Any,
) -> list[dict[str, Any]]:
    """Stamp ``doc_id`` on each unit dict. Optionally drop units under ``min_unit_words``."""
    out: list[dict[str, Any]] = []
    min_words = int(min_unit_words) if min_unit_words not in (None, "") else None
    for item in units or []:
        if hasattr(item, "to_dict"):
            # ty: hasattr narrows to ``object``, which is not callable.
            item = item.to_dict()  # ty: ignore[not-callable]
        if not isinstance(item, Mapping):
            continue
        row = dict(item)
        if min_words is not None:
            n = row.get("word_count")
            if n is None:
                n = word_count_phrase(row.get("text") or row.get("extract_text") or "")
            if int(n) < min_words:
                continue
        row["doc_id"] = dialogue_doc_id(
            doc_id=row.get("doc_id"),
            participant_id=row.get("participant_id"),
            round=round if not _blank(round) else row.get("round"),
            filename=filename
            if not _blank(filename)
            else row.get("filename") or row.get("source_path"),
            format=format if not _blank(format) else row.get("format"),
        )
        out.append(row)
    return out


def segment_dialogue_units(
    path: str,
    *,
    segment: Callable[..., Sequence[Mapping[str, Any]]] | None = None,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """``document_segment`` then stamp conversation ``doc_id`` (chatbot vs workshop)."""
    fn = segment
    if fn is None:
        try:
            from lynguine.access.documents.segment import document_segment as fn
        except ImportError as exc:  # pragma: no cover
            raise ImportError(
                "segment_dialogue_units requires lynguine (document_segment) "
                "or an injected segment= callable."
            ) from exc
    units = fn(path, **kwargs)
    return stamp_dialogue_doc_ids(
        units,
        round=kwargs.get("round"),
        filename=kwargs.get("filename"),
        format=kwargs.get("format"),
        min_unit_words=kwargs.get("min_unit_words"),
    )


def _as_kinds(kinds: Any) -> list[str]:
    if kinds is None:
        raise ValueError(
            "llm_extract_phrases requires kinds from config "
            "(e.g. concern, benefit, condition)."
        )
    if isinstance(kinds, str):
        parts = [p.strip() for p in kinds.replace(";", ",").split(",") if p.strip()]
        return parts or [kinds.strip()]
    return [str(k).strip() for k in kinds if str(k).strip()]


def as_kinds(kinds: Any) -> list[str]:
    """Normalise kinds arg (list or comma/semicolon string) for extract."""
    return _as_kinds(kinds)


def _sentinel_for(kind: str, sentinels: Mapping[str, str] | None, **kwargs: Any) -> str:
    if sentinels and kind in sentinels:
        return str(sentinels[kind])
    key = f"sentinel_{kind}"
    if key in kwargs and kwargs[key]:
        return str(kwargs[key])
    if kwargs.get("sentinel"):
        return str(kwargs["sentinel"])
    return f"NO_{kind.upper()}"


def _render_prompt(template: str, *, text: str, kind: str, sentinel: str) -> str:
    rendered = str(template)
    rendered = rendered.replace("<<TEXT>>", str(text))
    rendered = rendered.replace("{{ kind }}", str(kind))
    rendered = rendered.replace("{{ sentinel }}", str(sentinel))
    rendered = rendered.replace("{{kind}}", str(kind))
    rendered = rendered.replace("{{sentinel}}", str(sentinel))
    return rendered


def _as_terms(terms: Any) -> list[str]:
    """Normalise a term list (list or comma/semicolon string), dropping blanks."""
    if terms is None:
        return []
    if isinstance(terms, str):
        terms = re.split(r"[,;]", terms)
    return [str(t).strip() for t in terms if str(t).strip()]


def _term_pattern(term: str) -> str:
    # Spaces and hyphens are interchangeable inside a term ("gene editing"
    # matches "gene-editing"), and a plural "s"/"es" may follow ("robots").
    parts = [p for p in re.split(r"[\s-]+", term) if p]
    inner = r"[\s-]+".join(re.escape(p) for p in parts)
    return rf"(?<!\w){inner}(?:e?s)?(?!\w)"


def phrase_has_term(phrase: str, terms: Sequence[str] | str | None) -> bool:
    """True if ``phrase`` contains any of ``terms`` as a whole word (case-insensitive).

    Spaces and hyphens inside a term are interchangeable, and a trailing
    plural ``s``/``es`` still matches.
    """
    for term in _as_terms(terms):
        if re.search(_term_pattern(term), phrase, flags=re.IGNORECASE):
            return True
    return False


def _split_phrase_quote(line: str) -> tuple[str, str | None]:
    if "||" in line:
        phrase, quote = line.split("||", 1)
        phrase = phrase.strip()
        quote = quote.strip() or None
        return phrase, quote
    return line.strip(), None


def _from_json(payload: Any) -> list[tuple[str, str | None]] | None:
    if isinstance(payload, dict):
        items = payload.get("phrases", payload.get("items"))
        if items is None:
            return None
        payload = items
    if not isinstance(payload, list):
        return None
    out: list[tuple[str, str | None]] = []
    for item in payload:
        if isinstance(item, str):
            out.append(_split_phrase_quote(item))
        elif isinstance(item, dict):
            phrase = str(item.get("phrase") or item.get("text") or "").strip()
            quote = item.get("quote")
            quote = str(quote).strip() if quote else None
            if phrase:
                out.append((phrase, quote))
        else:
            continue
    return out


def parse_extraction_payload(
    payload: Any,
    *,
    kind: str,
    sentinel: str,
    min_words: int = 3,
    max_words: int = 10,
    max_items: int = 8,
    chunk_id: Any = None,
    doc_id: Any = None,
    extract_text: Any = None,
    context: Any = None,
    unit_text: Any = None,
    quote_support_threshold: float = 0.0,
    tech_words: Sequence[str] | str | None = None,
) -> list[dict[str, Any]]:
    """Parse one kind's LLM reply into phrase dicts, applying drop rules.

    Phrases containing any ``tech_words`` term as a whole word are dropped.
    """
    parsed = None
    if isinstance(payload, (dict, list)):
        parsed = _from_json(payload)
    elif isinstance(payload, str):
        text = payload.strip()
        if text.startswith("{") or text.startswith("["):
            try:
                parsed = _from_json(json.loads(text))
            except json.JSONDecodeError:
                parsed = None
        if parsed is None:
            parsed = [
                _split_phrase_quote(line) for line in text.splitlines() if line.strip()
            ]
    else:
        parsed = []

    sentinel_folded = str(sentinel).strip().upper()
    thr = float(quote_support_threshold or 0.0)
    source = extract_text if not _blank(extract_text) else unit_text
    kept: list[dict[str, Any]] = []
    for phrase, quote in parsed or []:
        if not phrase:
            continue
        if phrase.strip().upper() == sentinel_folded:
            continue
        n_words = word_count_phrase(phrase)
        if n_words < int(min_words) or n_words > int(max_words):
            continue
        if phrase_has_term(phrase, tech_words):
            continue
        sup = quote_support(quote, source) if quote else 0.0
        if quote and thr > 0 and sup < thr:
            combined = " ".join(
                str(part)
                for part in (context, unit_text if not _blank(unit_text) else source)
                if not _blank(part)
            )
            if combined and quote_support(quote, combined) >= thr:
                continue
            continue
        idx = len(kept)
        phrase_id_parts = [str(p) for p in (chunk_id, kind, idx) if p not in (None, "")]
        kept.append(
            {
                "phrase": phrase,
                "kind": kind,
                "chunk_id": chunk_id,
                "doc_id": doc_id,
                "quote": quote,
                "quote_support": sup,
                "verified": bool(quote) and (sup >= thr if thr > 0 else True),
                "phrase_id": ":".join(phrase_id_parts) if phrase_id_parts else str(idx),
            }
        )
        if len(kept) >= int(max_items):
            break
    return kept


def _resolve_complete(
    complete: CompleteFn | None,
    client: Any,
) -> CompleteFn:
    if complete is not None:
        return complete
    if client is not None:
        if hasattr(client, "call"):

            def _via_client(prompt: str, **kwargs: Any) -> str:
                return client.call(prompt=prompt, **kwargs)

            return _via_client
        raise ValueError(
            "llm_extract_phrases client has no call(). Inject complete= or a stub."
        )
    return _default_complete


def _is_sentinel_kwarg(key: str) -> bool:
    return key == "sentinel" or (
        key.startswith("sentinel_") and len(key) > len("sentinel_")
    )


def check_extract_kwargs(kwargs: Mapping[str, Any]) -> None:
    """Reject unrecognised keyword arguments to :func:`llm_extract_phrases`."""
    unknown = sorted(k for k in kwargs if not _is_sentinel_kwarg(k))
    if unknown:
        joined = ", ".join(repr(k) for k in unknown)
        raise TypeError(
            f"llm_extract_phrases() got unexpected keyword argument(s): {joined}"
        )


def llm_extract_phrases(
    text: str,
    *,
    prompt_template: str,
    kinds: Sequence[str] | str,
    chunk_id: Any = None,
    doc_id: Any = None,
    participant_id: Any = None,
    round: Any = None,
    filename: Any = None,
    format: Any = None,
    extract_text: Any = None,
    context: Any = None,
    quote_support_threshold: float = 0.0,
    model: str = "gpt-4o-mini",
    min_words: int = 3,
    max_words: int = 10,
    max_items: int = 8,
    sentinels: Mapping[str, str] | None = None,
    temperature: float = 0.2,
    system_prompt: str | None = None,
    client: Any = None,
    complete: CompleteFn | None = None,
    char_cap: int | None = 4000,
    tech_words: Sequence[str] | str | None = None,
    **kwargs: Any,
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Extract short phrases from one chunk. Returns ``(payload, phrases)``.

    ``prompt_template`` and ``kinds`` come from config. Inject ``complete``
    (preferred) or ``client.call`` for tests / production LLM managers.
    ``text`` is truncated to ``char_cap`` characters before prompting (``None``
    or ``0`` sends it whole); phrases naming any ``tech_words`` term are dropped.
    Dynamic keyword arguments are limited to ``sentinel`` and ``sentinel_<kind>``;
    any other keyword raises ``TypeError``.
    """
    check_extract_kwargs(kwargs)
    if not prompt_template or not str(prompt_template).strip():
        raise ValueError(
            "llm_extract_phrases requires prompt_template from constants or args."
        )
    if text is None or not str(text).strip():
        return {}, []

    complete_fn = _resolve_complete(complete, client)
    kind_list = _as_kinds(kinds)
    cap = int(char_cap) if char_cap not in (None, "") else 0
    prompt_text = str(text)[:cap] if cap > 0 else str(text)
    payload: dict[str, str] = {}
    phrases: list[dict[str, Any]] = []
    packed_doc_id = dialogue_doc_id(
        doc_id=doc_id,
        participant_id=participant_id,
        round=round,
        filename=filename,
        format=format,
    )
    default_system = (
        system_prompt
        or "Extract short public-dialogue phrases. Reply with one phrase per "
        "line, or JSON. If none, reply with exactly the sentinel."
    )
    for kind in kind_list:
        sentinel = _sentinel_for(kind, sentinels, **kwargs)
        prompt = _render_prompt(
            prompt_template, text=prompt_text, kind=kind, sentinel=sentinel
        )
        reply = complete_fn(
            prompt,
            model=model,
            temperature=float(temperature),
            system_prompt=default_system,
        )
        payload[kind] = reply if reply is not None else ""
        phrases.extend(
            parse_extraction_payload(
                payload[kind],
                kind=kind,
                sentinel=sentinel,
                min_words=min_words,
                max_words=max_words,
                max_items=max_items,
                chunk_id=chunk_id,
                doc_id=packed_doc_id,
                extract_text=extract_text,
                context=context,
                unit_text=text,
                quote_support_threshold=quote_support_threshold,
                tech_words=tech_words,
            )
        )
    return payload, phrases


# --- CIP-0008: phrase-dict embed contract and phrase-list merge --------------


def _is_missing(value: Any) -> bool:
    """True for None, '', or a scalar NaN (empty cache cells)."""
    if value is None:
        return True
    if isinstance(value, (list, tuple, dict, str, bytes, np.ndarray)):
        return isinstance(value, str) and value == ""
    try:
        return bool(value != value)
    except (TypeError, ValueError):
        return False


def _as_phrase_items(phrases: Any) -> list:
    """Coerce a phrase-list cell to a list of items.

    Accepts list, tuple and ``numpy.ndarray`` (parquet round-trips lists of
    mappings as object arrays). Missing values and non-sequence scalars give
    ``[]``; a single mapping is wrapped.
    """
    if _is_missing(phrases):
        return []
    if isinstance(phrases, Mapping):
        return [phrases]
    if isinstance(phrases, np.ndarray):
        return list(phrases.tolist()) if phrases.dtype != object else list(phrases)
    if isinstance(phrases, (list, tuple)):
        return list(phrases)
    return []


def _phrase_text(item: Any) -> str:
    if isinstance(item, Mapping):
        return str(item.get("phrase") or item.get("text") or "").strip()
    return str(item).strip() if item is not None else ""


def _as_phrase_dict(item: Any) -> dict[str, Any]:
    return dict(item) if isinstance(item, Mapping) else {"phrase": item}


def _coerce_pca_dim(pca_dim: Any) -> int | None:
    if _is_missing(pca_dim) or pca_dim == "null":
        return None
    try:
        return int(float(pca_dim))
    except (TypeError, ValueError, OverflowError):
        return None


_FALSE_STRINGS = frozenset({"false", "0", "no", "off", "n", "f"})
_TRUE_STRINGS = frozenset({"true", "1", "yes", "on", "y", "t"})


def _coerce_bool(value: Any, default: bool) -> bool:
    """Read a stored flag; missing (None, '', NaN) or unrecognised gives ``default``.

    Store cells arrive as strings or NaN, and ``bool("false")`` is True.
    """
    if _is_missing(value):
        return default
    if isinstance(value, str):
        text = value.strip().lower()
        if text in _FALSE_STRINGS:
            return False
        if text in _TRUE_STRINGS:
            return True
        return default
    try:
        return bool(value)
    except (TypeError, ValueError):
        return default


def _pca_reduce(X: np.ndarray, pca_dim: int) -> np.ndarray:
    """Project rows onto their top principal components (numpy SVD)."""
    n, d = X.shape
    dim = min(int(pca_dim), n, d)
    if dim < 1 or dim >= d:
        return X
    centred = X - X.mean(axis=0, keepdims=True)
    _, _, vt = np.linalg.svd(centred, full_matrices=False)
    return centred @ vt[:dim].T


def _l2_normalise(
    vector: Sequence[float] | np.ndarray, eps: float = 1e-12
) -> list[float]:
    arr = np.asarray(vector, dtype=float).ravel()
    norm = float(np.linalg.norm(arr)) if arr.size else 0.0
    return arr.tolist() if norm < eps else (arr / norm).tolist()


# Keywords passed on to the embedder (``embeddings.create``). Anything else in
# ``**kwargs`` (stray or misspelt ``row_args``) is dropped so it cannot fail
# every request.
_EMBED_FORWARD_KEYS = frozenset({"dimensions", "user"})


def _embed_forward_kwargs(kwargs: Mapping[str, Any]) -> dict[str, Any]:
    forward = {
        k: v
        for k, v in kwargs.items()
        if k in _EMBED_FORWARD_KEYS and not _is_missing(v)
    }
    if "dimensions" in forward:
        forward["dimensions"] = int(float(forward["dimensions"]))
    return forward


# Process-level cache of raw (pre-PCA, pre-normalise) embeddings. Populated
# only by prefetch, so plain per-row calls keep their old memory profile.
_EMBED_CACHE: dict[tuple[str, Any, str], np.ndarray] = {}
_PREFETCHED: set[tuple[Any, ...]] = set()
_EMBED_CACHE_LOCK = threading.Lock()
# Populate concurrency starts several rows at once. Without this lock every
# first-batch row would prefetch the same columns and multiply the TPM burst.
_PREFETCH_LOCK = threading.Lock()


def clear_embed_cache() -> None:
    """Drop all prefetched embeddings (tests, or to free memory)."""
    with _EMBED_CACHE_LOCK:
        _EMBED_CACHE.clear()
        _PREFETCHED.clear()


def _embed_key(embed: EmbedFn | None, forward: Mapping[str, Any]) -> Any:
    # Forwarded options (e.g. ``dimensions``) change the vectors, so they are
    # part of the key.
    return (None if embed is None else id(embed), tuple(sorted(forward.items())))


def _prefetch_embeddings(
    columns: Sequence[Any],
    *,
    model: str,
    embed: EmbedFn | None,
    batch_size: int,
    workers: int,
    forward: Mapping[str, Any],
) -> int:
    """Embed every unique uncached phrase text in ``columns``; return the count.

    Each column is a sequence of phrase lists (one per row). Texts are sent in
    batches of ``batch_size`` across ``workers`` threads and cached as float32.
    """
    ekey = _embed_key(embed, forward)
    signature = (model, ekey, tuple(len(c) for c in columns))
    with _PREFETCH_LOCK:
        with _EMBED_CACHE_LOCK:
            if signature in _PREFETCHED:
                return 0
        texts: dict[str, None] = {}
        for column in columns:
            for cell in column:
                for item in _as_phrase_items(cell):
                    text = _phrase_text(item)
                    if text:
                        texts.setdefault(text, None)
        with _EMBED_CACHE_LOCK:
            todo = [t for t in texts if (model, ekey, t) not in _EMBED_CACHE]
        size = max(1, int(batch_size))
        batches = [todo[i : i + size] for i in range(0, len(todo), size)]

        def run(batch: list[str]) -> None:
            vectors = llm_embed(batch, model=model, embed=embed, **forward)
            with _EMBED_CACHE_LOCK:
                for text, vec in zip(batch, vectors):
                    _EMBED_CACHE[(model, ekey, text)] = np.asarray(
                        vec, dtype=np.float32
                    )

        if len(batches) <= 1 or int(workers) <= 1:
            for batch in batches:
                run(batch)
        else:
            # A copy of the context for each batch, so that ``collect_llm_usage`` also
            # sees requests made on these threads.
            contexts = [contextvars.copy_context() for _ in batches]
            with ThreadPoolExecutor(max_workers=int(workers)) as pool:
                list(
                    pool.map(lambda ctx, batch: ctx.run(run, batch), contexts, batches)
                )
        with _EMBED_CACHE_LOCK:
            _PREFETCHED.add(signature)
        return len(todo)


def llm_embed_extraction_phrases(
    extraction_phrases: Any,
    *,
    model: str = "text-embedding-3-large",
    pca_dim: int | None = None,
    l2_normalise: bool = True,
    embed: EmbedFn | None = None,
    batch_size: int = 256,
    workers: int = 4,
    **kwargs: Any,
) -> list[dict[str, Any]]:
    """Embed each phrase dict in a chunk row; attach ``embedding`` (CIP-0008).

    Takes the phrase-dict list produced by :func:`llm_extract_phrases` and
    returns new dicts with an ``embedding`` list of floats on every item that
    has text. Other keys pass through, so ``explode`` / ``pack`` can carry
    ``phrase_id``, ``kind``, ``doc_id`` and so on. Inputs are not mutated.
    Empty or missing input returns ``[]`` without calling the embedder.

    All phrases in the row are sent in one request. ``pca_dim`` applies only
    when the row has more than one phrase.

    **Prefetch.** Keywords named ``prefetch_*`` are whole columns of phrase
    lists (YAML ``column_args``). Their unique phrase texts are embedded once,
    in batches of ``batch_size`` over ``workers`` threads, and cached; this
    row and later rows then read vectors from the cache and make no request
    for cached texts. Without ``prefetch_*`` keywords nothing is cached.

    Only ``dimensions`` and ``user`` are passed on to the embedder; other
    keywords are ignored. ``l2_normalise`` accepts stored forms such as
    ``"false"``; missing means ``True``.
    """
    prefetch = [
        kwargs.pop(key) for key in [k for k in kwargs if k.startswith("prefetch_")]
    ]
    forward = _embed_forward_kwargs(kwargs)
    l2_normalise = _coerce_bool(l2_normalise, True)
    if prefetch:
        _prefetch_embeddings(
            prefetch,
            model=model,
            embed=embed,
            batch_size=batch_size,
            workers=workers,
            forward=forward,
        )
    items = _as_phrase_items(extraction_phrases)
    if not items:
        return []
    texts = [_phrase_text(item) for item in items]
    nonempty = [t for t in texts if t]
    out = [_as_phrase_dict(item) for item in items]
    if not nonempty:
        return out

    ekey = _embed_key(embed, forward)
    with _EMBED_CACHE_LOCK:
        cached = {t: _EMBED_CACHE.get((model, ekey, t)) for t in set(nonempty)}
    missing = [t for t in dict.fromkeys(nonempty) if cached[t] is None]
    if missing:
        fetched = llm_embed(missing, model=model, embed=embed, **forward)
        for text, vec in zip(missing, fetched):
            cached[text] = np.asarray(vec, dtype=float)
    X = np.asarray([cached[t] for t in nonempty], dtype=float)
    if X.ndim == 1:
        X = X.reshape(1, -1)
    dim = _coerce_pca_dim(pca_dim)
    if dim is not None and X.shape[0] > 1:
        X = _pca_reduce(X, dim)
    rows = [_l2_normalise(r) if l2_normalise else r.tolist() for r in X]
    it = iter(rows)
    for row, text in zip(out, texts):
        if text:
            row["embedding"] = next(it)
    return out


def merge_phrase_lists(*lists: Any, **named: Any) -> list[dict[str, Any]]:
    """Concatenate phrase-dict lists into one list (CIP-0008).

    Each positional argument is one phrase list. YAML ``row_args`` instead
    name each list as a keyword (``concern_phrases: concern_phrases``). The
    keyword ``lists`` (the Spec input) is a sequence of phrase lists, including
    an object ndarray from parquet. Order: positional lists, then ``lists``,
    then other keywords in mapping order. Order inside each list is kept and
    items are copied. Raises ``ValueError`` when two items share a
    ``phrase_id`` so ``explode`` cannot fail later with a less local error.
    """
    merged: list[dict[str, Any]] = []
    sources = list(lists)
    if "lists" in named:
        sources.extend(_as_phrase_items(named.pop("lists")))
    for source in (*sources, *named.values()):
        merged.extend(_as_phrase_dict(item) for item in _as_phrase_items(source))
    seen: set[Any] = set()
    dups: list[Any] = []
    for item in merged:
        pid = item.get("phrase_id")
        if _is_missing(pid):
            continue
        if pid in seen and pid not in dups:
            dups.append(pid)
        seen.add(pid)
    if dups:
        raise ValueError(f"merge_phrase_lists: duplicate phrase_id values: {dups}")
    return merged
