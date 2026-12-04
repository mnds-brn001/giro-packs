"""Exporta o livro aberto, os entregues, ou os dois, pelo Express e grava o parquet.

Usa a sessão já aberta no Opera (porta 9223). Não guarda token.
Não pagina a grade: dispara a tarefa, espera o arquivo e baixa o link.

    python scripts\\extract_express.py --kind livro
    python scripts\\extract_express.py --kind entregues
    python scripts\\extract_express.py --kind both
    python scripts\\extract_express.py --kind entregues --start 2026-11-29 --end 2026-12-03
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from playwright.async_api import async_playwright

from src.ingest import ingest_entregues, ingest_monitoramento

QUERY_FIELDS = [
    "waybillNumber", "scanOrderNumber", "orderNumber", "orderPackageTypeDesc", "status",
    "lastTrackTime", "lastTrackContent", "lastTrackSiteName", "deliveryFailedReason", "lostType",
    "orderType", "receiveState", "receiveCity", "receiveArea", "receiveStreet", "receiveZipcode",
    "region", "cluster", "senderState", "senderCity", "senderCluster", "collectSiteName",
    "collectSiteZipcode", "distanceToG3Km", "channel", "customerName", "merchantName", "regionName",
    "preDeliverStationName", "warehouseStationName", "warehouseState", "deliverStationName",
    "delivererName", "collectTypeName", "signTypeName", "signTypeStr", "notMyselfTypeStr",
    "createTime", "customerSendTime", "collectScanTime", "collectLoadTime", "collectLoadNextStation",
    "collectCreateDuration", "collectTransportDuration", "collectSealVehicleTime",
    "firstUnsealVehicleTime", "receiptTime", "firstTransferSiteName", "sendTime",
    "firstTransferNextStation", "firstSealVehicleTime", "receiptSendDuration",
    "secondUnsealVehicleTime", "transferInStorageTime", "transferSiteName", "transferOutStorageTime",
    "secondTransferNextStation", "secondSealVehicleTime", "transferInOutStorageDuration",
    "thirdUnsealVehicleTime", "thirdTransferInStorageTime", "thirdTransferSite",
    "thirdTransferOutStorageTime", "thirdTransferNextStation", "thirdSealVehicleTime",
    "thirdTransferDuration", "unsealVehicleTime", "dispatchReceiptTime", "lastDeliveryTime",
    "firstDeliveryTime", "secondDeliveryTime", "threeDeliveryTime", "startDeliveryTime",
    "deliveredTime", "siteDispatchDuration", "dispatchTransitDuration", "startDeliveryDuration",
    "deliverDispatchReceiptDuration", "totalSignDuration", "firstTransportDuration",
    "secondTransportDuration", "thirdTransportDuration", "customerAging", "customerAgingEndTime",
    "timeOutDuration", "dayOutDuration", "customerAgingClosed", "expectedClosedTime",
    "problemRecordTime", "problemRecordSite", "siteFirstReturnTime",
]

OPEN_STATUS = [8, 9, 11, 29, 17]
DELIVERED_STATUS = [10]
INBOUND_TIME = 5
LIVRO_DAYS = 30
ENTREGUES_DAYS = 7

FETCH = r"""
async ({ path, body }) => {
  let token = "";
  for (const store of [localStorage, sessionStorage]) {
    for (const k of Object.keys(store)) {
      const v = store.getItem(k) || "";
      if (v.startsWith("eyJ") && v.length > 40) { token = v; break; }
    }
    if (token) break;
  }
  if (!token) return { error: "sem token na aba" };
  const res = await fetch("https://newmanage.anjunexpress.com" + path, {
    method: "POST",
    headers: {
      accept: "application/json, text/plain, */*",
      "accept-language": "pu",
      "content-type": "application/json",
      token
    },
    body: JSON.stringify(body)
  });
  const data = await res.json();
  return { http: res.status, code: data.code, msg: data.msg || "", data: data.data || null };
}
"""


def log(payload: dict) -> None:
    print(json.dumps(payload, ensure_ascii=False), flush=True)


def public_task(rec: dict) -> dict:
    return {
        "id": rec.get("id"),
        "status": rec.get("status"),
        "fileName": rec.get("fileName"),
        "estimate": rec.get("estimateCount"),
        "success": rec.get("successCount"),
        "total": rec.get("totalCount"),
        "start": rec.get("startTime"),
        "end": rec.get("endTime"),
        "hasFile": bool(rec.get("fileUrl")),
        "failed": rec.get("isFailed"),
    }


def end_of_day(moment: datetime) -> datetime:
    return moment.replace(hour=23, minute=59, second=59, microsecond=0)


def livro_window(now: datetime) -> tuple[datetime, datetime]:
    end = end_of_day(now)
    start = (end - timedelta(days=LIVRO_DAYS)).replace(hour=0, minute=0, second=0, microsecond=0)
    return start, end


def entregues_window(now: datetime, start: str | None, end: str | None) -> tuple[datetime, datetime]:
    end_at = datetime.strptime(end, "%Y-%m-%d") if end else now
    end_at = end_of_day(end_at)
    if start:
        start_at = datetime.strptime(start, "%Y-%m-%d")
    else:
        start_at = (end_at - timedelta(days=ENTREGUES_DAYS - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
    if start_at > end_at:
        raise SystemExit("A data inicial dos entregues é posterior à final.")
    return start_at, end_at


def jobs_for(kind: str, now: datetime, start: str | None, end: str | None) -> list[tuple[str, datetime, datetime]]:
    livro = ("livro", *livro_window(now))
    entregues = ("entregues", *entregues_window(now, start, end))
    if kind == "livro":
        return [livro]
    if kind == "entregues":
        return [entregues]
    return [livro, entregues]


def export_body(kind: str, start: datetime, end: datetime) -> dict:
    statuses = DELIVERED_STATUS if kind == "entregues" else OPEN_STATUS
    return {
        "startTime": start.strftime("%Y-%m-%d %H:%M:%S"),
        "endTime": end.strftime("%Y-%m-%d %H:%M:%S"),
        "waybillNumberList": [],
        "scanOrderNumberList": [],
        "collectBagNumberList": [],
        "transitBagNumberList": [],
        "orderNumberList": [],
        "timeType": INBOUND_TIME,
        "providerType": 1,
        "customerIds": [],
        "customerChannelList": [],
        "merchantCodeList": [],
        "isTimeOut": -1,
        "siteBusinessModel": None,
        "isReverse": None,
        "queryFields": QUERY_FIELDS,
        "isOriginalReturn": None,
        "waybillStatus": statuses,
        "stateType": 0,
        "stateList": ["RS", "SC", "PR"],
        "lostType": None,
        "senderStateList": [],
        "orderPackageType": None,
        "deliverStationIdList": [],
        "regionIds": [4],
        "customerType": 1,
        "exportType": "CSV",
    }


async def call(page, path: str, body: dict) -> dict:
    return await page.evaluate(FETCH, {"path": path, "body": body})


async def list_tasks(page) -> list[dict]:
    found: dict[int, dict] = {}
    for tab in ("today", "history"):
        payload = await call(
            page,
            "/admin/excelTask/page",
            {"pageSize": 20, "pageNumber": 1, "params": {"fileName": "", "taskTab": tab}},
        )
        for row in ((payload.get("data") or {}).get("records")) or []:
            task_id = row.get("id")
            if task_id is not None:
                found[task_id] = row
    return list(found.values())


def busy(rows: list[dict]) -> list[dict]:
    return [row for row in rows if row.get("status") in (0, 1) and not row.get("isFailed")]


async def capture_new_id(page, known: set[int]) -> int | None:
    for _ in range(5):
        fresh = [row.get("id") for row in await list_tasks(page) if row.get("id") not in known]
        fresh = [task_id for task_id in fresh if task_id is not None]
        if fresh:
            return max(fresh)
        await asyncio.sleep(2)
    return None


def store_export(kind: str, row: dict) -> None:
    name = Path(str(row["fileName"])).name
    folder = ROOT / "data" / ("entregues" if kind == "entregues" else "monitoramento")
    folder.mkdir(parents=True, exist_ok=True)
    dest = folder / name
    urllib.request.urlretrieve(row["fileUrl"], dest)
    log({"step": "downloaded", "kind": kind, "file": name, "bytes": dest.stat().st_size, "total": row.get("totalCount")})
    ingested = ingest_entregues(dest, force=True) if kind == "entregues" else ingest_monitoramento(dest, force=True)
    log({
        "step": "parquet",
        "kind": kind,
        "stamp": ingested.stamp,
        "parquet": ingested.parquet.name,
        "mb": round(ingested.parquet.stat().st_size / 1024 / 1024, 1),
    })


async def request_export(page, kind: str, start: datetime, end: datetime, known: set[int], assigned: dict[int, str]) -> bool:
    body = export_body(kind, start, end)
    started = await call(page, "/admin/orderWaybillTimeRecord/export", body)
    log({
        "step": "export",
        "kind": kind,
        "http": started.get("http"),
        "code": started.get("code"),
        "msg": started.get("msg"),
        "window": [body["startTime"], body["endTime"]],
        "status": body["waybillStatus"],
    })
    if started.get("error") or started.get("code") != 200:
        return False
    task_id = await capture_new_id(page, known | set(assigned))
    if task_id is None:
        log({"error": "export aceito sem tarefa nova", "kind": kind})
        return False
    assigned[task_id] = kind
    return True


async def run(jobs: list[tuple[str, datetime, datetime]], cdp: str, minutes: int) -> int:
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(cdp, timeout=20000)
        page = None
        for ctx in browser.contexts:
            for candidate in ctx.pages:
                if "anjunexpress" in (candidate.url or ""):
                    page = candidate
                    break
            if page:
                break
        if page is None:
            log({"error": "aba do Express fechada"})
            return 2

        current = await list_tasks(page)
        running = [public_task(row) for row in busy(current)]
        if running:
            log({"error": "ja existe tarefa em andamento", "running": running})
            return 2
        known = {row.get("id") for row in current if row.get("id") is not None}
        assigned: dict[int, str] = {}
        deferred: list[tuple[str, datetime, datetime]] = []
        for index, (kind, start, end) in enumerate(jobs):
            accepted = await request_export(page, kind, start, end, known, assigned)
            if accepted:
                continue
            if index == 0:
                return 2
            deferred.append((kind, start, end))
            log({"step": "aguarda_fila", "kind": kind})

        saved: set[int] = set()
        deadline = datetime.now() + timedelta(minutes=minutes)
        while (len(saved) < len(assigned) or deferred) and datetime.now() < deadline:
            await asyncio.sleep(30)
            rows = await list_tasks(page)
            by_id = {row.get("id"): row for row in rows}
            for task_id, kind in assigned.items():
                if task_id in saved:
                    continue
                row = by_id.get(task_id)
                if row is None:
                    continue
                snap = public_task(row)
                snap["kind"] = kind
                log({"step": "poll", **snap})
                if row.get("isFailed"):
                    log({"error": "tarefa falhou", **snap})
                    return 2
                if row.get("status") == 2 and row.get("fileUrl"):
                    store_export(kind, row)
                    saved.add(task_id)
            if deferred and not busy(rows):
                kind, start, end = deferred.pop(0)
                if not await request_export(page, kind, start, end, known, assigned):
                    log({"error": "nao foi possivel pedir o segundo extrato", "kind": kind})
                    return 2
        missing = [kind for task_id, kind in assigned.items() if task_id not in saved]
        if missing or deferred:
            log({"error": "tempo esgotado sem arquivo", "pending": missing or [job[0] for job in deferred]})
            return 2
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Exporta o livro, os entregues, ou os dois, para o parquet do giro-packs.")
    parser.add_argument("--kind", choices=("livro", "entregues", "both"), required=True)
    parser.add_argument("--start", default=None, help="YYYY-MM-DD. Entregues: início do inbound. Padrão: 7 dias.")
    parser.add_argument("--end", default=None, help="YYYY-MM-DD. Entregues: fim do inbound. Padrão: hoje.")
    parser.add_argument("--cdp", default="http://127.0.0.1:9223")
    parser.add_argument("--minutes", type=int, default=70)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    jobs = jobs_for(args.kind, datetime.now(), args.start, args.end)
    raise SystemExit(asyncio.run(run(jobs, args.cdp, args.minutes)))


if __name__ == "__main__":
    main()
