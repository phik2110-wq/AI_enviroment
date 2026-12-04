"""Bản đồ Folium dùng chung cho mọi trang."""
import json
from html import escape

import folium
import streamlit as st
from streamlit.components.v1 import html as components_html

from .utils import parse_location_coordinates

# CARTO đã yêu cầu API key nên KHÔNG dùng. Esri là nguồn chính; không tải được thì tự chuyển sang nguồn khác.
MAP_MAIN_TILES = {
    "name": "Bản đồ đường (Esri)",
    "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}",
    "attribution": "Tiles © Esri",
}
MAP_FALLBACK_TILES = [
    {"name": "OpenStreetMap", "url": "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
     "attribution": "© OpenStreetMap contributors", "subdomains": "abc"},
    {"name": "OpenStreetMap (HOT)", "url": "https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png",
     "attribution": "© OpenStreetMap contributors, Humanitarian OSM Team", "subdomains": "abc"},
    {"name": "Vệ tinh (Esri)",
     "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
     "attribution": "Tiles © Esri", "subdomains": "abc"},
]

_MAP_FALLBACK_JS = r"""
window.addEventListener("load", function () {
  try {
    var m = __MAP__;
    var main = __MAIN__;
    var defs = __PROVIDERS__;
    var layers = [main];
    defs.forEach(function (p) {
      layers.push(L.tileLayer(p.url, { attribution: p.attribution, subdomains: p.subdomains || "abc", maxZoom: 19 }));
    });
    var base = {};
    base[__MAIN_NAME__] = main;
    defs.forEach(function (p, i) { base[p.name] = layers[i + 1]; });
    L.control.layers(base, null, { collapsed: true, position: "topright" }).addTo(m);

    var idx = 0, tries = 0;
    setTimeout(function () { try { m.invalidateSize(); } catch (e) {} }, 300);
    var timer = setInterval(function () {
      try {
        tries += 1;
        if (document.querySelectorAll(".leaflet-tile-loaded").length > 0) { clearInterval(timer); return; }
        if (tries >= 2) {
          if (idx + 1 >= layers.length) { if (tries >= 6) { clearInterval(timer); } return; }
          m.removeLayer(layers[idx]);
          idx += 1; tries = 0;
          layers[idx].addTo(m);
        }
      } catch (e) { clearInterval(timer); }
    }, 2000);
  } catch (e) {}
});
"""


def make_base_map(location, zoom_start=13):
    """Bản đồ nền: tự chuyển nguồn khi bản đồ bị xám, có nút đổi nguồn thủ công."""
    fmap = folium.Map(location=location, zoom_start=zoom_start, control_scale=True,
                      tiles=None, prefer_canvas=True)
    main = folium.TileLayer(
        tiles=MAP_MAIN_TILES["url"], attr=MAP_MAIN_TILES["attribution"],
        name=MAP_MAIN_TILES["name"], max_zoom=19,
    )
    main.add_to(fmap)
    js = (
        _MAP_FALLBACK_JS
        .replace("__MAP__", fmap.get_name())
        .replace("__MAIN__", main.get_name())
        .replace("__MAIN_NAME__", json.dumps(MAP_MAIN_TILES["name"], ensure_ascii=False))
        .replace("__PROVIDERS__", json.dumps(MAP_FALLBACK_TILES, ensure_ascii=False))
    )
    fmap.get_root().script.add_child(folium.Element(js))
    return fmap


def static_map(fmap, height=420):
    """Vẽ bản đồ Folium dạng tĩnh bằng iframe riêng. Ổn định hơn st_folium cho các bản đồ chỉ để xem
    (không cần lấy lại vị trí người dùng bấm), không bị co về chiều cao 0 trên điện thoại."""
    components_html(fmap.get_root().render(), height=height + 10)


def show_task_map(row):
    lat, lng = row.get("latitude"), row.get("longitude")
    if lat is None or lng is None:
        lat, lng = parse_location_coordinates(row.get("location"))
    if lat is None or lng is None:
        st.info("Báo cáo này chưa có tọa độ bản đồ.")
        return

    fmap = make_base_map([lat, lng], 16)
    folium.Marker(
        [lat, lng],
        tooltip="📍 Vị trí nhiệm vụ",
        popup=folium.Popup(
            f"<b>Vị trí báo cáo</b><br>{escape(str(row.get('location') or 'Không có địa chỉ'))}",
            max_width=320,
        ),
        icon=folium.Icon(color="red", icon="trash", prefix="fa"),
    ).add_to(fmap)
    static_map(fmap, 330)
