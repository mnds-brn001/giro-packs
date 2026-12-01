"""O extrato de nov/2026 inseriu três colunas antes do canal do cliente."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from src.columns import COL, HeaderBindError, bind_headers, header_base
from src.loader import rename_to_canonical

FIXTURE = Path(__file__).parent / "fixtures" / "tracking_headers_20261130.txt"
CENTER = "实际到件分拨中心(Centro real de chegada)"
NEXT = "下一站(Próximo ponto)"


def _headers() -> list[str]:
    return [line.strip() for line in FIXTURE.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_november_extract_binds_collect_block_by_name():
    headers = _headers()
    bound = bind_headers(headers)

    assert bound["collect_point"] == COL["collect_point"]
    assert bound["collect_point_cep"] == COL["collect_point_cep"]
    assert bound["distance_g3_km"] == COL["distance_g3_km"]
    assert bound["client_channel"] == COL["client_channel"]
    assert bound["client"] == COL["client"]
    assert headers.index(bound["origin_hierarchy"]) < headers.index(bound["collect_point"])
    assert headers.index(bound["client_channel"]) < headers.index(bound["client"])
    centers = [header for header in headers if header_base(header) == CENTER]
    assert [bound["hub1_center"], bound["hub2_center"], bound["hub3_center"]] == centers[:3]


def test_pandas_suffix_still_maps_the_second_hub_even_without_the_first():
    only_second = f"{CENTER}.1"
    bound = bind_headers(["运单号(Número do Waybill)", only_second])
    assert bound["hub2_center"] == only_second
    assert "hub1_center" not in bound


def test_repeated_headers_follow_appearance_order_without_pandas_suffix():
    headers = ["运单号(Número do Waybill)", CENTER, CENTER, CENTER, NEXT, NEXT, NEXT]
    bound = bind_headers(headers)
    assert bound["hub1_center"] is headers[1]
    assert bound["hub2_center"] is headers[2]
    assert bound["hub3_center"] is headers[3]
    assert bound["hub2_next"] is headers[5]


def test_collect_block_out_of_order_stops_the_read():
    headers = [
        COL["origin_hierarchy"],
        COL["client_channel"],
        COL["collect_point"],
        COL["collect_point_cep"],
        COL["distance_g3_km"],
        COL["client"],
    ]
    with pytest.raises(HeaderBindError, match="fora de ordem"):
        bind_headers(headers)


def test_partial_collect_block_stops_the_read():
    headers = [COL["origin_hierarchy"], COL["collect_point"], COL["client"]]
    with pytest.raises(HeaderBindError, match="incompleto"):
        bind_headers(headers)


def test_old_extract_without_collect_block_still_binds_client():
    headers = [COL["waybill"], COL["origin_hierarchy"], COL["client"], COL["status"]]
    bound = bind_headers(headers)
    assert bound["client"] == COL["client"]
    assert "client_channel" not in bound


def test_rename_keeps_channel_off_the_collect_point_column():
    frame = pd.DataFrame(
        [
            {
                COL["waybill"]: "AJ1",
                COL["status"]: "Em rota de entrega",
                COL["origin_hierarchy"]: "CAPITAL",
                COL["collect_point"]: "PONTO-A",
                COL["collect_point_cep"]: "88000-000",
                COL["distance_g3_km"]: "12,5",
                COL["client_channel"]: "TIKTOK",
                COL["client"]: "Loja",
                COL["pre_point"]: "BASE",
                COL["entry_point"]: "BASE",
                COL["delay_days"]: 0,
                COL["closed_loop_days"]: 10,
                COL["sla_days"]: 7,
            }
        ]
    )
    renamed = rename_to_canonical(frame)
    assert renamed.loc[0, "collect_point"] == "PONTO-A"
    assert renamed.loc[0, "client_channel"] == "TIKTOK"
    assert renamed.loc[0, "client"] == "Loja"
