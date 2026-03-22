import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass
class Config:
    BOT_TOKEN: str
    ADMIN_IDS: list[str]
    PARSER_INTERVAL: float

def load_config() -> Config:
    admin_ids = os.getenv("ADMIN_IDS", "")
    parser_interval = os.getenv("PARSER_INTERVAL", "0")
    return Config(
        BOT_TOKEN=os.getenv("BOT_TOKEN"),
        ADMIN_IDS=[aid.strip() for aid in admin_ids.split(",")] if admin_ids else [],
        PARSER_INTERVAL=float(parser_interval)
    )
