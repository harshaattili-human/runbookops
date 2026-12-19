"""Exact code revisions for rerunning v5 validation after the provider length fix."""

# Keep the publication manifests and receipts immutable. Only the validation
# runners use these replacements. Never apply them to a holdout.
_REVISIONS = {
    'backend/runbookops/service.py': (
        'd746e50efd61bd15a5820fdb0adc824ddb5f7a79e71ac224752a0193e8bcf0a2',
        '08c94e87ece25560d3cbbd76433288e7799244f0aa1599bf0d01c1416a5452eb',
    ),
    'backend/runbookops/passage_validation.py': (
        '81975df4b64cb418ad33f77d27529543f374f88a98b4a820376270f1bc2f7482',
        'ac6a9a2efd3a288ff766250c6444492bf9c4d93b4ee46cfc5792e20d11b85430',
    ),
}


def validation_pins(published: dict[str, str]) -> dict[str, str]:
    pins = published.copy()
    for path, (original, current) in _REVISIONS.items():
        if path in published:
            if published[path] != original:
                raise ValueError(f'Unexpected v5 publication pin: {path}')
            pins[path] = current
    return pins
