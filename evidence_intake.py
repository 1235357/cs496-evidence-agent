"""Deterministic intake for version-scoped, reviewed documentation excerpts.

The excerpt digest verifies the supplied text, not the identity of its publisher.
A packet is a review candidate, never an approved answer.
"""
import hashlib
from urllib.parse import urlsplit
from dataclasses import dataclass
from context_policy import PlatformContext, route

@dataclass(frozen=True)
class Excerpt:
    product: str
    version: str
    operation: str
    url: str
    excerpt: str
    excerpt_sha256: str
    review: str

def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def eligible(e):
    if not isinstance(e, Excerpt) or not all(isinstance(x,str) and x.strip() for x in (e.product,e.version,e.operation,e.url,e.excerpt,e.excerpt_sha256,e.review)):
        return False
    try:
        url = urlsplit(e.url)
    except ValueError:
        return False
    parts = url.path.strip('/').split('/')
    return (url.scheme == 'https' and url.netloc == 'techdocs.zebra.com'
            and not url.query and len(parts) >= 3
            and parts[:2] == [e.product, e.version.replace('.', '-')]
            and e.review == 'CALLER_REVIEW_ASSERTED'
            and bool(e.excerpt.strip()) and digest(e.excerpt) == e.excerpt_sha256)

def intake(product, version, operation, excerpts, *, platform_major=None,
           minimum_platform_major=None, runtime_failure=False):
    matches = [e for e in excerpts if eligible(e) and (e.product, e.version, e.operation) ==
               (product, version, operation)]
    matches = sorted(set(matches), key=lambda e: (e.url,e.excerpt_sha256))
    # Minimum requirements are caller-supplied context, not extracted automatically.
    for value in (platform_major,minimum_platform_major):
        if value is not None and (type(value) is not int or value <= 0):
            raise ValueError("Platform major must be a positive integer or None")
    context = PlatformContext(version, version if matches else None,
                              platform_major, minimum_platform_major, runtime_failure)
    status = route(context)
    if status == 'DOCUMENTED_PREREQUISITE_NOT_MET':
        status = 'CALLER_ASSERTED_PREREQUISITE_NOT_MET'
    return {'disposition': status, 'product': product, 'version': version,
            'operation': operation, 'references': [e.__dict__ for e in matches],
            'answer_approved': False, 'publisher_authenticity_verified': False, 'independent_review_verified': False}
