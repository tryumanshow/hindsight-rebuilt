"""Models that answer by the rules that the fakes of our runner follow too."""

from authors.common import pad


class FakeEmbeddings:
    """Gives the vector of the first rule whose word is in the text."""

    provider_name = "fake"

    def __init__(self):
        self.rules, self.events = [], []

    async def initialize(self):
        pass

    def encode(self, texts):
        self.events.append("embed")
        return [self.find(t) for t in texts]

    def find(self, text):
        for word, vector in self.rules:
            if word in text:
                return pad(vector)
        return pad([0, 0, 0, 0, 0, 0, 0, 1])


class FakeCrossEncoder:
    """Gives the score of the first rule whose word is in the document."""

    provider_name = "fake"

    def __init__(self):
        self.rules, self.documents = [], []

    async def initialize(self):
        pass

    def predict(self, pairs):
        self.documents += [doc for _, doc in pairs]
        return [next((score for word, score in self.rules if word in doc), 0.0) for _, doc in pairs]


class FakeModel:
    """Answers by the scope of the request and keeps every request."""

    provider, model = "fake", "fake"

    def __init__(self, answers=None, events=None):
        self.answers, self.calls, self.events = answers or {}, [], events if events is not None else []

    async def verify_connection(self):
        pass

    async def call(self, messages, response_format=None, scope="", skip_validation=False, **options):
        self.calls.append({"scope": scope, "messages": messages, **options})
        self.events.append(scope)
        answer = self.answers[scope]
        if response_format is None or skip_validation:
            return answer
        return response_format(**answer)

    def prompt(self, scope):
        return "\n".join(m["content"] for c in self.calls if c["scope"] == scope for m in c["messages"])


class WordEncoding:
    """One token per word."""

    def encode(self, text):
        return text.split()
