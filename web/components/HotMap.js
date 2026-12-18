'use client';
import { useEffect, useRef } from 'react';
import 'leaflet/dist/leaflet.css';
import { DEFAULT_CENTER } from '@/lib/util';

const COLORS = { 'Khẩn cấp': '#d93025', Cao: '#f2780c', 'Trung bình': '#f2a900', Thấp: '#27a745' };
export default function HotMap({ reports }) {
  const el = useRef(null);
  useEffect(() => {
    let map;
    import('leaflet').then(({ default: L }) => {
      if (!el.current) return;
      map = L.map(el.current).setView(DEFAULT_CENTER, 12);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap' }).addTo(map);
      for (const r of reports) {
        const lat = parseFloat(r.latitude), lng = parseFloat(r.longitude);
        if (Number.isNaN(lat) || Number.isNaN(lng)) continue;
        const c = COLORS[r.urgency] || '#27a745';
        const tip = document.createElement('div');
        tip.innerHTML = `<b>#${r.code || ''}</b><br>${r.waste_category || 'Rác thải'} · ${r.urgency || ''}<br>${r.status}`;
        L.circleMarker([lat, lng], { radius: 9, color: c, fillColor: c, fillOpacity: 0.7 }).addTo(map).bindPopup(tip);
      }
    });
    return () => map?.remove();
  }, [reports]);
  return <div ref={el} className="map tall" />;
}
