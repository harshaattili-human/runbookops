"""Fixed development candidate for attributable configured quantities."""

from dataclasses import asdict, dataclass
import json
import re
from hashlib import sha256
from pathlib import Path

from .information_answerability_v4 import request_clause
from .information_dataset import ROOT
from .quantity_probe import SETTING, TARGET, UNITS


FIXTURE = 'data/diagnostics/attributed-quantity-development.json'
REPORT = 'reports/attributed-quantity-development.json'

TOKEN = re.compile(r"[a-z0-9]+(?:['’-][a-z0-9]+)?", re.I)
SENTENCE = re.compile(r'(?<=[.!?])\s+|\n+')
MODIFIERS = {'connection', 'connect', 'read', 'request', 'jvm', 'container'}
ENTITY_STOP = {
    'actual', 'configured', 'current', 'for', 'from', 'in', 'limit', 'memory',
    'of', 'on', 'the', 'timeout',
}
RELATION = re.compile(
    r'\b(?:active|applied|configured|current|actual|sets?|set\s+to|specifies|'
    r'caps?|capped|time(?:s)?\s+out|opens?\s+connections?)\b', re.I)
INVALID = re.compile(
    r'\b(?:example|sample|retired|deprecated|observed|usage|used|rules?\s+out|'
    r'not\s+applied|never\s+applied|does\s+not|do\s+not|excluded)\b', re.I)


@dataclass(frozen=True)
class Decision:
    dimension: str | None
    literal: str | None
    sentence: str | None
    entity_tokens: tuple[str, ...]
    setting_tokens: tuple[str, ...]


def _tokens(text: str) -> list[str]:
    return [re.sub(r"(?:'s|’s)$", '', token.lower())
            for token in TOKEN.findall(text)]


def _request(query: str):
    clause = request_clause(query)
    match = TARGET.match(clause)
    if not match or not SETTING.search(clause):
        return None
    dimension = 'duration' if match['target'] == 'timeout' else 'memory'
    matched_tokens = set(_tokens(match.group()))
    setting_tokens = tuple(sorted(matched_tokens & MODIFIERS))
    tail = clause[match.end():]
    entity_tokens = tuple(token for token in _tokens(tail)
                          if token not in ENTITY_STOP)
    return dimension, entity_tokens, setting_tokens


def inspect(query: str, cited_body: str) -> Decision:
    request = _request(query)
    if request is None:
        return Decision(None, None, None, (), ())
    dimension, entity_tokens, setting_tokens = request
    sentences = [part.strip() for part in SENTENCE.split(cited_body) if part.strip()]
    for index, sentence in enumerate(sentences):
        if INVALID.search(sentence) or not RELATION.search(sentence):
            continue
        context = ' '.join(sentences[max(0, index - 1):index + 1]).lower()
        sentence_tokens = set(_tokens(sentence))
        context_tokens = set(_tokens(context))
        if entity_tokens and not set(entity_tokens).issubset(context_tokens):
            continue
        normalized_settings = {
            'connection' if token in {'connect', 'connection', 'connections'} else token
            for token in sentence_tokens
        }
        if setting_tokens and not set(setting_tokens).issubset(normalized_settings):
            continue
        literal = UNITS[dimension].search(sentence)
        if literal:
            return Decision(dimension, literal.group(), sentence,
                            entity_tokens, setting_tokens)
    return Decision(dimension, None, None, entity_tokens, setting_tokens)


def _normalized(value: str | None) -> str | None:
    return re.sub(r'\s+', ' ', value.strip().lower()) if value else None


def _record(decision: Decision) -> dict:
    record = asdict(decision)
    record['entity_tokens'] = list(decision.entity_tokens)
    record['setting_tokens'] = list(decision.setting_tokens)
    return record


def evaluate(root: Path = ROOT) -> dict:
    fixture_path = root / FIXTURE
    cases = json.loads(fixture_path.read_text(encoding='utf-8'))
    rows = []
    for case in cases:
        supported = inspect(case['query'], case['supported'])
        unsupported = inspect(case['query'], case['unsupported'])
        rows.append({
            **case,
            'supported_decision': _record(supported),
            'unsupported_decision': _record(unsupported),
            'supported_allowed': supported.literal is not None,
            'supported_value_matched': _normalized(supported.literal) == _normalized(case['value']),
            'unsupported_withheld': unsupported.literal is None,
        })
    total = len(rows)
    count = lambda field: sum(bool(row[field]) for row in rows)
    return {
        'schema_version': 1,
        'fixture': FIXTURE,
        'fixture_sha256': sha256(fixture_path.read_bytes()).hexdigest(),
        'candidate_sha256': sha256(Path(__file__).read_bytes()).hexdigest(),
        'dependency_sha256': {
            name: sha256((root / name).read_bytes()).hexdigest()
            for name in (
                'backend/runbookops/information_answerability_v4.py',
                'backend/runbookops/quantity_probe.py',
            )
        },
        'protocol': 'same-author development examples; no holdout or corpus inference',
        'metrics': {
            'supported_allowed': {'numerator': count('supported_allowed'), 'denominator': total},
            'supported_value_matched': {'numerator': count('supported_value_matched'), 'denominator': total},
            'unsupported_withheld': {'numerator': count('unsupported_withheld'), 'denominator': total},
            'pair_correct': {'numerator': sum(
                row['supported_value_matched'] and row['unsupported_withheld'] for row in rows),
                'denominator': total},
        },
        'rows': rows,
        'limitations': [
            'The examples and candidate were authored together and are development data, not independent evidence.',
            'Sentence splitting and lexical relations do not establish semantic entailment.',
            'Worded, unitless, cross-sentence and unfamiliar setting forms can be refused.',
            'No v5 holdout query is loaded or scored by this command.',
        ],
    }


if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
