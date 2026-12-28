"""Extract text from accessible public PDF and text documents."""
from extractor import extract_url
def read_public_document(url): return extract_url(url)
