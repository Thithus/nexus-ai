from pathlib import Path
from dataclasses import dataclass
import os

ROOT = Path(__file__).resolve().parent.parent

def load_settings_file():
    # Simple KEY=VALUE format; never execute config as code.
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                k = k.strip()
                if k.startswith("NEXUS_"):
                    os.environ.setdefault(k, v.strip().strip('"').strip("'"))

@dataclass(frozen=True)
class Settings:
    data: Path
    model: str = "qwen2.5:1.5b"
    cloud: bool = False
    openai_key: str = ""
    openai_model: str = ""
    anthropic_key: str = ""
    anthropic_model: str = ""
    groq_key: str = ""
    groq_model: str = "openai/gpt-oss-20b"
    groq_free_confirmed: bool = False
    windows_actions: bool = False
    port: int = 8765

    @classmethod
    def from_env(cls):
        load_settings_file()
        return cls(
            data=ROOT / "data",
            model=os.getenv("NEXUS_MODEL", "qwen2.5:1.5b"),
            cloud=os.getenv("NEXUS_ENABLE_CLOUD", "0") == "1",
            openai_key=os.getenv("NEXUS_OPENAI_KEY", ""),
            openai_model=os.getenv("NEXUS_OPENAI_MODEL", ""),
            anthropic_key=os.getenv("NEXUS_ANTHROPIC_KEY", ""),
            anthropic_model=os.getenv("NEXUS_ANTHROPIC_MODEL", ""),
            groq_key=os.getenv("NEXUS_GROQ_KEY", ""),
            groq_model=os.getenv("NEXUS_GROQ_MODEL", "openai/gpt-oss-20b"),
            groq_free_confirmed=os.getenv("NEXUS_GROQ_FREE_CONFIRMED", "0") == "1",
            windows_actions=os.getenv("NEXUS_WINDOWS_ACTIONS", "0") == "1",
            port=int(os.getenv("NEXUS_PORT","8765")),
        )
