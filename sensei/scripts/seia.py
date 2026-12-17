"""Plan, reserve and validate environment props. Run from the project root."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from seia_pbr import validate

PROJECTS = ("cultivar2095", "superbound-academy", "blackline")
# Standard textured GLB, one candidate. Unknown models must be priced before use.
RATES = {"v3.1-20260211": (20, 30), "P1-20260311": (40, 50), "P2-20260801": (110, 110)}
ALIASES = {"v3.1-20260211": "tripo-v3.1", "P1-20260311": "tripo-p1", "P2-20260801": "tripo-p2"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def slug(value):
    if not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
        raise ValueError(f"invalid lowercase identifier {value!r}")
    return value


def credits(value):
    if type(value) is not int or value < 0:
        raise ValueError("expected whole, non-negative credits")
    return value


def tripo(arguments):
    # Run the npm entry point directly on Windows. A .cmd shim would parse user
    # prompts as cmd.exe syntax, even when subprocess uses shell=False.
    if os.name == "nt":
        shim = shutil.which("tripo.cmd")
        if not shim:
            raise ValueError("Tripo CLI missing")
        entry = Path(shim).with_name("node_modules") / "tripo-cli/dist/cli.js"
        command = ["node", str(entry)]
    else:
        command = ["tripo"]
    env = dict(os.environ, TRIPO_CLIENT_APP="codex", TRIPO_DISTRIBUTION_CHANNEL="codex_plugin")
    proc = subprocess.run(command + arguments, capture_output=True, encoding="utf-8", env=env)
    if proc.returncode:
        reason = {2: "invalid parameters", 3: "authentication required", 4: "insufficient credits",
                  5: "content policy", 6: "task failed or timed out", 7: "network error",
                  8: "not found", 9: "rate limited"}.get(proc.returncode, "CLI failure")
        raise ValueError(f"Tripo {proc.returncode}: {reason}. Check history before retrying.")
    return json.loads(proc.stdout.strip().splitlines()[-1])


def plan_tripo(config, request, output):
    source = request.get("image") or request.get("prompt")
    if not isinstance(source, str) or not source.strip() or source.startswith("-"):
        raise ValueError("provide a prompt or a local image")
    model = config["model"]
    args = ["make", source, "--json", "--no-open", "-o", str(output),
            "-p", "texture=true", "-p", "pbr=true"]
    if model != "auto":
        if model not in ALIASES.values():
            raise ValueError("unsupported Tripo alias")
        args.extend(["--model", model])
    limit = config["face_limit"]
    if type(limit) is not int or limit <= 0:
        raise ValueError("invalid face_limit")
    args.extend(["-p", f"face_limit={limit}"])
    plan = tripo(args + ["--dry-run"])
    image = "image" in request
    expected = "image-to-model" if image else "text-to-model"
    if (not plan.get("valid") or plan.get("errors") or len(plan["steps"]) != 1
            or plan["steps"][0]["name"] != expected or plan["candidates"] != 1
            or plan["pending_uploads"] != ([source] if image else [])):
        raise ValueError("unexpected Tripo plan or upload, stop for review")
    payload = plan["steps"][0]["payload"]
    wire = payload["model"]
    if (wire not in RATES or plan.get("model") != wire or payload.get("pbr") is not True
            or payload.get("texture") is not True or payload.get("face_limit") != limit
            or set(payload) - {"model", "input", "prompt", "texture", "pbr", "face_limit"}):
        raise ValueError("unknown price or changed PBR/face limit")
    plan.update(alias=ALIASES[wire], estimate=RATES[wire][int(image)], command=args + ["--yes"])
    return plan


def plan_local(config, request, output):
    if "glb" not in request:
        raise ValueError("local provider requires --glb")
    return {"estimate": 0, "steps": [], "command": [], "model": "local"}


PROVIDERS = {"tripo": plan_tripo, "local": plan_local}


@contextmanager
def lock(root):
    directory = root / ".seia/lock"
    try:
        directory.mkdir(parents=True)
    except FileExistsError:
        raise ValueError("ledger busy, inspect .seia/lock if interrupted") from None
    try:
        yield
    finally:
        directory.rmdir()


def usage(ledger, env):
    rows = [r for r in ledger.values() if r["environment"] == env]
    held = {r["id"]: r["estimate"] for r in rows if r["status"] == "pending"}
    return {"spent": sum(r.get("credits", 0) for r in rows), "reserved": sum(held.values()), "pending": held}


def generation_disabled(env):
    if not (env / "brief.md").exists():
        return False
    brief = (env / "brief.md").read_text(encoding="utf-8-sig")
    settings = re.search(r"^##\s+Settings overrides\s*$(.*?)(?=^##\s|\Z)", brief, re.M | re.S)
    if not settings:
        return False
    return any(re.search(r"`use_3d_generation:\s*off`", line)
               for line in settings[1].splitlines() if not line.lstrip("-* ").startswith("<"))


def transact(root, env, config, asset, request, approval=None):
    """The approval covers the cost, source hash, provider payload and destination."""
    state = root / ".seia"
    ledger_path = state / "ledger.json"
    provider = config["provider"]
    if provider not in PROVIDERS or ("glb" in request) != (provider == "local"):
        raise ValueError("select tripo for text/image, local for a GLB")
    license_info = config["license"]
    if not all(isinstance(license_info.get(k), str) and license_info[k].strip()
               for k in ("source", "terms", "review")):
        raise ValueError("record license source, terms and review status")
    if provider == "local" and license_info["source"].startswith("Tripo generation from user-selected"):
        raise ValueError("replace the template license with the actual GLB source and terms")
    budget = credits(config["budget_credits"])
    source = None
    original = dict(request)
    if "prompt" not in request:
        kind = "image" if "image" in request else "glb"
        source = Path(request[kind]).resolve(strict=True)
        if source.suffix.lower() not in ((".png", ".jpg", ".jpeg", ".webp") if kind == "image" else (".glb",)):
            raise ValueError("invalid source type")
        request = {kind: str(source)}
        original = {kind: source.name, "sha256": digest(source)}
    output = env / "generated" / slug(asset)
    plan = PROVIDERS[provider](config, request, output / "raw")
    estimate = credits(plan["estimate"])
    identity = dict(provider=provider, model=plan["model"], input=original, license=license_info,
                    face_limit=config["face_limit"] if provider == "tripo" else None, schema=1)
    # A renamed image or GLB is still the same input. Keep its name on the receipt.
    key_fields = dict(identity, input={"sha256": original["sha256"]}) if source else identity
    key = hashlib.sha256(json.dumps(key_fields, sort_keys=True).encode()).hexdigest()
    cache = state / "cache" / key
    with lock(root):
        ledger = read(ledger_path) if ledger_path.exists() else {}
        total = usage(ledger, env.name)
        hit = (cache / "record.json").exists()
        if hit:
            previous = read(cache / "record.json")
            if previous["key"] != key or digest(cache / "model.glb") != previous["sha256"]:
                raise ValueError("corrupt cache, inspect before regenerating")
        cost = 0 if hit else estimate
        approval_data = [env.name, config, asset, key, plan, cost, previous["sha256"] if hit else None]
        token = hashlib.sha256(json.dumps(approval_data, sort_keys=True).encode()).hexdigest()
        reason = None
        if output.exists():
            reason = "asset already exists, use a new versioned asset ID"
        elif not hit and any(r["key"] == key and r["status"] == "pending" for r in ledger.values()):
            reason = "request already pending, reconcile before retrying"
        elif cost and total["spent"] + total["reserved"] + cost > budget:
            reason = "environment budget exceeded"
        if cost and generation_disabled(env):
            reason = "3D generation disabled in the brief"
        if approval is None:
            return dict(environment=env.name, project=config["project"], asset=asset, output=str(output),
                        provider=provider, budget=budget, cache_hit=hit, estimated_credits=cost,
                        allowed=reason is None, blocked_by=reason, **total,
                        plan=None if hit else plan, approval=token)
        if approval != token:
            raise ValueError("plan changed, review the new plan")
        if reason:
            raise ValueError(reason)
        job = uuid.uuid4().hex
        record = dict(identity, id=job, environment=env.name, project=config["project"], asset=asset,
                      created=datetime.now(timezone.utc).isoformat(), key=key, estimate=cost,
                      status="pending", approval=token, cache_hit=hit,
                      alias=plan.get("alias"), texture=True, pbr_requested=True)
        if hit:
            record.update(origin=previous["id"], task_id=previous.get("task_id"), credits=0)
        output.mkdir(parents=True)
        ledger[job] = record
        write(ledger_path, ledger)
    try:
        if hit:
            model = cache / "model.glb"
        elif provider == "local":
            model = source
            record.update(credits=0)
        else:
            if source and digest(source) != original["sha256"]:
                raise ValueError("source changed")
            result = tripo(plan["command"])
            record["task_id"] = result.get("task_id")
            record["credits"] = credits(result.get("credits_consumed"))
            record["over_estimate"] = record["credits"] > estimate
            record["breakdown"] = [{k: row.get(k) for k in ("task_id", "type", "credits_consumed")}
                                   for row in (result.get("credits_breakdown") or [])]
            model = Path(result["model_file"]).resolve(strict=True)
            if not model.is_relative_to(output / "raw"):
                raise ValueError("Tripo returned a file outside the output directory")
        target = output / "model.glb"
        shutil.copyfile(model, target)
        record["sha256"] = digest(target)
        if provider == "local" and original["sha256"] != record["sha256"]:
            raise ValueError("local source changed")
        record["pbr"] = validate(target)
        if not hit:
            cache.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(target, cache / "model.glb")
            write(cache / "record.json", dict(record, status="ready"))
        record["status"] = "ready"
    finally:
        if "credits" in record and record["status"] != "ready":
            record["status"] = "rejected"
        with lock(root):
            ledger = read(ledger_path)
            if ledger[job]["status"] != "pending":
                raise ValueError("job reconciled while running, review both receipts")
            ledger[job] = record
            write(ledger_path, ledger)
        write(output / "record.json", record)
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["init", "plan", "run", "cost", "reconcile", "validate"])
    parser.add_argument("name", help="environment ID or GLB path for validate")
    parser.add_argument("--project", choices=PROJECTS)
    parser.add_argument("--asset")
    parser.add_argument("--approve")
    parser.add_argument("--job")
    parser.add_argument("--credits", type=int)
    parser.add_argument("--evidence")
    group = parser.add_mutually_exclusive_group()
    for key in ("prompt", "image", "glb"):
        group.add_argument("--" + key)
    a = parser.parse_args()
    if a.action == "validate":
        return validate(a.name)
    root = Path.cwd()
    env = root / "environments" / slug(a.name)
    config_path = env / "seia.json"
    if a.action == "init":
        if not a.project:
            parser.error("init requires --project")
        shutil.copytree(root / "sensei/templates/environment", env, ignore=shutil.ignore_patterns("__pycache__"))
        guide = env / "scripts/README.md"
        guide.write_text(guide.read_text(encoding="utf8").replace("../../../pipeline/", "../../../sensei/pipeline/"),
                         encoding="utf8")
        config = read(config_path)
        config["project"] = a.project
        write(config_path, config)
        return config
    config = read(config_path)
    if config["project"] not in PROJECTS:
        raise ValueError("set project in seia.json")
    if a.action in ("cost", "reconcile"):
        path = root / ".seia/ledger.json"
        with lock(root):
            ledger = read(path) if path.exists() else {}
            if a.action == "reconcile":
                row = ledger[a.job]
                if row["environment"] != env.name or row["status"] != "pending" or not a.evidence:
                    raise ValueError("requires pending environment job and --evidence")
                row.update(status="reconciled", credits=credits(a.credits), evidence=a.evidence)
                write(path, ledger)
                write(env / "generated" / row["asset"] / "record.json", row)
            return dict(budget=config["budget_credits"], **usage(ledger, env.name))
    request = {k: v for k, v in vars(a).items() if k in ("prompt", "image", "glb") and v}
    if not a.asset or not request or (a.action == "run" and not a.approve):
        parser.error("supply --asset and one input, plus --approve PLAN_HASH for run")
    return transact(root, env, config, a.asset, request, a.approve if a.action == "run" else None)


if __name__ == "__main__":
    try:
        print(json.dumps(main(), indent=2))
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        sys.exit(f"Seia: {error}")
