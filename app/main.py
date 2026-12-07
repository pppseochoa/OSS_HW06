from fastapi import FastAPI


def create_app(*, db_path=None, now=None, llm_post=None):
    """Provide an ASGI entry point for the web integration tests."""
    return FastAPI(title="Taxi Demand Advisor")
