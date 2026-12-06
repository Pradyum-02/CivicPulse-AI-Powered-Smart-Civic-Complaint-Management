import { useEffect, useRef, useState } from 'react';
import { Activity, AlertCircle, CheckCircle2, ImageOff, LoaderCircle, MapPin, Radar } from 'lucide-react';
import L from 'leaflet';
import { statuses } from '../services/api';

export function Brand() {
  return <div className="brand"><span className="brand-icon"><Activity size={22} /></span>Civic<span>Pulse</span></div>;
}

export function Notice({ children, good }) {
  if (!children) return null;
  const Icon = good ? CheckCircle2 : AlertCircle;
  return <div className={`notice ${good ? 'success' : 'error'}`} role={good ? 'status' : 'alert'}><Icon size={16} /> <span>{children}</span></div>;
}

export function Loading() {
  return <div className="loading" role="status"><LoaderCircle className="spin" size={20} /> Loading…</div>;
}

export function Status({ value }) {
  return <span className={`status status-${value}`}><i />{statuses[value] ?? value}</span>;
}

export function Empty({ title, message }) {
  return <div className="empty"><Radar size={26} /><strong>{title}</strong><p>{message}</p></div>;
}

export function MapView({ point, onPick, label = 'Complaint location map' }) {
  const target = useRef(null);
  const map = useRef(null);
  const marker = useRef(null);
  const onClick = useRef(onPick);
  useEffect(() => { onClick.current = onPick; }, [onPick]);
  useEffect(() => {
    const first = point ? [point.lat, point.lon] : [12.9716, 77.5946];
    const current = L.map(target.current, { scrollWheelZoom: false }).setView(first, point ? 15 : 12);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>', maxZoom: 19,
    }).addTo(current);
    current.on('click', (event) => onClick.current?.({ lat: event.latlng.lat, lon: event.latlng.lng }));
    map.current = current;
    return () => { current.remove(); marker.current = null; };
    // Initialize the map once. The second effect updates its selected point.
  }, []);
  useEffect(() => {
    if (!point || !map.current) return;
    const position = [point.lat, point.lon];
    if (!marker.current) {
      marker.current = L.marker(position, { icon: L.divIcon({
        className: 'map-pin', html: '<span></span>', iconSize: [22, 22], iconAnchor: [11, 11],
      }) }).addTo(map.current);
    } else marker.current.setLatLng(position);
    if (!map.current.getBounds().pad(-0.1).contains(position)) map.current.setView(position, 15);
  }, [point]);
  return <div ref={target} aria-label={label} role="region" className="map" />;
}

export function Photo({ report, media, label }) {
  const [failed, setFailed] = useState(false);
  if (!media || failed) return <div className="photo-placeholder"><ImageOff size={21} />{media ? 'Image unavailable' : `No ${label.toLowerCase()} photo yet`}</div>;
  return <a href={`/api/reports/${report.id}/media/${media.id}`} target="_blank" rel="noreferrer" className="photo-link">
    <img alt={label} src={`/api/reports/${report.id}/media/${media.id}`} onError={() => setFailed(true)} /></a>;
}

export function Coordinates({ coordinates, onCoordinates, point }) {
  const [error, setError] = useState('');
  const { lat, lon } = coordinates;
  const onPick = (position) => onCoordinates({ lat: position.lat.toFixed(6), lon: position.lon.toFixed(6) });
  function locate() {
    setError('');
    if (!navigator.geolocation) { setError('Geolocation is unavailable. Choose a location on the map.'); return; }
    navigator.geolocation.getCurrentPosition(({ coords }) => onPick({ lat: coords.latitude, lon: coords.longitude }),
      () => setError('Location permission or positioning is unavailable. Choose a location on the map.'),
      { timeout: 8000 });
  }
  return <><div className="section-head"><div><h3>Issue location</h3><p className="muted">Click the map or enter coordinates.</p></div>
    <button type="button" className="button secondary small" onClick={locate}><MapPin size={16} /> Use my location</button></div>
    <MapView point={point} onPick={onPick} label="Choose an issue location" />
    <div className="field-grid"><label>Latitude<input type="number" min="-90" max="90" step="any" value={lat}
      onChange={(event) => onCoordinates({ lat: event.target.value, lon })} required /></label>
      <label>Longitude<input type="number" min="-180" max="180" step="any" value={lon}
        onChange={(event) => onCoordinates({ lat, lon: event.target.value })} required /></label></div><Notice>{error}</Notice></>;
}
