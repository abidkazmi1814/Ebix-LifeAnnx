import { useState, type ReactNode } from "react";

export const PRODUCT_NAME = "Ebix LifeAnnx";

/** The official Ebix logo, served from annx-web/public/brand/ (ebix-logo.svg, or ebix-logo.png). No substitute is
 * drawn: until the file is installed only the product name shows. */
const SOURCES = ["/brand/ebix-logo.svg", "/brand/ebix-logo.png"];

export function BrandLogo({ className = "brand-logo" }: { className?: string }) {
  const [i, setI] = useState(0);
  if (i >= SOURCES.length) return null;
  return <img className={className} src={SOURCES[i]} alt="Ebix" onError={() => setI(i + 1)} data-testid="brand-logo" />;
}

/** Split layout for the signed-out pages: brand panel and a form panel (logo above the form); stacks on small screens.
 * An optional hero banner sits under the product name. */
export function AuthLayout({ children, hero }: { children: ReactNode; hero?: ReactNode }) {
  return (
    <div className="auth-page">
      <aside className="auth-brand" aria-label={PRODUCT_NAME}>
        <div className="auth-brand-top">
          <div className="auth-product" data-testid="product-name">
            {PRODUCT_NAME}
          </div>
          {hero}
        </div>
        <div className="auth-brand-body">
          <h2>Life &amp; annuity order entry</h2>
          <p>Applications, suitability review and carrier transmission on one platform.</p>
          <ul>
            <li>Rules decide, AI assists, people approve</li>
            <li>Every change and decision on an audit trail</li>
            <li>Access by role and business unit</li>
          </ul>
        </div>
        <div className="auth-brand-foot">Development environment · synthetic data only</div>
      </aside>
      <main className="auth-main">
        <div className="auth-stack">
          <BrandLogo className="brand-logo auth-logo" />
          {children}
        </div>
      </main>
    </div>
  );
}
