"""NLP helpers (CIP-0003 Wave B).

Full quality path uses ``vongole[nlp]`` (spaCy). Stdlib fallbacks keep
admission/L1 and access-only installs working; spaCy upgrades behaviour when
present.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from spacy.language import Language

_SENT_SPLIT_RE = re.compile(r"(?<=[.!?])\s+")


def _spacy_nlp() -> Language | None:
    try:
        import spacy
    except ImportError:
        return None
    try:
        return spacy.load("en_core_web_sm")
    except OSError:
        nlp = spacy.blank("en")
        if "sentencizer" not in nlp.pipe_names:
            nlp.add_pipe("sentencizer")
        return nlp


def sentence_split(text: str) -> list[str]:
    """Split ``text`` into sentences (spaCy when available, else regex)."""
    if text is None:
        return []
    raw = str(text).strip()
    if not raw:
        return []
    nlp = _spacy_nlp()
    if nlp is not None:
        doc = nlp(raw)
        return [sent.text.strip() for sent in doc.sents if sent.text.strip()]
    return [p.strip() for p in _SENT_SPLIT_RE.split(raw) if p.strip()]


def named_entities(text: str, ent_type: str = "PERSON") -> list[str]:
    """Return entity texts labelled ``ent_type`` (empty without a spaCy NER model)."""
    if text is None:
        return []
    nlp = _spacy_nlp()
    if nlp is None:
        return []
    doc = nlp(str(text))
    if not any(name == "ner" for name, _ in nlp.pipeline):
        return []
    return [ent.text for ent in doc.ents if ent.label_ == ent_type]


def text_summarizer(text: str, fraction: float = 0.1) -> str:
    """Extractive summary; spaCy tokenization when available."""
    if not text:
        return ""
    nlp = _spacy_nlp()
    if nlp is None:
        sents = sentence_split(text)
        n = max(1, int(len(sents) * float(fraction)))
        return " ".join(sents[:n])
    doc = nlp(str(text))
    tokens = [t.text for t in doc if not t.is_punct and not t.is_space]
    if not tokens:
        return ""
    freq: dict[str, float] = {}
    for word in tokens:
        key = word.lower()
        freq[key] = freq.get(key, 0.0) + 1.0
    max_freq = max(freq.values()) if freq else 1.0
    for key in list(freq):
        freq[key] /= max_freq
    sentence_scores: dict[Any, float] = {}
    for sent in doc.sents:
        score = sum(freq.get(t.text.lower(), 0.0) for t in sent if not t.is_punct)
        sentence_scores[sent] = score
    if not sentence_scores:
        return ""
    n = max(1, int(len(sentence_scores) * float(fraction)))
    top = set(
        sorted(sentence_scores, key=sentence_scores.__getitem__, reverse=True)[:n]
    )
    return " ".join(s.text.strip() for s in doc.sents if s in top)
