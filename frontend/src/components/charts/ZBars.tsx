import { memo } from "react";
import type { Signal } from "../../api/types";
import { displayValue, severityOfZ, shortLabel, zWords } from "../../lib/signals";

/** Position on the track, 0 to 50 percent from the centre. A log scale keeps a +400 change from hiding a +10 one. */
const pos = (z: number, limit: number) => (Math.log1p(Math.abs(z)) / Math.log1p(limit)) * 50;

/**
 * Diverging bars: the centre line is "normal", right is higher, left is lower.
 * The shaded middle is the normal zone (within 2 times the usual variation); bars are coloured only outside it.
 * The scale is compressed (logarithmic) so a huge change does not hide a small one; the words under each bar
 * give the size in plain terms.
 */
export const ZBars = memo(function ZBars({ signals }: { signals: Signal[] }) {
  const limit = Math.max(6, ...signals.map((s) => Math.abs(s.z)));
  const half = pos(2, limit);
  return (
    <ul className="zbars">
      {signals.map((s) => {
        const sev = severityOfZ(s.z);
        const w = pos(s.z, limit);
        const obs = displayValue(s, s.observed);
        const nor = displayValue(s, s.normal);
        const zw = zWords(s.z);
        const name = shortLabel(s.label);
        return (
          <li key={s.feature} className="zrow">
            <div className="zrow-top">
              <span className="zrow-label">{name}</span>
              <span className="zrow-values">
                <strong>{obs.text}</strong> <span className="zrow-unit">{obs.unit}</span>
                <span className="zrow-vs">, normally </span>{nor.text}
              </span>
            </div>
            <div className="ztrack" role="img" aria-label={`${name}: ${zw.words}, ${zw.size}`}>
              <span className="ztrack-band" style={{ left: `${50 - half}%`, width: `${half * 2}%` }} />
              <span className="ztrack-centre" />
              <span className={`zbar zbar-${sev}`} style={s.z >= 0 ? { left: "50%", width: `${w}%` } : { right: "50%", width: `${w}%` }} />
            </div>
            <p className={`zrow-words zrow-z-${sev}`}><strong>{zw.words}</strong> <span>{zw.size}</span></p>
          </li>
        );
      })}
      <li className="zaxis" aria-hidden="true">
        <span>Lower than normal</span><span>Normal</span><span>Higher than normal</span>
      </li>
    </ul>
  );
});
