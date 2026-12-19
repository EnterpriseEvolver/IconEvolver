"""Opt-in M1/M2 product-owner QA session, not the planned M3 product UI.

Run with .venv/Scripts/python.exe tools/capture_m2_evidence.py --live.
Uses free metadata requests only. Never downloads artwork or calls a model.
"""

import argparse
from dataclasses import asdict, replace
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from tkinter import ttk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from iconevolver.discovery.commons import CommonsVerifier
from iconevolver.discovery.openverse import OpenverseClient
from iconevolver.domain.verification import Preferences
from iconevolver.policy.engine import Policy, evaluate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True)
    parser.parse_args()
    destination = ROOT / "docs" / "screenshots" / "m2-product-owner"
    destination.mkdir(parents=True, exist_ok=True)
    events = queue.Queue()
    root = tk.Tk()
    root.title("IconEvolver M1-M2 | Product-owner QA execution")
    root.geometry("1180x760")
    tk.Label(root, text="IconEvolver M1-M2: executing real CLI and core services", font=("Segoe UI", 18, "bold"), anchor="w").pack(fill="x", padx=16, pady=(12, 3))
    tk.Label(root, text="QA runner only | M3 advisor UI not implemented | Live metadata + offline tests | No artwork/model calls", anchor="w").pack(fill="x", padx=16)
    status = tk.StringVar(value="Running checks...")
    tk.Label(root, textvariable=status, anchor="w", fg="#155d87").pack(fill="x", padx=16, pady=8)
    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=12, pady=(0, 12))
    views = {}
    for name in ("1 Discovery CLI", "2 Source verification", "3 Policy decisions", "4 Offline tests"):
        frame = ttk.Frame(notebook)
        notebook.add(frame, text=name)
        text = tk.Text(frame, wrap="word", font=("Consolas", 12), padx=12, pady=12)
        scroll = ttk.Scrollbar(frame, command=text.yview)
        text.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        text.pack(fill="both", expand=True)
        views[name] = text

    results = {"started_at_utc": datetime.now(timezone.utc).isoformat(), "checks": {}}

    def publish(name, value):
        events.put((name, value))

    def worker():
        try:
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
            command = [sys.executable, "-m", "iconevolver", "cat", "--limit", "3", "--live"]
            run = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=80)
            (destination / "discovery-cli.stdout.json").write_text(run.stdout, encoding="utf-8")
            results["checks"]["discovery_cli"] = {"command": command, "exit": run.returncode, "stderr": run.stderr}
            lines = ["LIVE DISCOVERY — actual CLI execution", "Command: python -m iconevolver cat --limit 3 --live", f"Exit code: {run.returncode}", ""]
            if run.returncode == 0:
                data = json.loads(run.stdout)
                lines += [f"Query: {data['query']} | Records: {data['returned_count']}", f"Retrieved UTC: {data['retrieved_at_utc']}", ""]
                for index, asset in enumerate(data["assets"], 1):
                    lines += [f"{index}. {asset['title']}", f"   Source: {asset['source']} | License: {asset['declared_license_uri']}", f"   Source identity: {asset['canonical_source_id']}", f"   Page: {asset['source_page_url']}", ""]
                lines += [data["message"], "Discovery does not itself authorize editing."]
            else:
                lines += [run.stderr]
            publish("1 Discovery CLI", "\n".join(lines))

            search = OpenverseClient().search("Red Panda at Singalila National Park", 1, source="wikimedia")
            if not search.assets:
                raise RuntimeError("Live source-verification query returned no assets.")
            asset = search.assets[0]
            evidence = CommonsVerifier().verify(asset)
            policy = Policy.load()
            prefs = Preferences("commercial", "MIT", True, True)
            scenarios = [
                ("Commercial; credit + share-alike accepted", evidence, prefs, policy, "eligible"),
                ("Credit declined", evidence, replace(prefs, accepts_credit=False), policy, "blocked"),
                ("Share-alike declined", evidence, replace(prefs, accepts_share_alike=False), policy, "blocked"),
                ("Brand identity requested", evidence, replace(prefs, intended_use="brand"), policy, "review"),
                ("Missing source evidence (controlled negative)", None, prefs, policy, "review"),
                ("Expired evidence (controlled negative)", replace(evidence, retrieved_at_utc=(datetime.now(timezone.utc)-timedelta(hours=1)).isoformat()), prefs, policy, "review"),
                ("Invalid policy (controlled negative)", evidence, prefs, Policy("{}"), "blocked"),
            ]
            decisions = []
            for label, item, preferences, rules, expected in scenarios:
                decision = evaluate(asset, item, preferences, rules)
                decisions.append({"scenario": label, "expected": expected, "pass": decision.status == expected, "decision": asdict(decision)})
            results["source"] = {"asset": asdict(asset), "evidence": asdict(evidence)}
            results["decisions"] = decisions
            base = decisions[0]["decision"]
            publish("2 Source verification", "\n".join([
                "LIVE COMMONS CORROBORATION — actual core-service execution", "OpenverseClient.search -> CommonsVerifier.verify -> evaluate", "", f"Title: {asset.title}", f"Source page: {asset.source_page_url}", f"Exact source ID: {evidence.source_id}", f"Commons page: {evidence.page_id} | Revision: {evidence.revision}", f"Retrieved UTC: {evidence.retrieved_at_utc}", "", f"Discovery license: {asset.declared_license_uri}", f"Source license:    {evidence.license_uri}", f"Evidence reasons: {evidence.reasons or 'none'}", f"Snapshot SHA-256: {evidence.snapshot_sha256}", "", f"Decision: {base['status'].upper()} | Policy: {base['policy_version']}", f"Reasons: {', '.join(base['reason_codes'])}", f"Obligations: {', '.join(base['obligations'])}", "", "Corroborates exact file metadata; does not prove ownership.", "No media download, image editing or model call performed.",
            ]))
            lines = ["POLICY ACCEPTANCE — same freshly verified asset; no refetch", f"Title: {asset.title}", "Live evidence above; controlled negative cases explicitly labeled.", ""]
            for item in decisions:
                decision = item["decision"]
                lines += [f"{'PASS' if item['pass'] else 'FAIL'} | {item['scenario']}", f"  Expected {item['expected']} -> Actual {decision['status']}", f"  Reasons: {', '.join(decision['reason_codes'])}"]
            lines += ["", "Review/blocked assets cannot authorize editing; core guard tested offline.", "AI screening: not screened. Software MIT label is context only."]
            publish("3 Policy decisions", "\n".join(lines))
        except Exception as exc:
            results["live_error"] = f"{type(exc).__name__}: {exc}"
            publish("2 Source verification", "LIVE CHECK FAILED\n" + results["live_error"] + "\nNo successful verification claimed.")
        try:
            with tempfile.TemporaryDirectory(prefix="iconevolver-owner-qa-") as temp:
                command = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--basetemp={temp}/tests"]
                run = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, timeout=90)
            results["checks"]["offline_suite"] = {"command": command, "exit": run.returncode, "stdout": run.stdout, "stderr": run.stderr}
            publish("4 Offline tests", "OFFLINE SUITE — actual subprocess output\nCommand: python -m pytest -q -p no:cacheprovider\n         --basetemp=<fresh temporary directory>\nExit code: " + str(run.returncode) + "\n\n" + run.stdout + run.stderr + "\nCoverage includes accepted/rejected licenses, conflicts, missing/stale\nevidence, blocked editor calls, redirects/private hosts and unsafe images.\n\nSynthetic metadata/rasters and injected mock adapters only.\nLive checks are shown separately; UI/export/model editing not implemented.")
        except Exception as exc:
            results["test_error"] = f"{type(exc).__name__}: {exc}"
            publish("4 Offline tests", results["test_error"])
        results["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
        (destination / "session.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        publish("status", "Complete | Evidence saved to docs/screenshots/m2-product-owner/session.json | Inspect each tab")

    def poll():
        while not events.empty():
            name, value = events.get_nowait()
            if name == "status":
                status.set(value)
            else:
                views[name].insert("end", value)
                views[name].configure(state="disabled")
        root.after(100, poll)

    root.after(100, poll)
    threading.Thread(target=worker, daemon=True).start()
    root.mainloop()


if __name__ == "__main__":
    main()
