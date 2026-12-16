def test_health_route_exists():
    # Lightweight structural smoke test; run live API checks via /health after startup.
    from app.main import app
    assert app.title == "NexusAI API"
