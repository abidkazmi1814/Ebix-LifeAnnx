import type { CSSProperties } from "react";
import "./SantaWalker.css";

export interface SantaWalkerProps {
  /** Santa's width in pixels; 25–30 keeps him unobtrusive. */
  size?: number;
  /** Seconds for one walk across the screen; the walk back takes the same time. */
  duration?: number;
  /** Gap above the bottom edge of the screen, in pixels. */
  bottom?: number;
}

/** A small Santa walking along the bottom of the screen, left to right and back. Purely decorative: hidden from
 * assistive technology, never catches clicks or taps, animated with transforms only, and standing still for people
 * who prefer reduced motion. */
export function SantaWalker({ size = 28, duration = 15, bottom = 6 }: SantaWalkerProps) {
  const style = {
    "--santa-size": `${size}px`,
    "--santa-duration": `${duration}s`,
    "--santa-bottom": `${bottom}px`,
  } as CSSProperties;
  return (
    <div className="santa-track" style={style} aria-hidden="true" data-testid="santa-walker">
      <div className="santa-walker">
        <div className="santa-turn">
          <SantaIcon />
        </div>
      </div>
    </div>
  );
}

/** Flat Santa facing right: sack on his back, red suit, white beard and hat trim. */
function SantaIcon() {
  return (
    <svg className="santa-icon" viewBox="0 0 28 30" focusable="false">
      <circle cx="7" cy="18.5" r="4.2" fill="#8B5A2B" />
      <path d="M5.6 14.6 Q7 13.4 8.4 14.6" stroke="#5C3A1A" strokeWidth="0.9" fill="none" strokeLinecap="round" />
      <rect x="8" y="16" width="12" height="9.5" rx="4" fill="#D42A2A" />
      <rect x="8" y="20" width="12" height="2" fill="#2B2B2B" />
      <rect x="12.9" y="19.9" width="2.6" height="2.2" rx="0.4" fill="#F2C94C" />
      <rect x="17.5" y="17" width="4.6" height="2.6" rx="1.3" fill="#D42A2A" />
      <circle cx="22.4" cy="18.3" r="1.4" fill="#2B2B2B" />
      <rect x="10" y="25.2" width="3.2" height="3.6" rx="1" fill="#2B2B2B" />
      <rect x="15" y="25.2" width="3.2" height="3.6" rx="1" fill="#2B2B2B" />
      <circle cx="14" cy="13" r="4.4" fill="#F5C6A5" />
      <circle cx="16.1" cy="12.4" r="0.7" fill="#2B2B2B" />
      <path d="M9.4 13.4 Q14 22.5 18.8 13.4 Q16.5 15.4 14 15.2 Q11.6 15.4 9.4 13.4 Z" fill="#FFFFFF" stroke="#D9DEE5" strokeWidth="0.4" />
      <path d="M8.6 10 Q13 1.5 22 3.2 L19.6 10 Z" fill="#D42A2A" />
      <rect x="7.6" y="8.8" width="13" height="3" rx="1.5" fill="#FFFFFF" />
      <circle cx="22.4" cy="3.4" r="2" fill="#FFFFFF" />
    </svg>
  );
}
