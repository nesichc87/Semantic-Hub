from pathlib import Path

from app.config import DEFAULT_CACHE_DIR, cache_dir


def test_default_cache_dir_in_working_directory():
    assert DEFAULT_CACHE_DIR == "cache"
    assert cache_dir({}) == Path("cache")
    assert cache_dir({"SEMANTIC_HUB_CACHE_DIR": ""}) == Path("cache")


def test_cache_dir_from_variable(tmp_path):
    assert cache_dir({"SEMANTIC_HUB_CACHE_DIR": str(tmp_path)}) == tmp_path