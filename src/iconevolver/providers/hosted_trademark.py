"""Credential-free client for IconEvolver's fixed HTTPS retrieval endpoint."""

import json
from iconevolver.discovery.network import PinnedHTTPS, public_address, USER_AGENT
from iconevolver.services.trademark_retrieval import (
    HEALTH_PATH, HOST, PATH, MAX_RESPONSE, RetrievalError, question_text, validated_allowance, validated_passages,
)


def request(question=None):
    connection = None
    try:
        connection = PinnedHTTPS(HOST, public_address(HOST), 10 if question is None else 45)
        connection.request("GET" if question is None else "POST", HEALTH_PATH if question is None else PATH,
                           body=None if question is None else json.dumps({"question": question}).encode(),
                           headers={"Content-Type": "application/json", "Accept": "application/json",
                                    "User-Agent": USER_AGENT, "Accept-Encoding": "identity"})
        response = connection.getresponse()
        if response.getheader("Content-Type", "").split(";", 1)[0].strip() != "application/json":
            if response.status != 200:
                return response.status, {}
            raise RetrievalError("Trademark service returned an invalid response.")
        body = response.read(MAX_RESPONSE + 1)
        if len(body) > MAX_RESPONSE:
            raise RetrievalError("Trademark service returned an oversized response.")
        data = json.loads(body)
        if not isinstance(data, dict):
            raise RetrievalError("Trademark service returned an invalid response.")
        return response.status, data
    except RetrievalError:
        raise
    except Exception:
        raise RetrievalError("Could not connect to hosted trademark guidance. Check your internet connection and try again.") from None
    finally:
        if connection:
            connection.close()


class HostedTrademarkIndex:
    def __init__(self, transport=request):
        self.transport = transport
        self.allowance = None

    def _fetch(self, question=None):
        self.allowance = None
        status, data = self.transport(question)
        shared = data.get("allowance")
        if isinstance(shared, dict) and "network" in data:
            shared = dict(shared, network=data["network"])
        self.allowance = validated_allowance(shared)
        if status == 429:
            if self.allowance and self.allowance["remaining"] == 0:
                raise RetrievalError("Today's shared trademark allowance is exhausted. It resets at midnight UTC.")
            if data.get("error") == "network_limit":
                raise RetrievalError("This network has used its free guidance searches for today. Resets at midnight UTC.")
            raise RetrievalError("Trademark guidance usage limit reached. Please try again later.")
        if status != 200:
            raise RetrievalError("Hosted trademark guidance is temporarily unavailable. Try again later.")
        return data

    def refresh_allowance(self):
        self._fetch()
        return self.allowance

    def retrieve(self, question):
        return validated_passages(self._fetch(question_text(question)).get("passages"))
