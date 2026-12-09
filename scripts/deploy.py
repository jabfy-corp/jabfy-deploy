"""Local Deploy V1. Run from any directory with Python 3.9+."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


OPTIONAL_MODULES = {"website", "stt"}
MODULES = {
    "core": "API locale",
    "simulation": "maison virtuelle",
    "bus": "bibliothèque embarquée dans la simulation",
    "guard": "bibliothèque embarquée dans la simulation",
    "desktop": "application native — deploy.py desktop",
    "tts": "service vocal Kokoro — deploy.py tts",
    "mobile": "dépôt sans application exécutable",
    "web": "dépôt sans application exécutable",
    "docs": "documentation",
    "prototype": "prototype historique, hors stack V1",
}


def prepare_sources(destination, modules):
    revisions = json.loads((ROOT / "sources.lock.json").read_text())
    for repo, sha in revisions.items():
        if not re.fullmatch(r"jabfy-[a-z]+", repo) or not re.fullmatch(r"[0-9a-f]{40}", sha):
            raise ValueError(f"Invalid source lock for {repo}")
        component = repo.removeprefix("jabfy-")
        if component in OPTIONAL_MODULES and component not in modules:
            continue
        target = destination / repo
        sibling = ROOT.parent / repo
        if component == "stt" and not sibling.exists():
            sibling = ROOT.parent / "jabfy-voice"
        local = (sibling / ".git").exists() and subprocess.run(
            ["git", "-C", str(sibling), "cat-file", "-e", f"{sha}^{{commit}}"],
            stderr=subprocess.DEVNULL,
        ).returncode == 0
        source = str(sibling) if local else f"git@github.com:jabfy-corp/{repo}.git"
        subprocess.run(["git", "init", "-q", str(target)], check=True)
        subprocess.run(["git", "-C", str(target), "fetch", "-q", "--depth=1", source, sha], check=True)
        subprocess.run(["git", "-C", str(target), "checkout", "-q", "--detach", sha], check=True)


def launch_desktop(settings):
    desktop = ROOT.parent / "jabfy-desktop"
    npm = shutil.which("npm")
    if not (desktop / "src-tauri").is_dir() or not npm:
        raise ValueError("Desktop requires the sibling jabfy-desktop checkout and npm")
    if settings.get("CORE_PORT", "8000") != "8000":
        raise ValueError("Desktop expects CORE_PORT=8000")
    if not (desktop / "node_modules").is_dir():
        subprocess.run([npm, "ci"], cwd=desktop, check=True)
    subprocess.run([npm, "run", "tauri:dev"], cwd=desktop, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["config", "up", "status", "logs", "model", "down",
                                           "modules", "desktop", "tts"])
    parser.add_argument("--model", help="Ollama model to pull")
    args = parser.parse_args()
    env = os.environ.copy()
    # Let Compose resolve .env quoting, interpolation and shell precedence.
    resolved = subprocess.check_output(
        ["docker", "compose", "-f", "compose.local.yml", "config", "--environment"],
        cwd=ROOT, env=env, text=True,
    )
    settings = dict(line.split("=", 1) for line in resolved.splitlines() if "=" in line)
    backend = settings.get("JABFY_AI_BACKEND", "ollama")
    if backend not in {"ollama", "llama.cpp"}:
        parser.error("JABFY_AI_BACKEND must be ollama or llama.cpp")
    modules = {item.strip() for item in settings.get("JABFY_MODULES", "").split(",") if item.strip()}
    if modules - OPTIONAL_MODULES:
        parser.error("JABFY_MODULES accepts stt and website; see deploy.py modules")
    if args.action == "modules":
        for name, description in MODULES.items():
            print(f"{name}: {description}")
        for name in sorted(OPTIONAL_MODULES):
            print(f"{name}: option {'activée' if name in modules else 'désactivée'}")
        return
    if args.action == "tts":
        repo = ROOT.parent / "jabfy-tts"
        if not (repo / "src/bin/jabfy-tts-server.rs").is_file():
            parser.error("The sibling jabfy-tts checkout must contain jabfy-tts-server")
        for key in ("JABFY_TTS_ASSETS", "JABFY_TTS_BIND"):
            if key in settings:
                env[key] = os.path.expanduser(settings[key])
        subprocess.run(["cargo", "run", "--bin", "jabfy-tts-server"], cwd=repo, env=env, check=True)
        return
    if args.action == "desktop":
        launch_desktop(settings)
        return
    compose = ["docker", "compose", "-p", env.get("COMPOSE_PROJECT_NAME", "jabfy-v1"),
               "-f", "compose.local.yml", "-f", "compose.v1.yml"]
    if backend == "llama.cpp":
        compose.extend(["-f", "compose.llamacpp.yml"])
    for module in sorted(modules):
        compose.extend(["-f", f"compose.{module}.yml"])
    env["JABFY_STT_DOCKERFILE"] = str(ROOT / "docker/stt.Dockerfile")

    def run(*arguments):
        subprocess.run([*compose, *arguments], cwd=ROOT, env=env, check=True)

    def external_model_server():
        # Compose also reads JABFY_LLM_BASE_URL from .env, so ask it for the resolved value.
        resolved = subprocess.run([*compose, "config", "--format", "json"], cwd=ROOT, env=env,
                                  check=True, capture_output=True, text=True).stdout
        url = json.loads(resolved)["services"]["core"]["environment"]["JABFY_LLM_BASE_URL"]
        return backend == "ollama" and not url.startswith("http://ollama:")

    if args.action == "up":
        if backend == "llama.cpp":
            path = ROOT / (settings.get("JABFY_GGUF_PATH") or "./models/model.gguf")
            if not path.is_file():
                parser.error(f"Set JABFY_GGUF_PATH to a GGUF model file (missing: {path})")
        with tempfile.TemporaryDirectory(prefix="jabfy-build-") as temp:
            env["JABFY_BUILD_ROOT"] = temp
            prepare_sources(Path(temp), modules)
            run("build")
        scale = ["--scale", "ollama=0"] if external_model_server() else []
        run("up", "--remove-orphans", "--no-build", "-d", "--wait", "--wait-timeout", "180", *scale)
        run("port", "jabfy-sim", "8080")
    elif args.action == "model":
        if external_model_server():
            raise SystemExit("Install models on the configured external model server.")
        if backend == "ollama":
            model = args.model if args.model is not None else settings.get("JABFY_OLLAMA_MODEL", "qwen2.5:1.5b")
            if model.startswith("-") or not model.strip():
                parser.error("Invalid Ollama model name")
            run("exec", "-T", "ollama", "ollama", "pull", model)
        else:
            if args.model:
                parser.error("Select the llama.cpp model with JABFY_GGUF_PATH and run up")
            run("exec", "-T", "core", "python", "-c",
                "import json, urllib.request; "
                "data=json.load(urllib.request.urlopen('http://llama-cpp:8080/v1/models')); "
                "print(*[m['id'] for m in data['data']], sep=chr(10))")
    elif args.action == "status":
        run("ps", "--all")
    elif args.action == "logs":
        run("logs", "--tail=100")
    elif args.action == "config":
        run("config", "--format", "json")
    else:
        run("down", "--remove-orphans")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error))
