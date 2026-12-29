"""核对首轮开发集材料。只读本地文件，无需联网、密钥或第三方包。"""
import csv
import io
import json
import math
import zipfile
from pathlib import Path

from decision import TAGS, decode, request_payload
from prepare import digest, getcsv

REPO = Path(__file__).resolve().parents[2]
REPORT = REPO / "04-试标结果" / "第一轮试标"
PACKAGE = REPORT / "ConvApparel_首轮原始结果与核对脚本.zip"


def require(ok, label):
    if not ok:
        raise ValueError("核对失败 " + label)


def main():
    stats = json.loads((REPORT / "summary.json").read_text(encoding="utf-8"))
    raw = getcsv(REPORT / "dev_raw.csv")
    review = getcsv(REPORT / "dev_review.csv")
    by_id = {r["turn_id"]: r for r in raw}
    require(len(raw) == len(by_id) == stats["n_turns"] == 322, "行数或重复编号")
    require(len({t.split("_")[0] for t in by_id}) == stats["n_sessions"] == 100, "会话数")
    require(stats["decisions"] == len(raw) * len(TAGS), "总判定数")
    flagged = set()
    with zipfile.ZipFile(PACKAGE) as z:
        require(z.testzip() is None, "压缩包")
        qs = json.loads(z.read("questions.json"))
        fp = digest([stats["model"], qs])
        require(fp == stats["questions_sha256"], "问题版本")
        prefix = "work/api_" + fp[:12] + "/"
        for name in ("summary.json", "dev_review.csv", "dev_raw.csv"):
            entry = prefix + name if name == "dev_raw.csv" else name
            require(z.read(entry) == (REPORT / name).read_bytes(), name)
        items = [json.loads(line) for line in z.read("dev_inputs.jsonl").splitlines()]
        require([x["turn_id"] for x in items] == list(by_id), "输入编号与次序")
        for item in items:
            tid = item["turn_id"]
            payload = json.loads(item["input"])
            require(item["split"] == "dev" and set(payload) == {"CURRENT_USER", "HISTORY"}, tid)
            require(len(payload["HISTORY"]) + 1 == int(tid.rsplit("_", 1)[1]), tid)
            require(all(set(h) == {"user", "assistant"} for h in payload["HISTORY"]), tid)
            event = json.loads(z.read(prefix + tid + ".json"))
            require(event["turn_id"] == tid and event["model"] == stats["model"], tid)
            require(event["questions_sha256"] == fp, tid)
            require(event["payload_sha256"] == digest(request_payload(item, qs)), tid)
            decoded = decode(event["response"])
            r = by_id[tid]
            for tag, result in decoded.items():
                require(r[tag] == result["code"], tid + tag)
                for field in ("confidence", "p_yes", "p_no", "p_unclear"):
                    require(math.isclose(float(r[tag + "_" + field]), result[field]), tid + tag)
            if (min(decoded[k]["confidence"] for k in TAGS) < stats["low_if_confidence_below"]
                    or any(r[k] == "U" for k in TAGS)
                    or any(r[k] == "1" for k in "MT")
                    or (r["E"] == "0" and any(r[k] == "1" for k in "FIR"))):
                flagged.add(tid)
    require(flagged == {r["turn_id"] for r in review}, "复核编号")
    require(len(review) == len(flagged) == stats["review"]["flag"]["turns"], "复核总数")
    eligible = [r for r in raw if r["E"] == "1"]
    for k in TAGS:
        a = stats["labels"][k]
        for code, name in (("1", "turns"), ("0", "no"), ("U", "unclear")):
            require(sum(r[k] == code for r in raw) == a[name], k + name)
        require(sum(r[k] == "1" for r in eligible) == a["eligible"]["turns"], k)
    aux = [r for r in eligible if any(r[k] == "1" for k in "FIR")]
    require(len(aux) == stats["eligible_assist"]["turns"], "辅助行为轮数")
    require(len({r["turn_id"].split("_")[0] for r in aux}) == stats["eligible_assist"]["sessions"], "辅助行为场数")
    blind = REPO / "03-模型标注" / "独立盲标" / "ConvApparel_双人独立盲标.zip"
    with zipfile.ZipFile(blind) as z:
        for who in ("A", "B"):
            with z.open(f"CSV原表/dev_{who}.csv") as f:
                rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))
            require([r["turn_id"] for r in rows] == list(by_id), "盲表编号")
            require(all(not r[k] for r in rows for k in TAGS), "盲表标签应为空")
    print(f"OK | {len(raw)} turns | {len(raw) * len(TAGS)} labels | "
          f"{len(aux)}/{len(eligible)} assistance | {len(flagged)} review")


if __name__ == "__main__":
    main()
