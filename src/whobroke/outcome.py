class Outcome(str):
    """"pass", "fail" or "error", plus the output and a fingerprint of the failure."""

    def __new__(cls, status, output="", signature=()):
        self = super().__new__(cls, status)
        self.output = "\n".join(output.strip().splitlines()[-15:])
        self.signature = frozenset(signature)
        self.missing = frozenset()
        self.collection = False
        self.timed_out = False
        self.absent = False
        return self
