#!/usr/bin/env python3

import os
import re
from pathlib import Path

import yaml
from neo4j import GraphDatabase
from dotenv import load_dotenv

WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
TAG_RE = re.compile(r"(?<!\w)#([A-Za-z0-9_/-]+)")
PROGRESS_EVERY = 100


class ObsidianNeo4jImporter:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def run(self, query, **params):
        with self.driver.session() as session:
            session.run(query, **params)

    def setup_constraints(self):
        self.run("""
        CREATE CONSTRAINT note_path IF NOT EXISTS
        FOR (n:Note)
        REQUIRE n.path IS UNIQUE
        """)

        self.run("""
        CREATE CONSTRAINT tag_name IF NOT EXISTS
        FOR (t:Tag)
        REQUIRE t.name IS UNIQUE
        """)

    def create_note(self, title, path):
        self.run(
            """
        MERGE (n:Note {path:$path})
        SET n.title=$title
        """,
            title=title,
            path=path,
        )

    def create_link(self, source, target):
        self.run(
            """
        MATCH (a:Note {path:$source})
        MATCH (b:Note {path:$target})
        MERGE (a)-[:LINKS_TO]->(b)
        """,
            source=source,
            target=target,
        )

    def create_tag(self, note_path, tag):
        self.run(
            """
        MATCH (n:Note {path:$note_path})
        MERGE (t:Tag {name:$tag})
        MERGE (n)-[:TAGGED]->(t)
        """,
            note_path=note_path,
            tag=tag,
        )


def normalize_link(link):
    link = link.split("|")[0]
    link = link.split("#")[0]
    link = link.strip()

    if not link.endswith(".md"):
        link += ".md"

    return link


def extract_links(content):
    return [normalize_link(m.group(1)) for m in WIKILINK_RE.finditer(content)]


def extract_tags(content):
    return list(set(m.group(1).lower() for m in TAG_RE.finditer(content)))


def parse_frontmatter(raw):
    text = raw.lstrip("\ufeff")

    if not text.startswith("---\n") and not text.startswith("---\r\n"):
        return {}, raw

    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, raw

    closing_index = None
    for index in range(1, len(lines)):
        if lines[index].strip() == "---":
            closing_index = index
            break

    if closing_index is None:
        return {}, raw

    frontmatter_text = "\n".join(lines[1:closing_index])
    body = "\n".join(lines[closing_index + 1 :])

    attributes = yaml.safe_load(frontmatter_text) or {}
    if not isinstance(attributes, dict):
        attributes = {}

    return attributes, body


def log_progress(label, current, total):
    if current == total or current % PROGRESS_EVERY == 0:
        print(f"{label}: {current}/{total}")


def should_log_progress(current, total):
    return current == total or current % PROGRESS_EVERY == 0


def load_notes(vault_path):
    notes = {}

    for md_file in Path(vault_path).rglob("*.md"):
        if ".obsidian" in md_file.parts:
            continue

        rel_path = str(md_file.relative_to(vault_path))

        raw = md_file.read_text(encoding="utf-8", errors="ignore")

        attributes, body = parse_frontmatter(raw)
        title = attributes.get("title", md_file.stem)

        notes[rel_path] = {
            "title": title,
            "content": body,
        }

    return notes


def build_graph(vault_path, neo4j_uri, neo4j_user, neo4j_password):

    notes = load_notes(vault_path)

    importer = ObsidianNeo4jImporter(neo4j_uri, neo4j_user, neo4j_password)

    importer.setup_constraints()

    print(f"Loaded {len(notes)} notes")

    # Create note nodes
    total_notes = len(notes)
    for index, (path, note) in enumerate(notes.items(), start=1):
        importer.create_note(note["title"], path)
        log_progress("Notes added", index, total_notes)

    # Create links + tags
    link_count = 0
    tag_count = 0
    for index, (path, note) in enumerate(notes.items(), start=1):
        links = extract_links(note["content"])
        tags = extract_tags(note["content"])

        for link in links:
            if link in notes:
                importer.create_link(path, link)
                link_count += 1

        for tag in tags:
            importer.create_tag(path, tag)
            tag_count += 1

        if should_log_progress(index, total_notes):
            print(
                f"Relationship scan: {index}/{total_notes} "
                f"(links={link_count}, tags={tag_count})"
            )

    importer.close()

    print(f"Done. Added {total_notes} notes, {link_count} links, and {tag_count} tags.")


if __name__ == "__main__":
    load_dotenv()

    vault_path = os.getenv("VAULT_PATH")
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER") or os.getenv("NEO4J_USERNAME", "neo4j")
    neo4j_password = os.getenv("NEO4J_PASSWORD")

    missing = [
        name
        for name, value in [
            ("VAULT_PATH", vault_path),
            ("NEO4J_PASSWORD", neo4j_password),
        ]
        if not value
    ]

    if missing:
        missing_vars = ", ".join(missing)
        raise SystemExit(f"Missing required environment variables: {missing_vars}")

    build_graph(vault_path, neo4j_uri, neo4j_user, neo4j_password)
