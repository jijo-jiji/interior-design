import React from 'react';
import { Sun, Moon, Compass, RefreshCw, ChevronDown, Users, Factory, CloudOff, Tags, Camera, Sparkles } from 'lucide-react';
import type { CameraView } from '../canvas/SceneCanvas';
import type { RoomView } from '../canvas/floorPlan';
import { SegmentedControl } from './ui';
import { TopMenu } from './TopMenu';
import { useMe } from '../useMe';

interface HeaderProps {
  cameraView: CameraView;
  onSelectCameraView: (view: CameraView) => void;
  /** Only for a room read off a floor plan. */
  hasFloorPlan: boolean;
  roomView: RoomView;
  onSelectRoomView: (view: RoomView) => void;
  lightingMood: 'day' | 'evening';
  onToggleMood: () => void;
  quoteId: string;
  clientName: string;
  onSync: () => void;
  isSyncing: boolean;
  isOffline: boolean;
  onOpenPipeline: () => void;
  onOpenPriceList: () => void;
  /** Saves a picture of the 3D view; off in Plan and Elevation. */
  onSavePicture: () => void;
  canSavePicture: boolean;
  /** The client's proposal page: their own link, or the office's by quote number. */
  clientPageHref: string;
  /** The client's file in the visualizer, for AI pictures of their room (none yet: null). */
  aiPictureHref: string | null;
  aiPictures: number;
}

const VIEW_OPTIONS: { value: CameraView; label: string; title: string }[] = [
  { value: 'orbit', label: '3D', title: '3D view (drag to look around)' },
  { value: 'top', label: 'Plan', title: 'Plan: from above, with sizes' },
  { value: 'front', label: 'Elevation', title: 'Elevation: the main wall straight on, with heights' },
];

const ROOM_OPTIONS: { value: RoomView; label: string; title: string }[] = [
  { value: 'kitchen', label: 'Kitchen', title: 'The kitchen alone' },
  { value: 'room', label: 'Room', title: 'The kitchen and the walls around it, from the floor plan' },
  { value: 'house', label: 'House', title: 'The whole floor plan, with its walls raised' },
];

/** Secondary actions show their words from 1440px; below that, icon only
 *  (named for screen readers and in a tooltip). */
const actionClass =
  'flex min-h-10 items-center gap-2 rounded-xl border border-line bg-surface px-3 py-2 text-[13px] font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface-muted';
const wideLabel = 'hidden min-[1440px]:inline';

