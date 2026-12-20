import { FastForward, Menu } from "lucide-react";
import { usePlant } from "../state/plant";
import { fmtDateTime, toMs } from "../lib/time";
import { Button } from "./Button";
import { Chip } from "./Chip";
import { Info } from "./Info";
import { Scrubber } from "./Scrubber";
import { Skeleton } from "./States";
import { UserMenu } from "./UserMenu";

const STEPS = [{ label: "+1 hour", hours: 1 }, { label: "+6 hours", hours: 6 }, { label: "+1 day", hours: 24 }] as const;

export function Topbar({ onMenu }: { onMenu?: () => void }) {
  const { status, alerts, stepping, stepBy, runToNextAlert } = usePlant();
  const done = status?.replay.status === "done";
  const busy = stepping !== null;
  const real = status?.asset.data_source === "metropt3";

  return (
    <header className="topbar">
      {onMenu && (
        <button className="icon-btn menu-btn" aria-label="Open menu" onClick={onMenu}>
          <Menu size={18} strokeWidth={1.75} aria-hidden="true" />
        </button>
      )}
      <div className="top-asset">
        {status ? (
          <>
            <div className="top-asset-line">
              <span className="top-asset-code">{status.asset.code}</span>
              <span className="top-asset-name">Train air compressor</span>
            </div>
            <div className="top-asset-sub">
              <span>Air supply unit</span>
              <Chip tone={real ? "neutral" : "watch"}>{real ? <>Real sensor data <span className="term">(MetroPT-3)</span></> : "Made-up test data"}</Chip>
            </div>
          </>
        ) : <Skeleton w={180} h={32} />}
      </div>

      <div className="top-clock" aria-live="off">
        <span className="top-clock-label"><span id="plant-clock-label">Simulated time</span>
          <Info label="Simulated time">We replay recorded 2020 sensor data from a Porto metro train as if it were live.</Info></span>
        {status ? (
          <>
            <time className="top-clock-value" aria-labelledby="plant-clock-label" dateTime={status.replay.cursor}>
              {fmtDateTime(toMs(status.replay.cursor))}
            </time>
            <Scrubber start={status.replay.start} end={status.replay.end} cursor={status.replay.cursor} alerts={alerts} />
          </>
        ) : <Skeleton w={200} h={32} />}
      </div>

      <div className="top-controls">
        <div className="segmented" role="group" aria-label="Move simulated time forward">
          {STEPS.map((s) => (
            <button key={s.hours} className="seg-btn" disabled={busy || done || !status} onClick={() => void stepBy(s.hours)}>{s.label}</button>
          ))}
        </div>
        <Button variant="primary" loading={stepping === "alert"} disabled={busy || done || !status}
          icon={<FastForward size={16} strokeWidth={1.75} aria-hidden="true" />} onClick={() => void runToNextAlert()}>
          {stepping === "alert" ? "Replaying…" : "Run to next alert"}
        </Button>
        <UserMenu />
      </div>
    </header>
  );
}
