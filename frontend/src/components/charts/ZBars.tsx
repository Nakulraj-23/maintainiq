import { memo } from "react";
import type { Signal } from "../../api/types";
import { displayValue, severityOfZ, shortLabel } from "../../lib/signals";

const STOPS = [6, 8, 10, 15, 20, 30, 50, 100];

/**
 * Diverging bars: the centre line is "normal", right is higher, left is lower.
 * The shaded middle is the normal band (within 2 deviations); bars are coloured only when outside it.
 */
export const ZBars = memo(function ZBars({ signals }: { signals: Signal[] }) {
  const maxAbs = Math.max(0, ...signals.map((s) => Math.abs(s.z)));
  const limit = STOPS.find((s) => s >= maxAbs) ?? Math.ceil(maxAbs);
  const half = (2 / limit) * 50; // percent of the track covered by the normal band on each side of centre
  return (
    <ul className="zbars">
      {signals.map((s) => {
        const sev = severityOfZ(s.z);
        const w = Math.min(50, (Math.abs(s.z) / limit) * 50);
        const obs = displayValue(s, s.observed);
        const nor = displayValue(s, s.normal);
        const dir = s.z >= 0 ? "higher" : "lower";
        return (
          <li key={s.feature} className="zrow">
            <div className="zrow-top">
              <span className="zrow-label">{shortLabel(s.label)}</span>
              <span className="zrow-values">
                <strong>{obs.text}</strong> <span className="zrow-unit">{obs.unit}</span>
                <span className="zrow-vs"> vs normal </span>{nor.text} <span className="zrow-unit">{nor.unit}</span>
              </span>
            </div>
            <div className="ztrack" role="img" aria-label={`${shortLabel(s.label)} is ${Math.abs(s.z).toFixed(1)} deviations ${dir} than normal`}>
              <span className="ztrack-band" style={{ left: `${50 - half}%`, width: `${half * 2}%` }} />
              <span className="ztrack-centre" />
              <span className={`zbar zbar-${sev} ${s.z >= 0 ? "zbar-up" : "zbar-down"}`}
                style={s.z >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />
              <span className={`zrow-z zrow-z-${sev}`} style={s.z >= 0 ? { left: `calc(${50 + w}% + 6px)` } : { right: `calc(${50 + w}% + 6px)` }}>
                {s.z > 0 ? "+" : "−"}{Math.abs(s.z).toFixed(1)}
              </span>
            </div>
          </li>
        );
      })}
      <li className="zaxis" aria-hidden="true">
        <span>{limit} lower</span><span>Normal</span><span>{limit} higher</span>
      </li>
    </ul>
  );
});