export const Header: React.FC<HeaderProps> = ({
  cameraView,
  onSelectCameraView,
  hasFloorPlan,
  roomView,
  onSelectRoomView,
  lightingMood,
  onToggleMood,
  quoteId,
  clientName,
  onSync,
  isSyncing,
  isOffline,
  onOpenPipeline,
  onOpenPriceList,
  onSavePicture,
  canSavePicture,
  clientPageHref,
  aiPictureHref,
  aiPictures,
}) => {
  // Who is logged in: for the name line under "Static Trace" and the menu.
  const me = useMe();
  return (
    // On a narrow screen the groups wrap onto a second line instead of running off the edge;
    // the menu stays outside them, in the top right corner, as in every other part.
    <header className="z-30 flex items-start gap-3 border-b border-line bg-surface-muted px-4 py-2">
      <div className="flex min-w-0 flex-1 flex-wrap items-center gap-x-3 gap-y-2">
        {/* ── Brand and client ──────────────────────────────────────────── */}
        <div className="flex min-w-0 shrink items-center gap-3">
          {/* The same name block as the other parts: to the front page. */}
          <a
            href="/"
            title="Static Trace front page"
            className="flex shrink-0 items-center gap-2.5 rounded-lg focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-clay"
          >
            {/* The logo: a cabinet in 3D, its front traced (assets/brand/static-trace-icon.svg). */}
            <span className="flex h-9 w-9 items-center justify-center rounded-xl" style={{ background: '#3D6B69' }}>
              <svg viewBox="0 0 64 64" width="24" height="24" aria-hidden="true">
                <path d="M32 32 L54 20 V44 L32 56 Z" fill="#FAF7F2" fillOpacity={0.22} />
                <path
                  d="M32 8 L54 20 V44 L32 56 L10 44 V20 Z M10 20 L32 32 L54 20 M32 32 V56"
                  fill="none"
                  stroke="#FAF7F2"
                  strokeWidth={4.2}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
                <g fill="#FAF7F2">
                  <circle cx="32" cy="32" r="5" />
                  <circle cx="54" cy="20" r="5" />
                  <circle cx="54" cy="44" r="5" />
                  <circle cx="32" cy="56" r="5" />
                </g>
              </svg>
            </span>
            <span className="leading-tight">
              <span className="block text-[14px] font-bold tracking-tight text-ink">Static Trace</span>
              <span className="block max-w-[11rem] truncate text-[11px] text-ink-muted">
                {['Studio', me?.company_name].filter(Boolean).join(' · ')}
              </span>
            </span>
          </a>

          <button
            type="button"
            onClick={onOpenPipeline}
            aria-label={`Client: ${clientName || 'none chosen'}. Open another client`}
            title="Open another client"
            className="flex min-h-10 min-w-0 cursor-pointer items-center gap-2 rounded-xl border border-line bg-surface px-3 py-1.5 text-[13px] font-medium text-ink transition-colors hover:border-line-strong hover:bg-surface-muted"
          >
            <Users className="h-4 w-4 shrink-0 text-clay" aria-hidden />
            <span className="max-w-[12rem] truncate">{clientName || 'Choose a client'}</span>
            {quoteId && (
              <span className="hidden shrink-0 font-mono text-xs text-ink-muted min-[1440px]:inline">
                {quoteId}
              </span>
            )}
            <ChevronDown className="h-4 w-4 shrink-0 text-ink-muted" aria-hidden />
          </button>

          {isOffline && (
            <span
              className="flex shrink-0 items-center gap-1.5 rounded-lg bg-clay-tint px-2 py-1 text-xs font-medium text-clay-ink"
              title="Can't reach the office server. Showing sample data; saving is off."
            >
              <CloudOff className="h-3.5 w-3.5" aria-hidden />
              Offline
            </span>
          )}
        </div>

        {/* ── View ──────────────────────────────────────────────────────── */}
        <div className="mx-auto flex shrink-0 items-center gap-2">
          <SegmentedControl label="View" options={VIEW_OPTIONS} value={cameraView} onChange={onSelectCameraView} />
          {hasFloorPlan && (
            <SegmentedControl label="Show" options={ROOM_OPTIONS} value={roomView} onChange={onSelectRoomView} />
          )}
          <button
            type="button"
            onClick={onToggleMood}
            aria-pressed={lightingMood === 'evening'}
            aria-label={lightingMood === 'day' ? 'Switch to evening light' : 'Switch to daylight'}
            title={lightingMood === 'day' ? 'Switch to evening light' : 'Switch to daylight'}
            className={actionClass}
          >
            {lightingMood === 'day' ? (
              <Sun className="h-4 w-4 text-clay" aria-hidden />
            ) : (
              <Moon className="h-4 w-4 text-ink-soft" aria-hidden />
            )}
            <span className={wideLabel}>{lightingMood === 'day' ? 'Daylight' : 'Evening'}</span>
          </button>
        </div>

        {/* ── Handover ──────────────────────────────────────────────────── */}
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onSavePicture}
            disabled={!canSavePicture}
            aria-label={canSavePicture ? 'Save a picture of this view' : 'Save a picture (switch to the 3D view first)'}
            title={canSavePicture ? 'Save a picture of this view' : 'Switch to the 3D view to save a picture'}
            className={`${actionClass} cursor-pointer disabled:cursor-not-allowed disabled:opacity-45`}
          >
            <Camera className="h-4 w-4 text-clay" aria-hidden />
            <span className={wideLabel}>Picture</span>
          </button>
          {aiPictureHref && (
            <a
              href={aiPictureHref}
              target="_blank"
              rel="noreferrer"
              aria-label={`AI picture of the client's room, following this design (${aiPictures} so far; opens in a new tab)`}
              title="AI picture of the client's room, following this design (opens in a new tab)"
              className={actionClass}
            >
              <Sparkles className="h-4 w-4 text-clay" aria-hidden />
              <span className={wideLabel}>AI picture{aiPictures > 0 ? ` (${aiPictures})` : ''}</span>
            </a>
          )}
          <button
            type="button"
            onClick={onOpenPriceList}
            aria-label="Price list: prices, sizes and rules"
            title="Price list: prices, sizes and rules"
            className={`${actionClass} cursor-pointer`}
          >
            <Tags className="h-4 w-4 text-clay" aria-hidden />
            <span className={wideLabel}>Price list</span>
          </button>
          <a
            href={clientPageHref}
            target="_blank"
            rel="noreferrer"
            aria-label="Client's 3D page (opens in a new tab)"
            title="Client's 3D page (opens in a new tab)"
            className={actionClass}
          >
            <Compass className="h-4 w-4 text-clay" aria-hidden />
            <span className={wideLabel}>Client page</span>
          </a>
          <a
            href={`/studio/factory.html?id=${quoteId}`}
            target="_blank"
            rel="noreferrer"
            aria-label="Factory sheet (opens in a new tab)"
            title="Factory sheet (opens in a new tab)"
            className={actionClass}
          >
            <Factory className="h-4 w-4 text-clay" aria-hidden />
            <span className={wideLabel}>Factory sheet</span>
          </a>
          <button
            type="button"
            onClick={onSync}
            disabled={isSyncing}
            aria-label="Refresh clients from the office"
            title="Refresh clients from the office"
            className={`${actionClass} cursor-pointer text-ink-muted disabled:opacity-50`}
          >
            <RefreshCw className={`h-4 w-4 ${isSyncing ? 'animate-spin' : ''}`} aria-hidden />
          </button>
        </div>
      </div>
      <div className="shrink-0">
        <TopMenu me={me} />
      </div>
    </header>
  );
};
