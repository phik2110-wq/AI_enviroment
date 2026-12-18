'use client';
import { useEffect, useRef } from 'react';
import 'leaflet/dist/leaflet.css';
import { DEFAULT_CENTER } from '@/lib/util';

export default function PickMap({ value, onPick }) {
  const el = useRef(null), map = useRef(null), marker = useRef(null), L = useRef(null);
  useEffect(() => {
    let dead = false;
    import('leaflet').then((mod) => {
      if (dead || map.current) return;
      L.current = mod.default;
      const m = L.current.map(el.current).setView(DEFAULT_CENTER, 12);
      L.current.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { maxZoom: 19, attribution: '© OpenStreetMap' }).addTo(m);
      m.on('click', (e) => onPick(e.latlng.lat, e.latlng.lng));
      map.current = m;
    });
    return () => { dead = true; map.current?.remove(); map.current = null; };
  }, []); // eslint-disable-line
  useEffect(() => {
    if (!map.current || !value) return;
    marker.current?.remove();
    marker.current = L.current.circleMarker(value, { radius: 9, color: '#1b8a35', fillColor: '#27a745', fillOpacity: 0.85 }).addTo(map.current);
    map.current.setView(value, Math.max(map.current.getZoom(), 15));
  }, [value]);
  return <div ref={el} className="map" />;
}
