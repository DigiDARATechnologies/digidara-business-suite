"""Re-chunk and re-embed knowledge with the current chunking rules / embedding model.

Run from the backend directory (inside the container: `docker exec -w /app <backend> python -m scripts.reindex_knowledge ...`):

    python -m scripts.reindex_knowledge --all                 # every agent of every tenant
    python -m scripts.reindex_knowledge --agent-id <uuid>     # one agent
    python -m scripts.reindex_knowledge --agent-id <uuid> --source "faq.txt" --from-file ./faq.txt
        # replace ONE source with the text of a local file (use this for sources uploaded before
        # the original text was stored, when the chunk-based reconstruction is not good enough)
    add --dry-run to only report what would change.

Each source is re-chunked with heading-aware chunking, chunk order is recorded, the source text is
stored for future reindexing, and the agent's widget starter questions are regenerated.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from database import SessionLocal  # noqa: E402
from knowledge_ingest import ingest_source, refresh_starter_questions, reindex_agent, source_text  # noqa: E402
from models import Agent, KnowledgeChunk  # noqa: E402
from text_chunking import chunk_text  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="reindex every agent")
    parser.add_argument("--agent-id")
    parser.add_argument("--source", help="with --from-file: the source name to replace")
    parser.add_argument("--from-file", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if not args.all and not args.agent_id:
        parser.error("pass --all or --agent-id")
    if bool(args.source) != bool(args.from_file):
        parser.error("--source and --from-file go together")

    with SessionLocal() as db:
        query = select(Agent)
        if args.agent_id:
            query = query.where(Agent.id == args.agent_id)
        agents = list(db.scalars(query))
        if not agents:
            print("No matching agents.")
            return 1
        for agent in agents:
            print(f"\nAgent {agent.name} ({agent.channel}) {agent.id}")
            if args.source:
                text = args.from_file.read_text(encoding="utf-8")
                shared = bool(db.scalar(select(KnowledgeChunk.is_shared).where(KnowledgeChunk.agent_id == agent.id, KnowledgeChunk.source_name == args.source).limit(1)))
                print(f"  {args.source}: {len(chunk_text(text))} chunks from {args.from_file}")
                if not args.dry_run:
                    ingest_source(db, agent, args.source, text, is_shared=shared)
                    refresh_starter_questions(db, agent)
                continue
            names = sorted({n for (n,) in db.execute(select(KnowledgeChunk.source_name).where(KnowledgeChunk.agent_id == agent.id).distinct())})
            if args.dry_run:
                for name in names:
                    text = source_text(db, agent, name) or ""
                    print(f"  {name}: would become {len(chunk_text(text))} chunks")
                continue
            for name, count in reindex_agent(db, agent).items():
                print(f"  {name}: {count} chunks")
    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
