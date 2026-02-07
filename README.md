# PaintDrop

AI-powered painting backdrop matching service.

## Quick Start

```bash
docker-compose up --build
```

- API: http://localhost:8000
- Interactive docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health

## Development

```bash
pip install -e ".[dev]"
uvicorn src.main:app --reload
```

## Documentation

See [PLAN.md](PLAN.md) for the full project plan and architecture.
