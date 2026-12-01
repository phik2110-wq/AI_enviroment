"""Bản đồ điểm nóng ô nhiễm."""
from html import escape

import folium
import streamlit as st
from folium.plugins import HeatMap, MarkerCluster
from streamlit_folium import st_folium

from ..maps import make_base_map
from ..reports import cached_all_reports
from ..utils import parse_location_coordinates, report_title


def page_hotspots():
    st.subheader("🗺️ Bản đồ điểm nóng ô nhiễm")
    st.caption(
        "Bản đồ tổng hợp các báo cáo có tọa độ. Điểm nóng thể hiện nơi có nhiều báo cáo gần nhau; "
        "màu đỏ là chưa hoàn thành, màu xanh là đã dọn."
    )
    try:
        reports = cached_all_reports()
    except Exception as exc:
        st.error(f"Không tải được dữ liệu bản đồ: {exc}")
        return

    points = []
    for row in reports:
        lat, lng = row.get("latitude"), row.get("longitude")
        if lat is None or lng is None:
            lat, lng = parse_location_coordinates(row.get("location"))
        try:
            lat, lng = float(lat), float(lng)
            if -90 <= lat <= 90 and -180 <= lng <= 180:
                points.append((row, lat, lng))
        except (TypeError, ValueError):
            continue

    if not points:
        st.warning("Chưa có báo cáo nào có tọa độ hợp lệ. Hãy chọn vị trí trên bản đồ khi gửi báo cáo.")
        return

    avg_lat = sum(p[1] for p in points) / len(points)
    avg_lng = sum(p[2] for p in points) / len(points)
    fmap = make_base_map([avg_lat, avg_lng], 13)
    HeatMap(
        [[lat, lng, 1.0 if row.get("status") != "Đã dọn" else 0.35] for row, lat, lng in points],
        radius=28, blur=20, min_opacity=0.25,
    ).add_to(fmap)
    cluster = MarkerCluster(name="Các báo cáo").add_to(fmap)

    for row, lat, lng in points:
        status = str(row.get("status") or "Chưa rõ")
        color = "green" if status == "Đã dọn" else ("orange" if status == "Đang dọn" else "red")
        code = escape(report_title(row))
        location = escape(str(row.get("location") or "Chưa có địa chỉ"))
        description = escape(str(row.get("description") or "Không có mô tả"))
        popup = folium.Popup(
            f"<b>Báo cáo #{code}</b><br>Trạng thái: {escape(status)}<br>Địa điểm: {location}<br>Nội dung: {description}",
            max_width=320,
        )
        folium.Marker(
            [lat, lng], tooltip=f"#{code} · {status}", popup=popup,
            icon=folium.Icon(color=color, icon="trash", prefix="fa"),
        ).add_to(cluster)

    folium.LayerControl(collapsed=True).add_to(fmap)
    st_folium(fmap, width=None, height=560, returned_objects=[], key="greeneye_hotspots_map")
    st.caption(f"Có {len(points)} báo cáo được hiển thị trên bản đồ; báo cáo thiếu tọa độ sẽ không xuất hiện.")
