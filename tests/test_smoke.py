from aidetect.config import load_config


def test_config_loads():
    cfg = load_config("configs/default.yaml")
    assert "model" in cfg.raw
