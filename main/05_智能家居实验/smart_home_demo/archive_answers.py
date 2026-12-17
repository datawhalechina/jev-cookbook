"""把问题包对四条示例指令的真实响应存成 archived_answers.json。

没有密钥时，Notebook 回放这份归档并标明来源；它不代表之后任何一次调用的结果。
问题包改了，或想换一批实测响应时重新归档。

用法（服务要带着 TYPESAFE_API_KEY 启动，同一个进程环境里运行本脚本）：
    python3 serve_smart_home.py --port 8810 --no-open
    python3 archive_answers.py --base http://127.0.0.1:8810
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from question_pack import UTTERANCES, payload_for  # noqa: E402

OUTPUT = Path(__file__).resolve().parent / "archived_answers.json"


def ask(base: str, utterance: str) -> dict:
    """POST 一次 /api/jev；任何失败都直接抛出，不写入半份归档。"""
    request = urllib.request.Request(
        f"{base}/api/jev", data=json.dumps(payload_for(utterance), ensure_ascii=False).encode(),
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        wire = json.loads(response.read())
    if not wire.get("ok"):
        raise RuntimeError(f"{utterance!r}: 上游返回失败 status={wire.get('status')} {str(wire.get('body'))[:200]}")
    return {"model": wire["body"].get("model", ""), "answers": wire["body"]["answers"]}


def main() -> None:
    parser = argparse.ArgumentParser(description="归档第五章的示例响应")
    parser.add_argument("--base", default="http://127.0.0.1:8810", help="本地服务地址")
    args = parser.parse_args()
    try:
        with urllib.request.urlopen(f"{args.base}/api/health", timeout=5) as response:
            health = json.loads(response.read())
    except OSError as error:
        raise SystemExit(f"连不上 {args.base}：{error}\n先启动服务：python3 serve_smart_home.py --no-open")
    if not health.get("jev"):
        raise SystemExit(f"{args.base} 的服务进程没有 TYPESAFE_API_KEY，归档不到真实响应；重启服务后再试")

    answers, model = {}, ""
    for utterance in UTTERANCES:
        reply = ask(args.base, utterance)
        answers[utterance] = reply["answers"]
        model = reply["model"] or model
        print(f"已归档 {utterance}（{model}）")
        time.sleep(0.2)  # 与评测 runner 的间隔一致，不给上游瞬时压力
    archived_at = time.strftime("%Y-%m-%d")
    OUTPUT.write_text(json.dumps({
        "source": f"{archived_at} 用同一份问题包对 Jev（{model}）的真实响应归档；"
                  "供没有密钥的离线模式回放，不代表之后任何一次调用的结果",
        "archived_at": archived_at,
        "model": model,
        "answers": answers,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"已写入 {OUTPUT.name}")


if __name__ == "__main__":
    main()
