"""Development entry point for the Week 2 Trademark Advisor (local key entry)."""

import argparse
from getpass import getpass
import os

from iconevolver.credentials.store import CredentialStore
from iconevolver.domain.intent import ReasoningConfig
from iconevolver.providers.pinecone_trademark import TrademarkIndex, PineconeError
from iconevolver.providers.reasoning import create_chat
from iconevolver.services.trademark_advisor import answer_question
from iconevolver.services.trademark_corpus import collect_corpus, CorpusError


def main():
    parser = argparse.ArgumentParser(description="IconEvolver USPTO RAG prototype")
    parser.add_argument("action", choices=["setup", "check", "create", "ingest", "ask"])
    parser.add_argument("--provider", default="google", choices=["google", "openai", "anthropic"])
    parser.add_argument("--model", help="Configured text model ID (required for ask)")
    args = parser.parse_args()
    if args.action == "setup":
        from iconevolver.clients.windows.trademark_setup import open_setup
        open_setup()
        return 0
    if args.action == "ask" and not args.model:
        parser.error("ask requires --model")
    try:
        from iconevolver.clients.windows.trademark_setup import saved_key
        key = os.environ.get("PINECONE_API_KEY") or saved_key() or getpass("Pinecone API key (masked): ")
        index = TrademarkIndex(key)
        if args.action == "check":
            info = index.check()
            print("Pinecone project key accepted.")
            print("Trademark index ready:", bool(info.get("status", {}).get("ready")) if info else "not created")
        elif args.action == "create":
            index.create()
            print("Index creation requested. Run check before ingesting.")
        elif args.action == "ingest":
            records = collect_corpus()
            print(f"Collected {len(records)} guidance chunks; uploading to Pinecone.")
            print(f"Pinecone confirmed {index.upsert(records)} records.")
        else:
            config = ReasoningConfig(args.provider, args.model)
            ai_key = CredentialStore().get(args.provider) or getpass("AI provider key (masked): ")
            question = input("Trademark question: ")
            if key in question or ai_key in question:
                raise ValueError("Remove credentials from question.")
            answer, sources = answer_question(question, index, create_chat(config, ai_key, max_tokens=4096, low_latency=True))
            print(answer)
            for number, source in enumerate(sources, 1):
                print(f"[{number}] {source['source_url']} (retrieved {source.get('retrieved_at', 'unknown')})")
                print(source["chunk_text"])
    except (PineconeError, CorpusError) as exc:
        print(str(exc))
        return 1
    except Exception:
        print("Trademark Advisor operation failed. Check the configuration, network and provider access.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
