/**
 * Leaflet + OpenStreetMap map of directory centres. Loaded lazily (see MapPanel) so Leaflet stays
 * out of the main bundle. Only coordinates stored in the directory are drawn; approximate
 * positions use a dashed outline and say so in their popup.
 */
import 'leaflet/dist/leaflet.css';

import { useEffect, useMemo } from 'react';
import { useTranslation } from 'react-i18next';
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from 'react-leaflet';

export interface MapPoint {
  id: number;
  name: string;
  subtitle: string;
  latitude: number;
  longitude: number;
  approximate: boolean;
  synthetic: boolean;
}

export interface CentersMapProps {
  points: readonly MapPoint[];
  selectedId?: number | null;
  onSelect?: (id: number) => void;
}

const TUNISIA_CENTER: [number, number] = [34.2, 9.6];
const BRAND_900 = '#0A3D40';
const BRAND_600 = '#137F80';
const MINT_300 = '#9FE0CB';

function FitToPoints({
  points,
  selectedId,
}: {
  points: readonly MapPoint[];
  selectedId: number | null;
}) {
  const map = useMap();
  // Re-fit only when the set of points (or the selection) really changes, not on every render.
  const signature = points.map((p) => `${p.id}:${p.latitude}:${p.longitude}`).join('|');
  useEffect(() => {
    const selected = points.find((point) => point.id === selectedId);
    if (selected) {
      map.setView([selected.latitude, selected.longitude], Math.max(map.getZoom(), 12));
      return;
    }
    if (points.length === 1 && points[0]) {
      map.setView([points[0].latitude, points[0].longitude], 12);
    } else if (points.length > 1) {
      map.fitBounds(
        points.map((point) => [point.latitude, point.longitude] as [number, number]),
        { padding: [32, 32], maxZoom: 13 },
      );
    }
    // `signature` stands for `points` (a new array on every parent render).
  }, [map, signature, selectedId]);
  return null;
}

export default function CentersMap({ points, selectedId = null, onSelect }: CentersMapProps) {
  const { t } = useTranslation('directory');
  const ordered = useMemo(
    // Draw the selected point last so it sits on top.
    () => [...points].sort((a, b) => Number(a.id === selectedId) - Number(b.id === selectedId)),
    [points, selectedId],
  );

  return (
    <MapContainer
      center={TUNISIA_CENTER}
      zoom={6}
      scrollWheelZoom={false}
      className="h-full w-full"
    >
      <TileLayer
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
        maxZoom={18}
      />
      <FitToPoints points={points} selectedId={selectedId} />
      {ordered.map((point) => {
        const selected = point.id === selectedId;
        return (
          <CircleMarker
            key={point.id}
            center={[point.latitude, point.longitude]}
            radius={selected ? 11 : 8}
            pathOptions={{
              color: BRAND_900,
              weight: 2,
              fillColor: selected ? BRAND_600 : MINT_300,
              fillOpacity: 0.9,
              dashArray: point.approximate ? '4 3' : undefined,
            }}
          >
            <Popup>
              <div className="flex min-w-40 flex-col gap-1 text-sm">
                <strong className="text-ink-900">{point.name}</strong>
                <span className="text-ink-600">{point.subtitle}</span>
                {point.approximate ? (
                  <span className="text-warning-700">{t('center.approximate')}</span>
                ) : null}
                {point.synthetic ? (
                  <span className="text-synthetic-800">{t('map.synthetic')}</span>
                ) : null}
                {onSelect ? (
                  <button
                    type="button"
                    onClick={() => onSelect(point.id)}
                    className="mt-1 min-h-11 rounded-md bg-brand-600 px-3 text-sm font-semibold text-white hover:bg-brand-700 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand-600"
                  >
                    {t('map.openCard')}
                  </button>
                ) : null}
              </div>
            </Popup>
          </CircleMarker>
        );
      })}
    </MapContainer>
  );
}
