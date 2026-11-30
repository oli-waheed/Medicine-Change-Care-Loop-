import { useLayoutEffect, useRef, useState } from "react";
import { appVersion } from "./appVersion";
import {
  BrandMark,
  CasesIcon,
  CatalogueIcon,
  ChevronIcon,
  DataIcon,
  HistoryIcon,
  PharmacyIcon,
  ShortageIcon,
} from "./icons";
import {
  NAVIGATION_ITEMS,
  PRODUCT_NAME,
  handleLinkClick,
  type PageId,
} from "./navigation";

const ICONS = {
  "open-review-cases": CasesIcon,
  "medicine-catalogue": CatalogueIcon,
  "medicine-shortages": ShortageIcon,
  "source-history": HistoryIcon,
  "hospital-pharmacy": PharmacyIcon,
  "about-data": DataIcon,
} as const;

export const LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/";
export const FIMEA_OPEN_DATA_URL = "https://fimea.fi/en/about_us/open-data";

export default function Sidebar({
  currentPage,
  expanded,
  onToggle,
  onNavigate,
}: {
  currentPage: PageId;
  expanded: boolean;
  onToggle: (opener: HTMLElement) => void;
  onNavigate: () => void;
}) {
  const listRef = useRef<HTMLDivElement>(null);
  const [pill, setPill] = useState<{ y: number; height: number } | null>(null);

  // Measure where the current link really is (fonts, zoom and screen sizes
  // differ), so the decorative pill sits exactly beneath it and can slide.
  useLayoutEffect(() => {
    const list = listRef.current;
    if (!list) return;
    function measure() {
      const link = list?.querySelector<HTMLElement>('[aria-current="page"]');
      if (!list || !link) {
        setPill(null);
        return;
      }
      const listTop = list.getBoundingClientRect().top;
      const box = link.getBoundingClientRect();
      setPill({ y: box.top - listTop, height: box.height });
    }
    measure();
    const observer =
      typeof ResizeObserver === "undefined"
        ? null
        : new ResizeObserver(measure);
    observer?.observe(list);
    document.fonts?.ready.then(measure).catch(() => undefined);
    return () => observer?.disconnect();
  }, [currentPage]);

  return (
    <div className="sidebar">
      <div className="sidebar-brand">
        <BrandMark className="sidebar-brand-mark" />
        <span className="sidebar-brand-name">{PRODUCT_NAME}</span>
        {/* Shown only on tablet widths, where the sidebar collapses to icons. */}
        <button
          type="button"
          className="sidebar-rail-toggle"
          aria-expanded={expanded}
          aria-controls="app-sidebar"
          title={expanded ? "Collapse sidebar" : "Expand sidebar"}
          onClick={(event) => onToggle(event.currentTarget)}
        >
          <ChevronIcon />
          <span className="visually-hidden">Sidebar</span>
        </button>
      </div>

      <nav className="sidebar-nav" aria-label="Main navigation">
        <div className="sidebar-nav-list" ref={listRef}>
          {/* One golden pill that slides to the current page (decorative). */}
          <span
            className={`sidebar-pill${pill ? "" : " sidebar-pill--hidden"}`}
            aria-hidden="true"
            data-page={currentPage}
            style={
              pill
                ? {
                    transform: `translateY(${pill.y}px)`,
                    height: `${pill.height}px`,
                  }
                : undefined
            }
          />
          <ul>
            {NAVIGATION_ITEMS.map((item) => {
              const Icon = ICONS[item.page];
              const current = item.page === currentPage;
              return (
                <li key={item.page}>
                  <a
                    href={item.path}
                    className={`sidebar-link${current ? " sidebar-link--current" : ""}`}
                    aria-current={current ? "page" : undefined}
                    title={item.label}
                    onClick={(event) =>
                      handleLinkClick(event, item.path, onNavigate)
                    }
                  >
                    <Icon className="sidebar-link-icon" />
                    <span className="sidebar-link-label">{item.label}</span>
                  </a>
                </li>
              );
            })}
          </ul>
        </div>
      </nav>

      <div className="sidebar-footer">
        <p className="sidebar-attribution">
          Source data: Basic register for medicinal products, Finnish Medicines
          Agency Fimea.{" "}
          <a href={LICENCE_URL} rel="noreferrer">
            CC BY 4.0
          </a>
        </p>
        {appVersion && <p className="sidebar-version">Version {appVersion}</p>}
      </div>
    </div>
  );
}
