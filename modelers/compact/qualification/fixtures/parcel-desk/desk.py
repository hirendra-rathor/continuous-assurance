"""Fictional source snapshot used only to qualify compact Semantic Area contracts.

The model's all-ones revision is a synthetic fixture identity. This source is
not a product implementation, a deployed service, or executed test evidence.
"""

import json
import sys


class RequestBook:
    def __init__(self, capacity):
        self._requests = {}
        self.capacity = capacity

    def put(self, request_id, destination):
        if request_id in self._requests:
            raise ValueError("duplicate request")
        if len(self._requests) >= self.capacity:
            raise ValueError("capacity exhausted")
        self._requests[request_id] = destination


class SubmissionService:
    def __init__(self, book):
        self.book = book

    def submit(self, request_id, destination):
        self.book.put(request_id, destination)
        return request_id


class Adapter:
    def __init__(self, service):
        self.service = service

    def post(self, body):
        accepted = self.service.submit(body["id"], body["destination"])
        return {"accepted": accepted}


def make_desk(capacity=10):
    return Adapter(SubmissionService(RequestBook(capacity)))


def check_duplicate_preserves_destination():
    book = RequestBook(10)
    book.put("parcel-1", "North depot")
    try:
        book.put("parcel-1", "South depot")
    except ValueError as error:
        assert str(error) == "duplicate request"
    else:
        raise AssertionError("duplicate was accepted")
    assert book._requests == {"parcel-1": "North depot"}


if __name__ == "__main__":
    print(json.dumps(make_desk().post(json.loads(sys.stdin.readline()))))
