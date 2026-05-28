# Obsidian to Neo4j

Import an Obsidian vault into Neo4j by creating:

- `Note` nodes for markdown files
- `LINKS_TO` relationships for wiki links
- `Tag` nodes connected with `TAGGED`

## Requirements

- Python 3
- A running Neo4j instance
- An Obsidian vault on disk

## Installation

Install dependencies:

```bash
pip install -r requirements.txt
```

## Configuration

The script reads configuration from a `.env` file in the project root.
Create one with the following values:

```env
VAULT_PATH=/absolute/path/to/your/obsidian/vault
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

If your environment already uses `NEO4J_USERNAME`, the script will accept that too.

Notes:

- `VAULT_PATH` is required.
- `NEO4J_PASSWORD` is required.
- `NEO4J_URI` defaults to `bolt://localhost:7687` if omitted.
- `NEO4J_USER` defaults to `neo4j` if omitted.
- For Neo4j Aura, use `neo4j+s://...` or `bolt+s://...` in `NEO4J_URI`.
- Do not force `encrypted=True`; the driver uses the URI scheme to decide TLS.

## Running

After setting up `.env`, run:

```bash
python obsidian_to_neo4j.py
```

## Example `.env`

```env
VAULT_PATH=/home/shreyak/Documents/Triben/triben-and-infiverse
NEO4J_URI=neo4j+s://your-instance.databases.neo4j.io
NEO4J_USER=neo4j
NEO4J_PASSWORD=your_password
```

## What it imports

The importer walks every `*.md` file under `VAULT_PATH`, skips files inside `.obsidian`, and creates:

- one `Note` node per markdown file
- `LINKS_TO` edges for `[[wikilinks]]`
- `TAGGED` edges for `#tags`
