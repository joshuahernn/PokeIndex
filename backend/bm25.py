import heapq
import math
from functools import cache


class BM_25(object):
    def __init__(self, searcher, documents):
        self.searcher = searcher
        self.documents = documents
        self.frequencies = {}
        self.average_length = self.average_document_length()

    def inverted_doc_freq(self, term):
        N = self.searcher.doc_count()
        document_count = self.searcher.doc_frequency('Text', term)
        return math.log((N - document_count + 0.5) / (document_count + 0.5))

    def average_document_length(self):
        return self.searcher.avg_field_length('Text')

    def load_term_frequencies(self, terms):
        # Whoosh already counted the words in each card when we built the index.
        for term in set(terms):
            self.frequencies[term] = {}
            if ('Text', term) in self.searcher.reader():
                postings = self.searcher.postings('Text', term)
                self.frequencies[term] = dict(postings.items_as('frequency'))

    def term_freq(self, d, t):
        k1 = 1.2
        b = 0.75

        term_frequency = self.frequencies[t].get(d.docnum, 0)
        document_length = d['length']
        average_length = self.average_length

        numerator = (k1 + 1) * term_frequency
        denominator = (
            k1 * ((1 - b) + b * (document_length / average_length)) + term_frequency
        )
        return numerator / denominator

    # Use k1 = 1.2, k2 = 500, and b = 0.75.
    def query_term_freq(self, t, Q):
        k2 = 500

        terms = Q.split()
        query_frequency = 0
        for term in terms:
            if term == t:
                query_frequency += 1

        numerator = (k2 + 1) * query_frequency
        denominator = k2 + query_frequency
        return numerator / denominator

    def get_score(self, item):
        page_id, score, page_rank = item
        return score, page_rank, -page_id

    def bm25(self, query, k):
        scores = []
        terms = query.split()

        self.load_term_frequencies(terms)
        # These two values are the same for every card in this search.
        inverted_doc_freq = cache(self.inverted_doc_freq)
        query_term_freq = cache(self.query_term_freq)

        for document in self.documents:
            score = 0
            for term in terms:
                score += (inverted_doc_freq(term) * self.term_freq(document, term)
                          * query_term_freq(term, query))
            scores.append((document['page_id'], score, document['page_rank']))

        return heapq.nlargest(k, scores, key=self.get_score)
