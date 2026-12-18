'use client';
import { useEffect, useRef } from 'react';
import 'leaflet/dist/leaflet.css';

export default function TaskMap({ lat, lng }) {
  const el = useRef(null);
  useEffect(() => {
    const a = parseFloat(lat), b = parseFloat(lng);
    if (Number.isNaN(a) || Number.isNaN(b)) return;
    let map;
    import('leaflet').then(({ default: L }) => {
      if (!el.current) return;
      map = L.map(el.current, { scrollWheelZoom: false }).setView([a, b], 16);
      L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap' }).addTo(map);
      L.circleMarker([a, b], { radius: 10, color: '#d93025', fillColor: '#d93025', fillOpacity: 0.7 }).addTo(map);
    });
    return () => map?.remove();
  }, [lat, lng]);
  return <div ref={el} className="map" style={{ height: 240 }} />;
}
